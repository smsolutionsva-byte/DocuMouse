"""POST-HOC checks written after the confirmatory results were seen. They can weaken those results, not strengthen them.

1. The preregistered sham moved whole telemetry rows, and those rows also contain the commanded laser phase. Moving
   them therefore hid a setting that every arm should know. Here only the *raw sensor* is moved in time and all
   features are rebuilt with the correct commanded phase.
2. Sensor of the previous shot: keeps every slow state of the apparatus, loses only what is specific to this shot.
3. The published phase formula with its coefficients fitted on training runs, and with offsets recalibrated on the first
   shots of a new session.
"""
from __future__ import annotations

import numpy as np
from scipy.optimize import least_squares

from . import atoms as A
from . import matched as M
from . import superposition as P


def moved(run, k):
    """Same shots and settings; the raw sensor record is displaced by k shots."""
    return {**run, "pre": np.roll(run["pre"], k, 0), "win": np.roll(run["win"], k, 0)}


def strict(data, lead, cfg, groups):
    """Arms: real sensor | raw sensor moved by 25-75 % of the run | sensor of the previous shot. All see full history."""
    out = {}
    for fam, d in data.items():
        ph = d["physics"]
        f = lambda r: A.telemetry_features(r, lead, fam, ph["sign"], ph["eps"], ph["kflip"])  # noqa: E731
        gs = [g for g in groups if d.get(g)]
        tests = [r for g in gs for r in d[g]]
        const = float(np.concatenate([r["R"] for r in d["train"]]).mean())
        pred = {}
        for arm in ("both", "history", "previous_shot_sensor"):
            acc = 0.
            for s in range(cfg["n_sham"]):
                rng = np.random.default_rng([cfg["seed"], s, 91])

                def X(r):
                    n = len(r["R"])
                    k = int(rng.integers(n // 4, 3 * n // 4))
                    q = {"both": r, "history": moved(r, k), "previous_shot_sensor": moved(r, 1)}[arm]
                    return np.hstack([A.settings_features(r), r["H"], f(q)])
                m = M.regressor(cfg["learner"], cfg["seed"] + s).fit(np.vstack([X(r) for r in d["train"]]), np.concatenate([r["R"] for r in d["train"]]))
                acc = acc + m.predict(np.vstack([X(r) for r in tests])) / cfg["n_sham"]
            pred[arm] = acc
        k = 0
        for g in gs:
            y = np.concatenate([r["R"] for r in d[g]])
            p = {a: v[k:k + len(y)] for a, v in pred.items()} | {"constant": np.full(len(y), const)}
            p["physics"] = p["constant"]
            out[(fam, g)] = {"y": y, "pred": p, "len": [len(r["R"]) for r in d[g]], "loss": {a: (y - v) ** 2 for a, v in p.items()}}
            k += len(y)
    return out


# ---------------------------------------------------------------- published form, fitted coefficients
def _x(run, lead):
    e = A.inertial_estimate(run, lead)
    k = "lin" if lead is not None and lead <= 200 else "hold"
    return e[f"om_{k}"] / 1e3, e[f"ay_{k}"], run["phase"]


def form(p, om, ay, ph):
    """R0 + C exp(-(s w)^2) cos(phase + a w^2 + b w a_y + c w + d): the terms of Eqs. (1)-(4), free coefficients."""
    a, b, c, d, s, r0, cc = p
    return r0 + cc * np.exp(-(s * om) ** 2) * np.cos(ph + a * om ** 2 + b * om * ay + c * om + d)


def theory(mode, t_int):
    k = A.K_EFF * t_int ** 2
    if mode == "rigid":
        return k * A.Z_CA, 2 * k * (t_int + A.TOF), np.sqrt(2 * 1.380649e-23 * A.TEMP / (86.909 * 1.66053907e-27)) * k
    return k * (A.Z_CA - 2 * A.Z_MA - A.D_M + 3 * t_int * (A.G * A.TOF + A.V_REC)), k * t_int, 0.


def fit_form(runs, mode, starts=60, seed=0):
    """Separate coefficients per beam direction; multi-start least squares on training runs only."""
    out = {}
    for kd in np.unique(np.concatenate([r["kdir"] for r in runs])):
        om, ay, ph = (np.concatenate(v) for v in zip(*[[u[r["kdir"] == kd] for u in _x(r, None)] for r in runs]))
        y = np.concatenate([r["R"][r["kdir"] == kd] for r in runs])
        ta, tb, ts = theory(mode, runs[0]["T"])
        rng = np.random.default_rng([seed, int(kd) + 1])
        best = None
        for _ in range(starts):
            x0 = [ta * rng.normal(1, .5), rng.choice([-1, 1]) * tb * rng.uniform(.5, 2.5), 10 * rng.normal(), rng.uniform(-3, 3), ts or 1., .48, .12]
            s = least_squares(lambda p: form(p, om, ay, ph) - y, x0, x_scale=[50, 10, 5, 1, 5, .1, .1], max_nfev=200)
            if best is None or s.cost < best.cost:
                best = s
        J = np.linalg.pinv(best.jac.T @ best.jac) * 2 * best.cost / (len(y) - 7)
        out[int(kd)] = {"p": best.x, "se": np.sqrt(np.diag(J)), "train_skill": float(1 - 2 * best.cost / ((y - y.mean()) ** 2).sum())}
    return out


def predict_form(fit, run, lead):
    om, ay, ph = _x(run, lead)
    v = np.empty(len(om))
    for kd, f in fit.items():
        m = run["kdir"] == kd
        v[m] = form(f["p"], om[m], ay[m], ph[m])
    return v


def recalibrated(fit, run, n):
    """Refit only offset, contrast and phase offset on the first n shots of a run; return forecasts for the others."""
    om, ay, ph = _x(run, None)
    v = np.full(len(om), np.nan)
    for kd, f in fit.items():
        m = np.flatnonzero(run["kdir"] == kd)
        tr = m[m < n]
        if len(tr) < 5:
            continue
        a, b, c, _, s, r0, cc = f["p"]
        q = om * (a * om + b * ay + c) + ph
        E = np.exp(-(s * om) ** 2)
        X = np.stack([np.ones(len(om)), E * np.cos(q), E * np.sin(q)], 1)
        w0 = np.array([r0, cc * np.cos(f["p"][3]), -cc * np.sin(f["p"][3])])
        L = np.diag([.5, 2., 2.])                              # weak pull towards the old session
        w = w0 + np.linalg.solve(X[tr].T @ X[tr] + L, X[tr].T @ (run["R"][tr] - X[tr] @ w0))
        v[m] = X[m] @ w
    v[:n] = np.nan
    return v


def run(cfg, log=print):
    data = P.prepare(P.load_all())
    out = {"post_hoc": True}
    unseen = lambda key, i: key == ("pointing", "new") or (key == ("rigid", "test") and i == 1)  # noqa: E731
    ev = {"nowcast": strict(data, None, cfg, ("test", "new", "static")), "early": strict(data, cfg["early_ms"], cfg, ("test", "static"))}
    log("strict sham done")
    t = {}
    for ref in ("history", "previous_shot_sensor"):
        t[ref] = {"H1_nowcast": P.pool(ev["nowcast"], P.SEEN, ref, "both", cfg), "H2_early_warning": P.pool(ev["early"], P.SEEN, ref, "both", cfg),
                  "H3_unseen_conditions": P.pool(ev["nowcast"], [("rigid", "test"), ("pointing", "new")], ref, "both", cfg, unseen),
                  "H3_double_rotation_only": P.pool(ev["nowcast"], [("rigid", "test")], ref, "both", cfg, unseen),
                  "H3_three_months_later_only": P.pool(ev["nowcast"], [("pointing", "new")], ref, "both", cfg),
                  "apparatus_at_rest": P.pool(ev["nowcast"], [("pointing", "static")], ref, "both", cfg),
                  "apparatus_at_rest_early": P.pool(ev["early"], [("pointing", "static")], ref, "both", cfg)}
    out["gain_against"] = t
    out["skill"] = {k: {n: {a: b for a, b in v.items() if a != "physics"} for n, v in P.skill_table(e).items()} for k, e in ev.items()}

    fits = {fam: fit_form(d["train"], fam) for fam, d in data.items()}
    log("published form fitted")
    names = ["w2", "w_ay", "w", "phase", "contrast_s", "R0", "C"]
    out["published_form"] = {}
    for fam, d in data.items():
        ta, tb, ts = theory(fam, d["train"][0]["T"])
        o = {"theory": {"w2": ta, "w_ay": tb, "contrast_s": ts},
             "fitted": {str(k): {"train_skill": f["train_skill"], **{n: [float(a), float(s)] for n, a, s in zip(names, f["p"], f["se"])}} for k, f in fits[fam].items()}, "skill": {}}
        const = float(np.concatenate([r["R"] for r in d["train"]]).mean())
        sk = lambda rs, fn: float(1 - sum(((r["R"] - fn(r)) ** 2).sum() for r in rs) / sum(((r["R"] - const) ** 2).sum() for r in rs))  # noqa: E731
        for g in ("test", "new", "static"):
            if d.get(g):
                o["skill"][g] = {"nowcast": sk(d[g], lambda r: predict_form(fits[fam], r, None))} | (
                    {str(l): sk(d[g], lambda r, l=l: predict_form(fits[fam], r, l)) for l in cfg["leads_ms"]} if g == "test" else {})
        # held-out bits
        o["against_trees"] = {}
        for g in ("test", "new"):
            if d.get(g):
                e = ev["nowcast"][(fam, g)]
                pf = (e["y"] - np.concatenate([predict_form(fits[fam], r, None) for r in d[g]])) ** 2
                ids = M.blocks(e["len"], cfg["block"])
                o["against_trees"][g] = {"form_over_history": M.paired_gain(e["loss"]["history"], pf, e["loss"]["constant"], ids, cfg["n_boot"], cfg["seed"], cfg["alpha"]),
                                         "form_over_trees": M.paired_gain(e["loss"]["both"], pf, e["loss"]["constant"], ids, cfg["n_boot"], cfg["seed"], cfg["alpha"])}
        o["recalibrated"] = {}
        for g in ("test", "new"):
            for n in cfg["cold_n"]:
                rs = [r for r in d.get(g, []) if len(r["R"]) > n + 40]
                if not rs:
                    continue
                L = {"constant": [], "frozen": [], "recalibrated": [], "history_fringe": []}
                for r in rs:
                    v = recalibrated(fits[fam], r, n)
                    ok = np.isfinite(v)
                    y = r["R"][ok]
                    L["constant"].append((y - r["R"][:n].mean()) ** 2)
                    L["frozen"].append((y - predict_form(fits[fam], r, None)[ok]) ** 2)
                    L["recalibrated"].append((y - v[ok]) ** 2)
                    L["history_fringe"].append((y - r["H"][ok, 11]) ** 2)
                c = np.concatenate(L["constant"])
                ids = M.blocks([len(x) for x in L["constant"]], cfg["block"])
                o["recalibrated"].setdefault(g, {})[str(n)] = {"skill": {a: float(1 - np.concatenate(v).mean() / c.mean()) for a, v in L.items()},
                    "over_constant": M.paired_gain(c, np.concatenate(L["recalibrated"]), c, ids, cfg["n_boot"], cfg["seed"], cfg["alpha"])}
        out["published_form"][fam] = o

    # Is the June session unpredictable, or only different? Learn from its first two runs, score its last two.
    new = data["pointing"]["new"]
    f = fit_form(new[:2], "pointing")
    sub = {"pointing": {**data["pointing"], "train": new[:2], "test": new[2:], "new": None}}
    e = strict(sub, None, cfg, ("test",))
    y = np.concatenate([r["R"] for r in new[2:]])
    pf = np.concatenate([predict_form(f, r, None) for r in new[2:]])
    key = ("pointing", "test")
    e[key]["loss"]["form"] = (y - pf) ** 2
    out["june_trained_on_june"] = {
        "skill": {a: float(1 - v.mean() / e[key]["loss"]["constant"].mean()) for a, v in e[key]["loss"].items() if a != "physics"},
        "trees_over_history": P.pool(e, [key], "history", "both", cfg), "form_over_history": P.pool(e, [key], "history", "form", cfg),
        "fitted": {str(k): {"train_skill": v["train_skill"], **{n: [float(a), float(b)] for n, a, b in zip(names, v["p"], v["se"])}} for k, v in f.items()},
        "sessions": {g: {"tilt_deg_1_99": np.degrees(np.arcsin(np.clip(np.quantile(np.concatenate([A.inertial_estimate(r, None)["ay_hold"] for r in rs]), [.01, .99]) / A.G, -1, 1))).tolist(),
                         "beam_directions": sorted({int(k) for r in rs for k in np.unique(r["kdir"])}),
                         "distinct_commanded_phases": int(len(np.unique(np.concatenate([np.mod(r["phase"], 2 * np.pi).round(3) for r in rs]))))}
                     for g, rs in (("march_train", data["pointing"]["train"]), ("june", new))}}
    return out


# ---------------------------------------------------------------- drift: which captures decide the pooled number?
def drift(cfg):
    from . import drift as D
    tabs, rec, sp = D.dataset(cfg, cfg["primary_horizon"])
    te = [i for i, s in enumerate(sp) if s != "train"]
    pred = M.fit_arms([r for r, s in zip(rec, sp) if s == "train"], [rec[i] for i in te], cfg["learner"], cfg["seed"], ("history", "both"), cfg["n_sham"])
    rows = []
    for j, i in enumerate(te):
        y = rec[i][3]
        l0, lh, lb = (y ** 2).mean(), ((y - pred["history"][j]) ** 2).mean(), ((y - pred["both"][j]) ** 2).mean()
        rows.append({"capture": tabs[i]["name"], "site": tabs[i]["site"], "rows": len(y), "rmse_running_mean": float(np.sqrt(l0)),
                     "median_abs": float(np.median(np.abs(y))), "gain": float((lh - lb) / l0)})
    rms = np.array([r["rmse_running_mean"] for r in rows])
    odd = rms > 10 * np.median(rms)
    share = float((rms ** 2 * [r["rows"] for r in rows])[odd].sum() / (rms ** 2 * [r["rows"] for r in rows]).sum())
    keep = [j for j in range(len(te)) if not odd[j]]
    y, h, b = (np.concatenate(v) for v in zip(*[(rec[te[j]][3], pred["history"][j], pred["both"][j]) for j in keep]))
    ids = M.blocks([len(rec[te[j]][3]) for j in keep], cfg["block"])
    from scipy.stats import binomtest
    g = np.array([r["gain"] for r in rows])
    return {"post_hoc": True, "captures": rows, "captures_with_rmse_over_10x_median": int(odd.sum()), "their_share_of_pooled_loss": share,
            "pooled_without_them": M.paired_gain((y - h) ** 2, (y - b) ** 2, y ** 2, ids, cfg["n_boot"], cfg["seed"], cfg["alpha"]),
            "captures_improved": int((g > 0).sum()), "captures_total": len(g), "median_gain": float(np.median(g)),
            "sign_test_p_one_sided": float(binomtest(int((g > 0).sum()), len(g), alternative="greater").pvalue)}


# ---------------------------------------------------------------- joint errors in the preparation files
def preparation_timing():
    """Both qubits prepared in G: are joint 'errors' confined to the same shot (crosstalk) or clustered in time (bursts)?"""
    from ..datasets import epfl
    out = {}
    for fig in ("Fig6", "Fig3d"):
        raw = epfl.raw_dir() / fig
        clf = epfl.classifiers(raw)
        c = np.load(raw / "617.npy")
        refs = [np.load(raw / f"{k}.npy") for k in (617, 618)]
        from sklearn.decomposition import PCA
        xy = lambda v: np.stack([v.real, v.imag], 1)  # noqa: E731
        y = []
        for q in (0, 1):
            pc = PCA(2).fit(np.vstack([xy(refs[0][q]), xy(refs[1][q])]))
            y.append(clf[q][1].predict(pc.transform(xy(c[q])) / epfl.NORMS[q] * clf[q][0]) > 0)
        a, b = y
        n, m = len(a), a.mean() * b.mean()
        lag = {}
        for k in (0, 1, 2, 3, 5, 10, 20, 50, 100, 1000):
            v = .5 * ((a[:n - k] & b[k:]).mean() + (a[k:] & b[:n - k]).mean())
            lag[str(k)] = float(v / m)
        out[fig] = {"shots": n, "error_rates": [float(a.mean()), float(b.mean())], "joint_same_shot": int((a & b).sum()),
                    "expected_if_independent": float(n * m), "ratio_by_shot_lag": lag, "poisson_sd_of_ratio": float(1 / np.sqrt(n * m))}
    return out


def common_rate(y, block, n_boot=2000, seed=0, ks=range(1, 9)):
    """Theory check. If both qubits only share a fluctuating rate, cross(k) follows sqrt(auto0(k) auto1(k)) at every lag,
    including the value at lag 0 extrapolated from lags >= 1. Direct coupling or crosstalk adds a spike at lag 0 only.
    """
    from .pairs import lagged_joint
    ks = np.array(list(ks))
    n = y.shape[1] // block * block
    y = y[:, :n]
    X = lagged_joint(y, [0] + [s * k for k in ks for s in (1, -1)])
    cross = np.vstack([X[:1], (X[1::2] + X[2::2]) / 2])
    auto = [lagged_joint(np.stack([y[q], y[q]]), ks) for q in (0, 1)]
    m = [y[q].mean(1) for q in (0, 1)]
    g = lambda v: v.reshape(*v.shape[:-1], -1, block).mean(-1)  # noqa: E731
    cross, a0, a1, m0, m1 = g(cross), g(auto[0]), g(auto[1]), g(m[0]), g(m[1])

    def stat(ix):
        c = cross[:, ix].mean(1) / (m0[ix].mean() * m1[ix].mean())
        a = np.sqrt(a0[:, ix].mean(1) * a1[:, ix].mean(1)) / (m0[ix].mean() * m1[ix].mean())
        r = c[1:] / a
        pred = np.polyval(np.polyfit(ks, a, 2), 0) * r.mean()
        return np.r_[c[0], pred, c[0] / pred - 1, r]
    k = cross.shape[1]
    rng = np.random.default_rng(seed)
    o = stat(np.arange(k))
    b = np.array([stat(rng.integers(0, k, k)) for _ in range(n_boot)])
    ci = np.quantile(b, [.005, .995], 0)
    return {"observed_lag0": o[0], "predicted_lag0_from_shared_rate": o[1], "excess_over_shared_rate": o[2], "excess_ci99": ci[:, 2].tolist(),
            "cross_over_auto_by_lag": o[3:].tolist(), "cross_over_auto_ci99": ci[:, 3:].tolist(), "lags": ks.tolist(), "blocks": k}
