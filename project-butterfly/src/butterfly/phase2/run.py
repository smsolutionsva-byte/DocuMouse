"""Phase 2 runner. Every part writes results/phase2/<part>/{run,metrics}.json; `verdicts` applies Holm at the end."""
from __future__ import annotations

import json
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import yaml

from ..datasets.registry import REGISTRY
from ..runinfo import ROOT, dump_json, run

OUT = ROOT / "results" / "phase2"


def config():
    return yaml.safe_load((ROOT / "configs/phase2.yaml").read_text())


def sub(name):
    c = config()
    return {k: c[k] for k in ("seed", "alpha", "n_boot")} | c[name]


def _ds(*names):
    return {n: {k: REGISTRY[n].get(k) for k in ("doi", "license", "md5", "authentic")} for n in names}


# ---------------------------------------------------------------- superposition (atoms)
def atoms_semisynthetic(log):
    from . import superposition as P
    c = sub("superposition")
    return {k: P.semi_synthetic(k == "coupled", c, log) for k in ("coupled", "null")}


def atoms_main(log):
    from . import superposition as P
    c = sub("superposition")
    data = P.prepare(P.load_all())
    t, ev = P.primary(data, c, log)
    np.savez_compressed(OUT / "atoms_main" / "forecasts.npz", **{
        f"{n}|{f}|{g}|{a}": v.astype(np.float32) for n, e in ev.items() for (f, g), d in e.items() for a, v in {**d["pred"], "y": d["y"]}.items()})
    return {"primary": t, **P.secondary(data, ev, c, log)}


def atoms_controls(log):
    from . import superposition as P
    return P.controls(P.prepare(P.load_all()), sub("superposition"))


def atoms_cold_start(log):
    from . import superposition as P
    return P.cold_start(P.prepare(P.load_all()), sub("superposition"))


def atoms_followup(log):
    from . import followup
    return followup.run(sub("superposition"), log)


# ---------------------------------------------------------------- shocks
def shock_validation(log):
    from . import shock as K
    c = sub("shock") | {"train_every": 1, "test_every": 1}
    env, _ = K.reference_envelope()
    on = K.onsets(env)
    on = on[on < 12000]
    out = {}
    for k in ("coupled", "null"):
        r = K.run_tasks(K.synthetic(200, 12000, env, on, 1, k == "coupled"), env, c, log, on=on)
        out[k] = {"sensor_over_history": K.gain(r, "history", "both", c), "skill": {a: float(1 - v.sum() / r["loss"]["constant"].sum()) for a, v in r["loss"].items()}}
    return out


def shock_main(log):
    from . import shock as K
    c = sub("shock")
    env, _ = K.reference_envelope()
    y, info = K.binarise(321)
    log(info)
    r = K.run_tasks(y, env, c, log)
    H4 = K.gain(r, "history", "both", c) | {"mme": c["mme"]}
    out = {"primary": {"H4_sudden_shock": H4}, "labels": info, "onsets_ms": r["onsets"].tolist(), "event_rate": r["base"],
           "skill": {a: float(1 - v.sum() / r["loss"]["constant"].sum()) for a, v in r["loss"].items()},
           "contrasts": {"sensor_beats_history": K.gain(r, "history", "sensor", c), "history_adds_to_sensor": K.gain(r, "sensor", "both", c),
                         "history_beats_nothing": K.gain(r, "neither", "history", c), "schedule_known_beats_both": K.gain(r, "both", "schedule_known", c)},
           "cold_start_by_strike": K.by_shock_number(r, c), "early_warning": K.early_warning(y, env, c)}
    n = 1000
    prof = [float(np.mean(r["y"][:, r["t"] % n == k])) for k in range(n)]
    out["profile_by_ms"] = {"measured": prof, **{a: [float(r["pred"][a][:, r["t"] % n == k].mean()) for k in range(n)] for a in ("history", "both")},
                            "envelope_v": [float(np.mean(env[k::n][:32])) for k in range(n)]}
    return out


def shock_air(log):
    from . import shock as K
    env, _ = K.reference_envelope()
    a, ia = K.binarise(321)
    b, ib = K.binarise(419)
    return {"archived_air_shot_vibration_is_a_copy_of_the_strike_file": K.air_shot_sensor_is_a_copy(), "labels": {"strike": ia, "air_shot": ib},
            "response": K.air_shot(a, b, K.onsets(env), sub("shock"))}


# ---------------------------------------------------------------- drift
def drift_validation(log):
    from . import drift as D
    c = sub("drift")
    return {f"{s:g} nm/s2/K": {g: v for g, v in D.run_horizon(c, c["primary_horizon"], simulate=D.simulator(c, s)).items() if g in ("all", "same_site", "new_site")}
            for s in (0., 20., 60.)}


def drift_main(log):
    from . import drift as D
    c = sub("drift")
    out = {"horizons": {str(h): D.run_horizon(c, h) for h in c["horizons"]}}
    out["primary"] = {"H5_calibration_drift": out["horizons"][str(c["primary_horizon"])]["all"]["telemetry_over_history"] | {"mme": c["mme"]}}
    out["other_learners"] = {l: {g: v for g, v in D.run_horizon(c, c["primary_horizon"], l).items() if g in ("all", "same_site", "new_site")} for l in c["other_learners"]}
    return out


def drift_followup(log):
    from . import followup
    return followup.drift(sub("drift"))


# ---------------------------------------------------------------- two-qubit residual
def _world(a):
    from . import pairs as P
    prof, b, ids, b1, period, amp, sim, seed, c = a
    return P.same_shot_ratio(P.shared_rate_world(prof, b, amp, ids, sim, seed), b1, period, c)


def pairs_main(log):
    from . import pairs as P
    c = sub("pairs")
    y, re, im, clf = P.load_hammer()
    period = P.hammer_period_ms()
    nt, off = y.shape[2], np.zeros(y.shape[1])
    b1, ids = P.phase_view(off, nt, period, period)
    b10, _ = P.phase_view(off, nt, 150, period)
    r = P.same_shot_ratio(y, b1, period, c)
    log(r)
    out = {"primary": {"H6_same_shot_excess": r | {"mme": c["mme"]}}, "period_ms": period}
    C, E = P._phase_counts(y, b10, 150)
    prof = C.sum(1) / E.sum(0)
    out["profile"] = prof.tolist()
    amp = P.cycle_strength_sd(y, ids, b10, prof)
    out["cycle_strength_log_sd"] = amp
    jobs = [(prof, b10, ids, b1, period, float(np.mean(amp)), 0., 10_000 + i, c | {"n_boot": 200}) for i in range(c["calibration_worlds"])]
    with ProcessPoolExecutor(4) as ex:
        w = list(ex.map(_world, jobs, chunksize=5))
    g = np.array([x["gain"] for x in w])
    out["synthetic_null_calibration"] = {"worlds": len(g), "gain_mean": float(g.mean()), "gain_sd": float(g.std(ddof=1)), "largest": float(g.max()),
                                         "p_simulated": float((1 + (g >= r["gain"]).sum()) / (len(g) + 1)),
                                         "false_positive_rate_at_1_percent": float(np.mean([x["p_one_sided"] <= .01 for x in w]))}
    out["conditional_mi_10ms_bins"] = P.conditional_excess(y, b10, 150, c, c["n_perm"])
    lc = P.lag_curves(y)
    out["lag_curves"], out["simultaneous"] = lc, P.simultaneous_component(lc)
    out["strict_labels"] = P.same_shot_ratio(P.strict_labels(re, im, clf), b1, period, c)
    out["readout"] = {"preparations": P.crosstalk_from_preparations(c), "state_dependent_shift": P.state_dependent_shift(re, im, clf, y)}
    return out


def pairs_phase1(log):
    """Second look at the Phase 1 run and at tube-off data. Exploratory: these data suggested the hypothesis."""
    from ..datasets import epfl
    from ..telemetry.phase import PERIOD_MS
    from . import pairs as P
    c = sub("pairs")
    s, off = epfl.load()
    y = (s > 0).astype(np.uint8)
    nb = int(round(PERIOD_MS))
    out = {}
    b1, _ = P.phase_view(off, y.shape[2], nb, PERIOD_MS)
    out["all_3100_sequences"] = P.same_shot_ratio(y, b1, nb, c, block=10)
    lc = P.lag_curves(y)
    out["lag_curves"], out["simultaneous"] = lc, P.simultaneous_component(lc)
    out["by_fifth"] = [P.same_shot_ratio(y[:, k:k + 620], b1[k:k + 620], nb, c | {"n_boot": 1000}, block=10) for k in range(0, 3100, 620)]
    log("751 ratios done")
    seqs = np.arange(0, 3100, 5)
    re, im, o = P.load_751_iq(seqs)
    clf = epfl.classifiers(epfl.raw_dir() / "Fig3d")
    ys = y[:, seqs]
    out["readout"] = {"state_dependent_shift": P.state_dependent_shift(re, im, clf, ys)}
    bs, _ = P.phase_view(o, y.shape[2], nb, PERIOD_MS)
    out["strict_labels"] = {"strict": P.same_shot_ratio(P.strict_labels(re, im, clf), bs, nb, c | {"n_boot": 1000}, 5),
                            "standard_same_sequences": P.same_shot_ratio(ys, bs, nb, c | {"n_boot": 1000}, 5)}
    raw = epfl.raw_dir() / "Fig2"
    for name, pat in (("tube_off", "*774, 797*_r.npy"), ("tube_on", "*582*_r.npy")):
        r = np.load(next(raw.glob(pat)))
        z = np.stack([(r[q] / epfl.NORMS[q] > 0) for q in (0, 1)]).astype(np.uint8)
        out[name] = P.same_shot_ratio(z, np.zeros(z.shape[1:], int), 1, c) | {"shape": list(z.shape), "note": "no phase information: expected ratio set to 1"}
    return out


def pairs_followup(log):
    from ..datasets import epfl
    from . import followup, pairs
    out = {"post_hoc": True, "preparation_files": followup.preparation_timing()}
    out["shared_rate_run_751"] = followup.common_rate((epfl.load()[0] > 0).astype(np.uint8), 10)
    # SYNTHETIC reference worlds with the measured profile shape: shared rate only, and with same-shot coupling added
    b, ids = pairs.phase_view(np.random.default_rng(1).uniform(0, 715, 1000), 4096, 72, 715.)
    prof = np.stack([.004 + .1 * (np.arange(72) >= 20) * np.exp(-np.maximum(np.arange(72) - 20, 0) / 3.)] * 2)
    out["synthetic"] = {k: followup.common_rate(pairs.shared_rate_world(prof, b, .4, ids, v, 5), 10, 500) for k, v in (("shared_rate_only", 0.), ("with_same_shot_coupling", 2e-4))}
    return out


# ---------------------------------------------------------------- simulations
def _mm(a):
    from . import mismatch as X
    return X.replicate(*a)


def mismatch_main(log):
    from . import matched as M
    from . import mismatch as X
    c = sub("mismatch")
    out = {"synthetic": True, "pilot_table": X.pilot_table(), "rows": {}}
    raw = {}
    with ProcessPoolExecutor(4) as ex:
        for d in c["distances"]:
            jobs = [(d, m, c, s) for m in X.MECHS for s in range(c["replicates"])]
            res = list(ex.map(_mm, jobs, chunksize=2))
            raw[d] = {m: [r for (_, mm, _, _), r in zip(jobs, res) if mm == m] for m in X.MECHS}
            out["rows"][str(d)] = {m: {k: {"mean": float(np.mean([r[k] for r in v])), "se": float(np.std([r[k] for r in v], ddof=1) / np.sqrt(len(v)))}
                                       for k in v[0]} for m, v in raw[d].items()}
            log(f"mismatch d={d} done")
    n = c["primary_checkpoint"]
    tot = lambda d, k, ms=X.MECHS: np.array([sum(raw[d][m][s][k] for m in ms) for s in range(c["replicates"])])  # noqa: E731
    g = lambda d, a, b, ms=X.MECHS: M.paired_gain(tot(d, a, ms), tot(d, b, ms), tot(d, a, ms), np.arange(c["replicates"]), c["n_boot"], c["seed"], c["alpha"])  # noqa: E731
    out["primary"] = {"H7_adaptive_decoder": g(c["primary_distance"], "static", f"windowed@{n}") | {"mme": c["mme"]}}
    out["contrasts"] = {str(d): {"adaptive_vs_static_by_mechanism": {m: g(d, "static", f"windowed@{n}", [m]) for m in X.MECHS},
                                 "flag_vs_unflagged": {str(k): g(d, f"windowed@{k}", f"flagged@{k}") for k in c["checkpoints"]},
                                 "sham_flag_vs_unflagged": {str(k): g(d, f"windowed@{k}", f"sham_flag@{k}") for k in c["checkpoints"]},
                                 "informed_vs_static": {m: g(d, "static", "informed", [m]) for m in X.MECHS}} for d in c["distances"]}
    return out


def regimes_main(log):
    from . import regimes as R
    return R.run(sub("regimes"))


PARTS = {
    "atoms_semisynthetic": (atoms_semisynthetic, ("jarlaud2024",), "SEMI-SYNTHETIC: recorded telemetry, simulated outcomes"),
    "atoms_main": (atoms_main, ("jarlaud2024",), "REAL DATA: atoms in superposition"),
    "atoms_controls": (atoms_controls, ("jarlaud2024",), "REAL DATA: negative controls"),
    "atoms_cold_start": (atoms_cold_start, ("jarlaud2024",), "REAL DATA: learning curves"),
    "atoms_followup": (atoms_followup, ("jarlaud2024",), "REAL DATA: POST-HOC checks of H1-H3, written after the results were seen"),
    "shock_validation": (shock_validation, ("epfl_kono2024",), "SYNTHETIC outcomes, recorded reference sensor"),
    "shock_main": (shock_main, ("epfl_kono2024",), "REAL HARDWARE DATA (EPFL run 321)"),
    "shock_air": (shock_air, ("epfl_kono2024",), "REAL HARDWARE DATA (EPFL runs 321, 419)"),
    "drift_validation": (drift_validation, ("cooke2020",), "SEMI-SYNTHETIC: recorded sensors, simulated gravity"),
    "drift_main": (drift_main, ("cooke2020",), "REAL DATA: absolute atom gravimeter"),
    "pairs_main": (pairs_main, ("epfl_kono2024",), "REAL HARDWARE DATA (EPFL run 833)"),
    "pairs_phase1": (pairs_phase1, ("epfl_kono2024",), "REAL HARDWARE DATA (EPFL run 751) - EXPLORATORY"),
    "drift_followup": (drift_followup, ("cooke2020",), "REAL DATA: POST-HOC, which captures decide H5"),
    "pairs_followup": (pairs_followup, ("epfl_kono2024",), "REAL HARDWARE DATA: POST-HOC, timing of joint errors in preparation files"),
    "mismatch": (mismatch_main, (), "SYNTHETIC SIMULATION"),
    "regimes": (regimes_main, (), "SYNTHETIC SIMULATION"),
}


def verdicts():
    """Holm over the real-data primaries H1-H6; H7 is a simulation and stands alone."""
    from .matched import verdicts as V
    t = {}
    for p in ("atoms_main", "shock_main", "drift_main", "pairs_main"):
        t |= json.loads((OUT / p / "metrics.json").read_text())["primary"]
    a = config()["alpha"]
    out = {"real_data": V(t, a), "simulation": V(json.loads((OUT / "mismatch/metrics.json").read_text())["primary"], a)}
    dump_json(out, OUT / "verdicts.json")
    return out


def run_parts(names, log):
    for n in (PARTS if names == "all" else names.split(",")):
        if n == "verdicts":
            for k, v in (verdicts()["real_data"] | verdicts()["simulation"]).items():
                log(k, {x: round(v[x], 4) for x in ("gain", "ci_low", "ci_high", "p_holm")}, v["verdict"])
            continue
        f, ds, label = PARTS[n]
        with run(f"phase2/{n}", config(), _ds(*ds), label) as r:
            r.metrics = f(log)
        log(f"phase2/{n} done")
    if names == "all":
        run_parts("verdicts", log)
