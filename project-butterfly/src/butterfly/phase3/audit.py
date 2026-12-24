"""Independent audit of the Phase 1 and Phase 2 statistics.

Nothing is imported from the statistics code of those phases. Inputs are the committed per-shot forecasts and per-sequence
losses, the committed metrics, and the raw measurement tables. Earlier reports are not edited; corrections are listed in
REPORT_PHASE3.md.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
from scipy import stats as sps

from ..runinfo import ROOT, data_dir
from . import stats as S

R = ROOT / "results"
RUNS = {("rigid", "test"): [500, 500], ("pointing", "test"): None, ("pointing", "new"): [500] * 4}


def _j(p):
    return json.loads((R / p / "metrics.json").read_text())


def _run_ids(fam, grp, n):
    from ..phase2 import atoms as A
    runs = {("rigid", "test"): A.RIGID_TEST, ("pointing", "test"): A.POINT_TEST, ("pointing", "new"): A.POINT_NEW}[fam, grp]
    ln = [len(A.load(*q)["R"]) for q in runs]
    assert sum(ln) == n
    return np.repeat([f"{d}_{r}" for d, r in runs], ln)


def atoms(c):
    """H1-H3 with whole runs as clusters (about 6 min each) instead of blocks of 20 shots."""
    z = np.load(R / "phase2/atoms_main/forecasts.npz")
    out = {}
    for name, task, groups in (("H1", "nowcast", [("rigid", "test"), ("pointing", "test")]), ("H2", "early", [("rigid", "test"), ("pointing", "test")]),
                               ("H3_june", "nowcast", [("pointing", "new")])):
        num, den, cl, per = [], [], [], {}
        for g in groups:
            f = {k: z[f"{task}|{g[0]}|{g[1]}|{k}"].astype(float) for k in ("y", "history", "both", "constant")}
            q = _run_ids(*g, len(f["y"]))
            a, b = (f["y"] - f["history"]) ** 2 - (f["y"] - f["both"]) ** 2, (f["y"] - f["constant"]) ** 2
            num.append(a), den.append(b), cl.append(q)
            per |= {r: float(a[q == r].sum() / b[q == r].sum()) for r in np.unique(q)}
        a, b, q = map(np.concatenate, (num, den, cl))
        t = S.cluster_ratio(a, b, q, c["seed"], c["n_boot"], c["alpha"])
        v = np.array(list(per.values()))
        t |= {"runs_positive": int((v > 0).sum()), "runs": len(v), "sign_test_p": float(sps.binomtest(int((v > 0).sum()), len(v), alternative="greater").pvalue),
              "per_run": per}
        out[name] = t
    return out


def transmon(c):
    """P1 and P2 with longer blocks (10 sequences were used), plus a sign-flip test over blocks."""
    z = np.load(R / "environmental/main/per_sequence_losses.npz")
    rng, out = np.random.default_rng(c["seed"]), {}
    B = ("history:hgb", "combined:hgb", "constant")
    for name, tasks, arms in (("P1", ("A1_q0", "A1_q1"), B), ("P2", ("A2_joint",), ("qubit_only_tracker", "combined:logistic", "constant")),
                              ("P2_equal_learners", ("A2_joint",), B)):
        h, b, k = (sum(z[f"{t}|{m}"].astype(float) for t in tasks) for m in arms)
        out[name] = {}
        for size in (10, 31, 62):
            g = np.arange(len(h)) // size
            t = S.cluster_ratio(h - b, k, g, c["seed"], c["n_boot"], c["alpha"])
            d = np.bincount(g, h - b)
            flips = (rng.choice([-1, 1], (4000, len(d))) * d).sum(1)
            t["sign_flip_p"] = float((1 + (flips >= d.sum()).sum()) / 4001)
            out[name][f"block_{size}"] = t
    return out


def _mi(n):
    p = n / n.sum((-1, -2), keepdims=True).clip(1)
    e = p.sum(-1, keepdims=True) * p.sum(-2, keepdims=True)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(p > 0, p * np.log2(p / e), 0).sum((-1, -2))


def information(c):
    """Mutual information of the two transmons in run 751 and its remainder after vibration phase.

    The earlier null shuffled single shots, which assumes that shots are independent. Here the other qubit is taken from a
    different sequence at the same phase, so that each qubit keeps its own bursts."""
    from ..datasets import epfl
    d = pd.read_parquet(data_dir() / "processed/epfl751_shots.parquet")
    n_seq = d.seq.nunique()
    q0, q1 = (d[k].to_numpy().reshape(n_seq, -1).astype(np.int64) > 0 for k in ("q0", "q1"))
    N = q0.size
    t = lambda a, b: np.array([[(~a & ~b).sum(), (~a & b).sum()], [(a & ~b).sum(), (a & b).sum()]], float)
    mi = float(_mi(t(q0, q1)))
    rng = np.random.default_rng(c["seed"])
    per = np.array([t(a, b) for a, b in zip(q0, q1)])
    bs = [float(_mi(per[rng.integers(0, n_seq, n_seq)].sum(0))) for _ in range(500)]
    out = {"mi_bits": mi, "miller_madow_bias_bits": 1 / (2 * N * np.log(2)), "ci99_sequence_bootstrap": list(np.quantile(bs, [.005, .995]))}
    phase = _phase(epfl, d, n_seq)
    nb = 238                                                              # 3 ms bins of the 714.5 ms period
    z = (phase * nb).astype(np.int64) % nb
    w = np.bincount(z.ravel(), minlength=nb) / N

    def cmi(a, b, zz):
        k = zz * 4 + 2 * a + b
        return float(w @ _mi(np.bincount(k.ravel(), minlength=4 * nb).reshape(nb, 2, 2).astype(float)))
    obs = cmi(q0, q1, z)
    shot, seq = [], []
    order = np.argsort(phase[:, 0])                                        # neighbours in starting phase
    x0, x1, zz = q0[order], q1[order], z[order]
    for s in range(1, 41):
        seq.append(cmi(x0[s:], x1[:-s], zz[s:]))
    flat, idx = z.ravel(), np.argsort(z.ravel(), kind="stable")
    bounds = np.searchsorted(flat[idx], np.arange(nb + 1))
    a, b = q0.ravel(), q1.ravel()
    for _ in range(20):
        p = np.empty_like(a)
        for i in range(nb):
            u = idx[bounds[i]:bounds[i + 1]]
            p[u] = a[rng.permutation(u)]
        shot.append(cmi(p, b, flat))
    out["after_phase"] = {"cmi_bits": obs, "shot_null_mean": float(np.mean(shot)), "shot_null_sd": float(np.std(shot)),
                          "sequence_null_mean": float(np.mean(seq)), "sequence_null_sd": float(np.std(seq)), "sequence_null_max": float(np.max(seq)),
                          "excess_bits": obs - float(np.mean(seq)), "z_shot_null": (obs - np.mean(shot)) / np.std(shot),
                          "z_sequence_null": (obs - np.mean(seq)) / np.std(seq), "share_of_mi_explained": 1 - (obs - float(np.mean(seq))) / mi}
    return out


def _phase(epfl, d, n_seq):
    """Vibration phase of each shot, estimated from the released shift of each sequence."""
    per = 714.4833333333334       # period used by the original authors
    tel = pd.read_parquet(data_dir() / "processed/epfl751_telemetry.parquet")
    off = tel.groupby("seq").offset_ms.first().to_numpy()[:n_seq]
    n = len(d) // n_seq
    return ((off[:, None] + np.arange(n)[None]) / per) % 1


def drift(c):
    """H5 without its heavy tail: each recording counts once."""
    g = np.array([x["gain"] for x in _j("phase2/drift_followup")["captures"]])
    h = _j("phase2/drift_main")["primary"]["H5_calibration_drift"]
    return {"published": {k: h[k] for k in ("gain", "ci_low", "ci_high", "p_one_sided")}, "recordings": len(g), "positive": int((g > 0).sum()),
            "median_gain": float(np.median(g)), "sign_test_p": float(sps.binomtest(int((g > 0).sum()), len(g), alternative="greater").pvalue),
            "wilcoxon_p": float(sps.wilcoxon(g, alternative="greater").pvalue),
            "note": "published p disagrees with its own interval: one recording holds 99.96 % of the loss, so the shifted-bootstrap p is not valid"}


def pairs(c):
    """H6: exact power of the replication, and false positives of the published interval when events are Poisson."""
    h = _j("phase2/pairs_main")["primary"]["H6_same_shot_excess"]
    lam = h["joint_events_same_shot"] / h["raw_ratio"]
    crit = int(sps.poisson.isf(c["alpha"], lam)) + 1
    return {"expected_joint_events": lam, "critical_count_at_1_percent": crit, "exact_size": float(sps.poisson.sf(crit - 1, lam)),
            "power_if_8_percent_excess": float(sps.poisson.sf(crit - 1, 1.084 * lam)), "power_if_21_percent_excess": float(sps.poisson.sf(crit - 1, 1.21 * lam)),
            "events_needed_for_80_percent_power_at_8_percent": _need(.084, c["alpha"]), "published_simulated_false_positive_rate":
            _j("phase2/pairs_main")["synthetic_null_calibration"]["false_positive_rate_at_1_percent"]}


def _need(eps, alpha):
    z = sps.norm.isf(alpha) + sps.norm.isf(.2)
    return float((z / eps) ** 2)


def atom_entropy(c):
    """'0.95 of a bit remains' used h2 of the measured fraction. h2 is concave, so measurement noise lowers its mean: the
    published value is a conservative floor. Size of the effect for the observed scatter:"""
    z = np.load(R / "phase2/atoms_main/forecasts.npz")
    h = lambda p: -(p * np.log2(p) + (1 - p) * np.log2(1 - p))
    out = {}
    for g in ("rigid|test", "pointing|test", "pointing|new"):
        y, b = (z[f"nowcast|{g}|{k}"].astype(float).clip(.02, .98) for k in ("y", "both"))
        e = float(np.mean((y - b) ** 2))
        out[g] = {"h2_of_measured": float(h(y).mean()), "h2_of_forecast": float(h(b).mean()),
                  "jensen_bound_bits": float(np.mean(e / (2 * np.log(2) * b * (1 - b))))}
    return out


def multiplicity(c):
    """Every test called primary or decisive in Phases 1 and 2, corrected as one family."""
    v = _j("environmental/main")["primary"]
    p = {"P1": v["P1_outcome"]["p_one_sided"], "P2": v["P2_error_events"]["p_one_sided"]}
    a, r = atoms(c), transmon(c)
    p |= {"H1": a["H1"]["p_one_sided"], "H2": a["H2"]["p_one_sided"], "H3": 1., "H5": drift(c)["sign_test_p"],
          "H4": _j("phase2/shock_main")["primary"]["H4_sudden_shock"]["p_one_sided"], "H6": _j("phase2/pairs_main")["primary"]["H6_same_shot_excess"]["p_one_sided"]}
    p["P1"], p["P2"] = r["P1"]["block_31"]["p_one_sided"], r["P2"]["block_31"]["p_one_sided"]
    return dict(zip(p, S.holm(list(p.values()))))
