"""Phase 3 runner. Every part writes results/phase3/<part>/{run,metrics}.json; `verdicts` applies Holm at the end."""
from __future__ import annotations

import json
import time
from concurrent.futures import ProcessPoolExecutor
from functools import partial

import numpy as np
import pandas as pd
import yaml

from ..datasets.registry import REGISTRY
from ..runinfo import ROOT, dump_json, run
from . import stats as S

OUT = ROOT / "results" / "phase3"


def config():
    return yaml.safe_load((ROOT / "configs/phase3.yaml").read_text())


def sub(name):
    c = config()
    return {k: c[k] for k in ("seed", "alpha", "n_boot")} | c[name]


def _ds(*names):
    return {n: {k: REGISTRY[n].get(k) for k in ("doi", "license", "md5", "authentic")} for n in names}


def _gain(a, b, ref, clusters, c, mme):
    r = [S.cluster_ratio(np.asarray(a, float) - np.asarray(b, float), np.asarray(ref, float), k, c["seed"], c["n_boot"], c["alpha"]) for k in clusters]
    return {**S.widest(*r), "mme": mme}


# ---------------------------------------------------------------- 1. interferometer
def interferometer_dev(log):
    """Resolution of the factor 1.99 on runs that Phase 2 had already evaluated."""
    from ..phase2 import atoms as A
    from . import interferometer as I
    c = sub("interferometer")
    runs = A.RIGID_TRAIN + A.RIGID_TEST
    d = {q: I.aligned(*q) for q in runs}
    sk = lambda x, p, a: float(1 - ((x.R - I.rigid_model(p, x, a)) ** 2).mean() / x.R.var(ddof=0))
    names = ["offset", "contrast", "phase_offset", "temperature_uK", "rotation_tilt_factor", "centrifugal_arm_m"]
    out = {"derived": {"rigid_T6": I.coefficients(.006), "pointing_T10": I.coefficients(.01, 0.), "pointing_T10_gain_-1.3%": I.coefficients(.01, -.013),
                       "rigid_arm_m": -I.coefficients(.006)[0] / (A.K_EFF * .006 ** 2), "published_formula_w_ay_T6": 2 * A.K_EFF * .006 ** 2 * (.006 + A.TOF)},
           "geometry": {f"{q[0]}_{q[1]}": I.geometry(x) for q, x in d.items()},
           "controller_phase": {f"{q[0]}_{q[1]}": I.rt_window(*q) for q in runs + A.POINT_NEW}}
    out["log_timing_error_mrad_s"] = {f"{q[0]}_{q[1]}": I.log_timing_error(*q) for q in runs}
    out["fits"] = {}
    views = {"one_axis": (1, lambda x: x), "two_axes_synchronous": (2, I.synchronous), "two_axes_as_logged": (2, lambda x: x),
             "two_axes_as_logged_equal_tilt": (2, lambda x: x.assign(ax=x.ay))}
    for v, (axes, prep) in views.items():
        E = {q: prep(x) for q, x in d.items()}
        T = pd.concat([E[q] for q in A.RIGID_TRAIN], ignore_index=True)
        for free in (False, True):
            p = I.fit_rigid(T, axes, free)
            out["fits"][f"{v}_{'free' if free else 'derived'}"] = {**dict(zip(names, p)), "train_skill": sk(T, p, axes),
                                                                   "held_out_skill": {f"{q[0]}_{q[1]}": sk(E[q], p, axes) for q in A.RIGID_TEST}}
    E = {q: I.synchronous(x) for q, x in d.items()}
    al = pd.concat(E.values(), ignore_index=True)
    rng, n = np.random.default_rng(c["seed"]), len(al)
    idx = [(rng.integers(0, n - 20, n // 20)[:, None] + np.arange(20)).ravel() for _ in range(300)]
    for v, axes in (("all_runs_two_axes", 2), ("all_runs_one_axis", 1)):
        p = I.fit_rigid(al, axes, True)
        B = [I.fit_rigid(al.iloc[i], axes, True, x0=p) for i in idx]
        q = np.quantile(B, [.005, .995], 0)
        out[v] = {k: {"value": x, "ci99": [a, b]} for k, x, a, b in zip(names, p, *q)}
    out["per_run_factor_size"] = {f"{k[0]}_{k[1]}": abs(float(I.fit_rigid(x, 2, True)[4])) for k, x in E.items()}
    g = [x["rate_y_over_x"] * x["ax_over_ay"] for x in out["geometry"].values()]
    out["factor_expected_from_missing_axis"] = float(1 + np.mean(g))
    return out


def interferometer_synthetic(log):
    """SYNTHETIC: precision and coverage of the 2022 test, and whether it can tell the lever arms apart."""
    from . import interferometer as I
    rng, out = np.random.default_rng(1), {}
    cfg = [(T, w / 1e3) for T, W in ((.005, (20, 0, 60, 40, 0, 120, 80, 100, 0, 140, 160)), (.007, (20, 0, 60, 40, 0, 120, 80, 100)), (.010, (20, 0, 60, 40))) for w in W]
    for z in (.128, .148):
        true, C, F = float(np.mean([I.mirror_only(T, z=z) / I.mirror_only(T) for T in (.005, .007, .01)])), [], []
        for i in range(100):
            X = []
            for k, (T, w) in enumerate(cfg):
                ph = np.linspace(-10 * np.pi, 10 * np.pi, 301)
                m = .48 + .15 * np.exp(-(I.envelope(4.5, T) * w) ** 2) * np.cos(ph + I.mirror_only(T, z=z) * w * w + .2 + rng.normal(0, .05))
                X.append({"T": T, "rate": w, "phase": ph, "R": m + rng.normal(0, .02, 301), "run": k})
            F.append(I.curvature_ratio(I.fringe_phases(X), 1))
            if i < 6:
                C.append(I.fit_session([x for x in X if x["rate"] <= .12], 4.5, 1)[0][0])
        out[f"arm_{z}"] = {"true_curvature_ratio": true, "curvature_mean": np.mean([f["value"] for f in F]), "curvature_sd": np.std([f["value"] for f in F]),
                           "half_width_99": np.mean([f["ci99"][1] - f["ci99"][0] for f in F]) / 2, "coverage_99": np.mean([f["ci99"][0] <= true <= f["ci99"][1] for f in F]),
                           "contrast_width_mean": np.mean(C), "contrast_width_sd": np.std(C)}
    return out


def interferometer_2022(log):
    from scipy.optimize import least_squares

    from . import interferometer as I
    c = sub("interferometer")
    temp = json.loads((OUT / "interferometer_dev/metrics.json").read_text())["all_runs_two_axes"]["temperature_uK"]
    allruns = [I.scan(*q) for q in I.SESSION_2022]
    F = I.fringe_phases(allruns)
    # the sign with which the log records the scanned phase is not documented: the likelier one is used
    cur = {sg: I.curvature_ratio(F, sg) for sg in (1, -1)}
    sg = max(cur, key=lambda k: cur[k]["log_likelihood"] if cur[k]["value"] > 0 else -np.inf)
    X = [s for s in allruns if s["rate"] <= c["rate_max"]]
    p, skill = I.fit_session(X, temp["value"], sg)
    rng, B = np.random.default_rng(c["seed"]), []
    Ts = sorted({s["T"] for s in X})
    by = {T: [s for s in X if s["T"] == T] for T in Ts}
    for _ in range(300):
        Y = [by[T][i] for T in Ts for i in rng.integers(0, len(by[T]), len(by[T]))]
        if any(len({s["rate"] for s in Y if s["T"] == T}) < 2 for T in Ts):
            continue
        y = np.concatenate([s["R"] for s in Y])
        B.append(least_squares(lambda q, Y=Y, y=y: I.session_model(q, Y, Ts) - y, p, x_scale=np.r_[1, 1, np.tile([.1, .1, 1], len(Ts))]).x[0])
    lo, hi = np.quantile(B, [.005, .995])
    rel = (temp["ci99"][1] - temp["ci99"][0]) / 2 / temp["value"] / 2                 # uncertainty of the predicted width
    w = {"value": p[0], "ci99": [float(p[0] - np.hypot(p[0] - lo, rel * p[0])), float(p[0] + np.hypot(hi - p[0], rel * p[0]))]}
    out = {"sign": sg, "skill": skill, "runs_fitted": len(X), "bootstraps": len(B), "predicted_from_temperature_uK": temp,
           "temperature_2022_uK": p[0] ** 2 * temp["value"], "contrast_width_ratio": w, "phase_curvature_ratio": cur[sg], "other_sign": cur[-sg]}
    for r in (w, cur[sg]):
        r |= {"margin": c["margin"], "within_margin": bool(r["ci99"][0] >= 1 - c["margin"] and r["ci99"][1] <= 1 + c["margin"])}
    out["expected_curvature_ratio"] = {"quoted_lever_arms": 1.0} | {n: float(np.mean([I.mirror_only(T, **kw) / I.mirror_only(T) for T in Ts]))
                                                                   for n, kw in (("cloud_20_mm_further", {"z": .148}), ("pivot_21_mm_deeper", {"dm": .028}))}
    out["runs"], out["parameters"] = F.to_dict("records"), p
    return out


# ---------------------------------------------------------------- 2-4. adaptive prediction
def fringes_dev(log):
    """EXPLORATORY: atom interferometer sessions that Phase 2 had already evaluated."""
    from . import fringes as F
    with ProcessPoolExecutor(3) as ex:
        return dict(zip(("march_later_runs", "june_after_march", "march_then_june_one_stream"), ex.map(F.compare, ("march", "june", "stream"))))


def _ramsey(qubit, sessions, c, workers=4):
    from . import ramsey as Q
    f = OUT / "ramsey_calibration.json"
    c = c | {"theta": json.loads(f.read_text())}
    Q.blocks(qubit, c["sweeps_per_block"])
    jobs = [(qubit, list(s), c) for s in np.array_split(sessions, len(sessions) // 3)]
    with ProcessPoolExecutor(workers) as ex:
        res = list(ex.map(Q.session_losses, jobs))
    names = list(res[0][1])
    L = {k: np.concatenate([r[1][k] for r in res]) for k in names}
    return L, {k: float(np.mean([r[2][k] for r in res]) * 1e6) for k in names if k != "bayes_memory"}, np.concatenate([r[3] for r in res])


def _ramsey_summary(L, sec, mode, c, qubits):
    m = {k: v.mean(1) for k, v in L.items()}
    out = {"bits_per_outcome": {k: float(v.mean()) for k, v in m.items()}, "first_second": {k: float(v[:, :53].mean()) for k, v in L.items()},
           "microseconds_per_block": sec, "worst_session": {k: float(v.max()) for k, v in m.items()},
           "sessions_worse_than_fixed": {k: int((v > m["fixed"]).sum()) for k, v in m.items()}, "sessions": len(m["fixed"])}
    jump = np.abs(np.diff(mode, axis=1))
    out["frequency_changes"] = {"median_abs_kHz": float(np.median(np.abs(mode))), "share_of_steps_over_5kHz": float((jump > 5).mean())}
    return out


def ramsey_dev(log):
    from . import ramsey as Q
    c = sub("ramsey")
    q = c["development_qubit"]
    dump_json({str(q): list(Q.calibrate(q, c))}, OUT / "ramsey_calibration.json")
    L, sec, mode = _ramsey(q, np.arange(5, 100, 4), c)
    return _ramsey_summary(L, sec, mode, c, [q])


def ramsey_synthetic(log):
    """SYNTHETIC: a stable qubit (no change to find) and a switching qubit."""
    from . import ramsey as Q
    c, rng, out = sub("ramsey"), np.random.default_rng(5), {}
    f, w = Q.grid(c), c["sweeps_per_block"]
    th = np.array([4.4, .87, .486, .49, 0.])
    P = Q.table(th, f)
    for world in ("stable", "switching"):
        S_, B = 6, 3000
        x = np.full((S_, B), int(np.argmin(abs(f - 12))))
        if world == "switching":
            for s in range(S_):
                for b in range(1, B):
                    x[s, b] = x[s, b - 1] if rng.random() > .02 else int(np.argmin(abs(f - rng.choice([-25, 22]))))
        y = rng.binomial(w, P[x]).astype(float)
        cal = rng.binomial(w, P[x]).astype(float)
        b1 = c["bayes_memory"]
        r = {"truth_known": P[x], "fixed": Q.fixed(y, w, cal), "online": Q.online(y, w, cal, c["online_half"]),
             "bayes_memory": Q.bayes(y, w, f, P, b1["drift"], b1["jump"], b1["memory"], b1["half"])[0]}
        out[world] = {k: float(Q.bits(y, v, w).mean()) for k, v in r.items()}
    return out


def ramsey_main(log):
    from . import ramsey as Q
    c = sub("ramsey")
    th = json.loads((OUT / "ramsey_calibration.json").read_text())
    for q in c["test_qubits"]:
        th[str(q)] = list(Q.calibrate(q, c))
    dump_json(th, OUT / "ramsey_calibration.json")
    out, all_ = {"theta": th}, []
    for q in c["test_qubits"]:
        L, sec, mode = _ramsey(q, np.arange(c["calibration_sessions"], 100), c)
        out[f"qubit_{q}"] = _ramsey_summary(L, sec, mode, c, [q])
        out[f"qubit_{q}"]["per_session"] = {k: v.mean(1) for k, v in L.items()}
        all_.append({k: v.mean(1) for k, v in L.items()})
        np.savez_compressed(OUT / "ramsey_main" / f"q{q}_mode.npz", mode=mode.astype(np.int16))
    P = {k: np.concatenate([a[k] for a in all_]) for k in all_[0]}
    hour = np.tile(np.arange(c["calibration_sessions"], 100), len(all_))              # the same session on both qubits is one cluster
    five = hour // 5
    g = lambda a, b, mme: _gain(P[a], P[b], P["fixed"], (hour, five), c, mme)
    free = min(("online", "change_point"), key=lambda k: P[k].mean())
    static = min(("fixed", "periodic"), key=lambda k: P[k].mean())
    out["primary"] = {"R1_physics_vs_model_free": g(free, "bayes_memory", c["mme_physics"]) | {"comparator": free},
                      "R2_adaptive_vs_calibration": g(static, "bayes_memory", c["mme_fixed"]) | {"comparator": static},
                      "R3_memory_vs_plain_bayes": g("bayes", "bayes_memory", c["mme_memory"])}
    out["each_qubit"] = {k: {q: float((a[t["comparator"]] - a["bayes_memory"]).sum() / a["fixed"].sum()) for q, a in zip(c["test_qubits"], all_)}
                         for k, t in out["primary"].items() if "comparator" in t}
    out["guarded_vs_unguarded"] = g("bayes_memory", "bayes_memory_guarded", 0.)
    return out


# ---------------------------------------------------------------- 6. telemetry
def _dates(d):
    return {k: [str(x) for x in v] for k, v in d.items()}


def _tables(split):
    from . import repcode as Q
    jobs = [j for d, v in _dates(split).items() for j in Q.snapshots(d, v)]
    with ProcessPoolExecutor(4) as ex:
        T = pd.concat(ex.map(Q.table, jobs, chunksize=2), ignore_index=True)
    b = [f"n{i}" for i in range(16)]
    T["k"], T["n"] = T[b].sum(axis=1).astype(float), T["bin"] * 16.
    return T


def telemetry_main(log):
    from scipy.special import expit

    from . import repcode as Q
    c = sub("telemetry")
    tr, te = _tables(c["development"]), _tables(c["test"])
    y = [x[k].to_numpy(float) for x in (tr, te) for k in "kn"]
    L, beta = {}, None
    shuffles = {f"shuffled{i}": {"shuffle": c["seed"] + i} for i in range(5)}
    for arm, kw in (("settings", {"telemetry": False}), ("telemetry", {}), *shuffles.items()):
        b = Q.fit(Q.design(tr, **kw), *y[:2])
        z = Q.design(te, **kw) @ b
        L[arm] = Q.loss(*y[2:], expit(z)) * y[3]
        if arm == "settings":
            z0 = z
            z0tr = Q.design(tr, **kw) @ b
        if arm == "telemetry":
            beta = dict(zip(["Z0", "Z1", "X0", "X1"], b[-28:].reshape(4, 7).tolist()))
    L["shuffled"] = np.mean([L.pop(k) for k in shuffles], 0)
    # outcomes of earlier sessions of the same ancilla (causal) and of earlier shots of the same snapshot (causal)
    key = te.device + te.anc.astype(str)
    hist = np.zeros(len(te))
    for cal in np.unique(te.cal):
        now, past = (te.cal == cal).to_numpy(), (te.cal < cal).to_numpy()
        kd = tr.device + tr.anc.astype(str)
        P = pd.concat([pd.DataFrame({"a": kd, "k": tr.k, "e": expit(z0tr) * tr.n}), pd.DataFrame({"a": key[past], "k": te.k[past], "e": expit(z0[past]) * te.n[past]})])
        g = P.groupby("a")[["k", "e"]].sum()
        off = np.log((g.k + 50) / (g.e + 50))
        hist[now] = off.reindex(key[now]).fillna(0).to_numpy()
    L["device_history"] = Q.loss(*y[2:], expit(z0 + hist)) * y[3]
    p0, N = expit(z0), te[[f"n{i}" for i in range(16)]].to_numpy(float)
    b, l = te.bin.to_numpy(float), 0.
    a, t = 20 * p0, np.full(len(te), 20.)
    for i in range(16):
        l = l + Q.loss(N[:, i], b, a / t) * b
        a, t = a + N[:, i], t + b
    L["earlier_shots"] = l
    L["best_constant_per_detector"] = Q.loss(*y[2:], (y[2] / y[3]).clip(1e-4, 1 - 1e-4)) * y[3]
    cl = (key.to_numpy(), te.snapshot.to_numpy(), (te.device + te.cal).to_numpy())
    out = {"rows": len(te), "outcomes": float(y[3].sum()), "snapshots": int(te.snapshot.nunique()), "calibrations": int((te.device + te.cal).nunique()),
           "bits_per_outcome": {k: float(v.sum() / y[3].sum()) for k, v in L.items()}, "slopes": beta,
           "primary": {"T1_calibration_adds_to_settings": _gain(L["settings"], L["telemetry"], L["settings"], cl, c, c["mme"])
                       | {"control": _gain(L["shuffled"], L["telemetry"], L["settings"], cl, c, 0.)}},
           "secondary": {k: _gain(L["settings"], L[k], L["settings"], cl, c, c["mme"]) for k in ("shuffled", "device_history", "earlier_shots", "best_constant_per_detector")}}
    out["by_device"] = {d: {k: float(v[(te.device == d).to_numpy()].sum() / te.n[te.device == d].sum()) for k, v in L.items()} for d in te.device.unique()}
    return out


# ---------------------------------------------------------------- 5. decoding
def ibm_decoding(log):
    from . import repcode as Q
    c = sub("ibm_decoding")
    out = {}
    for name, split in (("development", config()["telemetry"]["development"]), ("test", config()["telemetry"]["test"])):
        jobs = [j for d, v in _dates(split).items() for j in Q.snapshots(d, v)]
        with ProcessPoolExecutor(4) as ex:
            D = pd.concat(ex.map(partial(Q.decode_job, base=c["base"], block_frac=c["block_frac"], strength=c["strength"]), jobs, chunksize=2), ignore_index=True)
        A = ["fixed", "calibration", "online", "online_untempered"]
        out[name] = {"chains": len(D), "shots": int(D.shots.sum()), "logical_error": (D[A].sum() / D.shots.sum()).to_dict(), "update_ms": float(D.update_ms.median()),
                     "by_device": {k: (v[A].sum() / v.shots.sum()).to_dict() for k, v in D.groupby("device")},
                     "by_rounds": {str(k): (v[A].sum() / v.shots.sum()).to_dict() for k, v in D.groupby("rounds")}}
        if name == "test":
            cl = ((D.device + D.chain).to_numpy(), D.snapshot.to_numpy())
            g = lambda a, b, D=D, cl=cl: _gain(D[a], D[b], D["fixed"], cl, c, c["mme"])
            out["primary"] = {"D3_online_vs_tuned_fixed_ibm": g("fixed", "online")}
            out["secondary"] = {"calibration_vs_fixed": g("fixed", "calibration"), "untempered_vs_fixed": g("fixed", "online_untempered")}
    return out


def _google(a):
    from . import decoding as D
    name, c = a
    return D.compare(name, c)


def google_decoding(log):
    c = sub("google_decoding")
    t = time.time()
    with ProcessPoolExecutor(4) as ex:
        R = list(ex.map(_google, [(n, c) for n in c["experiments"][::-1]]))
    out = {"experiments": {r["name"]: {k: v for k, v in r.items() if k != "wrong"} for r in R}, "wall_s": time.time() - t}
    W = {k: np.concatenate([r["wrong"][k] for r in R]) for k in R[0]["wrong"]}
    n = len(R[0]["wrong"]["actual_zero"])
    cl = (np.arange(len(R) * n) // 1000, np.arange(len(R) * n) // 5000)
    ref = W["belief_prior"]
    g = lambda x, y, m: _gain(W[x], W[y], ref, cl, c, m)
    out["logical_error"] = {k: float(v.mean()) for k, v in W.items()}
    out["primary"] = {"D1_adaptive_prior_belief_matching": g("belief_prior", "belief_adaptive", c["mme"])}
    m = c["margin_published"]
    t2 = S.widest(*[S.cluster_ratio(W["published_belief_matching"].astype(float) * (1 + m) - W["belief_adaptive"], ref.astype(float), k, c["seed"], c["n_boot"], c["alpha"]) for k in cl])
    out["primary"]["D2_not_worse_than_published_belief_matching"] = {**t2, "mme": 0., "margin": m}
    out["secondary"] = {"correlated_adaptive_vs_prior": g("correlated_prior", "correlated_adaptive", c["mme"]), "adaptive_vs_first_block_only": g("belief_first_block", "belief_adaptive", 0.),
                        "tensor_network_vs_adaptive": g("belief_adaptive", "published_tensor_network_contraction", 0.),
                        "published_belief_vs_adaptive": g("belief_adaptive", "published_belief_matching", 0.)}
    return out


# ---------------------------------------------------------------- 7. audit
def audit(log):
    from . import audit as A
    c = {k: config()[k] for k in ("seed", "alpha", "n_boot")}
    return {k: getattr(A, k)(c) for k in ("atoms", "transmon", "information", "drift", "pairs", "atom_entropy", "multiplicity")}


def posthoc(log):
    """POST HOC: attempts to explain or break confirmatory results after they were known."""
    from . import posthoc as P
    from . import repcode as Q
    cal = json.loads((OUT / "ramsey_calibration.json").read_text())
    jobs = [j for d, v in _dates(sub("telemetry")["test"]).items() for j in Q.snapshots(d, v)]
    m = json.loads((OUT / "ramsey_main/metrics.json").read_text())
    each = {}
    for q in (2, 4):
        b = m[f"qubit_{q}"]["per_session"]
        k = min(("online", "change_point"), key=lambda n: np.mean(b[n]))
        each[f"qubit_{q}"] = {"comparator": k, **S.cluster_ratio(np.subtract(b[k], b["bayes_memory"]), np.array(b["fixed"]), np.arange(len(b[k])) // 5)}
    return {"mirror_2022": P.mirror_session(json.loads((OUT / "interferometer_2022/metrics.json").read_text())["runs"]),
            "ramsey_time_shuffle": P.ramsey_time_shuffle(sub("ramsey"), cal, [10, 30, 50, 70, 90]), "ramsey_best_model_free_per_qubit": each,
            "ibm_attack": P.attack_ibm(sub("ibm_decoding"), jobs)}


def posthoc_rebased(log):
    """POST HOC: D3 repeated on top of the fixed graph that is best with hindsight on the test data."""
    from . import repcode as Q
    c = sub("ibm_decoding")
    base = json.loads((OUT / "posthoc/metrics.json").read_text())["ibm_attack"]["hindsight_base"]["one"]
    jobs = [j for d, v in _dates(sub("telemetry")["test"]).items() for j in Q.snapshots(d, v)]
    with ProcessPoolExecutor(4) as ex:
        D = pd.concat(ex.map(partial(Q.decode_job, base=base, block_frac=c["block_frac"], strength=c["strength"]), jobs, chunksize=2), ignore_index=True)
    A = ["fixed", "calibration", "online", "online_untempered"]
    cl = ((D.device + D.chain).to_numpy(), D.snapshot.to_numpy())
    return {"base": base, "logical_error": (D[A].sum() / D.shots.sum()).to_dict(),
            "gain_over_hindsight_fixed": {k: _gain(D["fixed"], D[k], D["fixed"], cl, c, 0.) for k in A[1:]}}


PARTS = {  # name: (function, datasets, label)
    "audit": (audit, ("jarlaud2024", "epfl_kono2024", "cooke2020"), "re-analysis of Phase 1 and 2"),
    "interferometer_dev": (interferometer_dev, ("jarlaud2024",), "development data"),
    "interferometer_synthetic": (interferometer_synthetic, (), "SYNTHETIC"),
    "fringes_dev": (fringes_dev, ("jarlaud2024",), "EXPLORATORY: sessions already evaluated in Phase 2"),
    "ramsey_dev": (ramsey_dev, ("npl_ramsey2026",), "development qubit"),
    "ramsey_synthetic": (ramsey_synthetic, (), "SYNTHETIC"),
    "interferometer_2022": (interferometer_2022, ("jarlaud2024",), "confirmatory"),
    "ramsey_main": (ramsey_main, ("npl_ramsey2026",), "confirmatory"),
    "telemetry_main": (telemetry_main, ("ibm_repcode2026",), "confirmatory"),
    "ibm_decoding": (ibm_decoding, ("ibm_repcode2026",), "confirmatory"),
    "google_decoding": (google_decoding, ("google_qec2022",), "confirmatory"),
    "posthoc": (posthoc, ("jarlaud2024", "npl_ramsey2026", "ibm_repcode2026"), "POST HOC"),
    "posthoc_rebased": (posthoc_rebased, ("ibm_repcode2026",), "POST HOC"),
}


def execute(name, log=print):
    f, ds, label = PARTS[name]
    with run(f"phase3/{name}", config(), _ds(*ds), label) as r:
        r.metrics = f(log)
    log(f"{name}: {r.meta['runtime_s']} s")


def verdicts():
    m = {p: json.loads((OUT / p / "metrics.json").read_text()) for p in ("ramsey_main", "telemetry_main", "ibm_decoding", "google_decoding", "interferometer_2022")}
    t = {k: v for p in ("ramsey_main", "telemetry_main", "ibm_decoding", "google_decoding") for k, v in m[p]["primary"].items()}
    for (k, v), p in zip(t.items(), S.holm([v["p_one_sided"] for v in t.values()])):
        v["p_holm"] = float(p)
        v["verdict"] = S.verdict(v, config()["alpha"])
        if "control" in v and v["control"]["ci_low"] <= 0 and not v["verdict"].startswith("not"):
            v["verdict"] = "not supported: shuffled calibration does as well"
    i = m["interferometer_2022"]
    out = {"holm_family": t, "equivalence": {"I1_contrast_width": i["contrast_width_ratio"], "I2_phase_curvature": i["phase_curvature_ratio"]}}
    for v in out["equivalence"].values():
        lo, hi = v["ci99"]
        v["verdict"] = "agrees with the derivation" if v["within_margin"] else "differs from the derivation" if lo > 1 or hi < 1 else "inconclusive"
    dump_json(out, OUT / "verdicts.json")
    return out
