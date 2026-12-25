"""Phase 6 runner: results/phase6/<part>/{run,metrics}.json."""
from __future__ import annotations

import json
import os
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from ..runinfo import ROOT, run
from . import phoenix as X

OUT = ROOT / "results/phase6"
WORKERS = int(os.environ.get("BUTTERFLY_WORKERS", 4))


def pool(f, jobs):
    with ProcessPoolExecutor(WORKERS) as p:
        return list(p.map(f, jobs))


def held(batches=(1, 2, 3)):
    return [x for b in batches for x in X.load(b)]


def hidden_bit():
    """P1: the frozen blind model of batch 0 forecasts a bit it never saw."""
    M = X.joint(json.loads((ROOT / "configs/phase6_blind_model.json").read_text()))
    q, s, z, k = X.last_bits(X.group(held()), M)
    f = lambda i: (X.auc(q[i], z[i]), X.logloss(q[i], z[i]), X.logloss(s[i], z[i]), X.logloss(np.full(len(i), z[i].mean()), z[i]))
    c, rng = np.unique(k), np.random.default_rng(6)
    where = {u: np.flatnonzero(k == u) for u in c}
    B = np.array([f(np.concatenate([where[u] for u in rng.choice(c, len(c))])) for _ in range(300)])
    a = f(np.arange(len(z)))
    bins = [(float(q[i].mean()), float(z[i].mean()), int(i.sum())) for lo in np.arange(0, 1, .1) for i in [(q >= lo) & (q < lo + .1 + 1e-9 * (lo > .85))]]
    return {"shots": len(z), "excited_share": float(z.mean()), **{n: {"estimate": a[i], "low95": float(np.quantile(B[:, i], .025)), "high95": float(np.quantile(B[:, i], .975))}
            for i, n in enumerate(("auc_blind", "logloss_blind", "logloss_supervised", "logloss_base"))},
            "blind_minus_supervised": {"estimate": a[1] - a[2], "low95": float(np.quantile(B[:, 1] - B[:, 2], .025)), "high95": float(np.quantile(B[:, 1] - B[:, 2], .975))},
            "auc_supervised": X.auc(s, z), "calibration": X.slope(q, z), "bins_forecast_truth_n": bins}


def blind_learning():
    """P2-P4: everything learned again from batches 1-3, without any label. Bootstrap over circuits."""
    data = [(y, np.zeros(1, np.int8), {"arm": "hidden"}) for y, _, _ in held()]
    r = pool(X._boot_learn, [(s, data, 60 if s == 0 else 35) for s in range(9)])
    M, z = r[0]
    B = np.array([x[1] for x in r[1:]])
    A = np.array([[x[0]["A"][0, 1], x[0]["pi"][1]] for x in r[1:]])
    return {"shifts_kHz": z, "se_kHz": B.std(0, ddof=1).tolist(), "known": X.KNOWN, "flip_probability": float(M["A"][0, 1]), "flip_se": float(A[:, 0].std(ddof=1)), "decay_probability": float(M["A"][1, 0]),
            "excited_at_start": float(M["pi"][1]), "excited_at_start_se": float(A[:, 1].std(ddof=1)), "P1_ground": M["p_mean"][0].tolist(), "P1_excited": M["p_mean"][1].tolist(),
            "private_keep": M["keep"].tolist(), "model": {k: np.asarray(M[k]).tolist() for k in ("p", "A", "pi", "keep", "start")}}


def _part(job):
    b, M = job
    return X.excess(X.group(X.load(b)), X.joint(M))


def negative_control():
    """P5."""
    G = X.group(held())
    out = {}
    for n, g in (("real", G), ("permuted", X.shuffle(G))):
        C = X.cross_moments(g)
        out[n] = {"same_cycle": {f"{X.Q[i]}-{X.Q[j]}": float(C[0][i, j]) for i, j in X.PAIRS}, "next_cycle": {f"{X.Q[i]}-{X.Q[j]}": float(C[1][i, j]) for i, j in X.PAIRS}}
    out["largest_ratio"] = max(abs(out["permuted"]["same_cycle"][k] / v) for k, v in out["real"]["same_cycle"].items())
    return out


def second_hidden():
    """P6: excess covariance per pair, model learned blind on batches 1-3."""
    M = json.loads((OUT / "blind_learning/metrics.json").read_text())["model"]
    R = np.vstack(pool(_part, [(b, M) for b in (1, 2, 3)]))
    share = np.array([p in X.OTHER for p in X.PAIRS])
    f = lambda r: (lambda e: np.r_[e, e[share].mean() - e[~share].mean()])(r[:, :6].sum(0) / r[:, 6].sum())
    rng = np.random.default_rng(7)
    B = np.array([f(R[rng.integers(len(R), size=len(R))]) for _ in range(2000)])
    e = f(R)
    return {"pairs": {f"{X.Q[i]}-{X.Q[j]}": {"other_common_neighbour": X.OTHER.get((i, j)), "excess": float(e[k]), "se": float(B[:, k].std())} for k, (i, j) in enumerate(X.PAIRS)},
            "sharing_minus_not": {"estimate": float(e[6]), "low95": float(np.quantile(B[:, 6], .025)), "high95": float(np.quantile(B[:, 6], .975))}, "cycles": float(R[:, 6].sum())}


PARTS = {"hidden_bit": hidden_bit, "blind_learning": blind_learning, "negative_control": negative_control, "second_hidden": second_hidden}
LABEL = {}


def signs():
    from . import signs as S
    return {"hamiltonian": S.hamiltonian(), "pulses_10kHz_5us": S.pulses()}


def _chip_fit(a):
    from . import chip as C
    return (a[1], *C.Map(C.load(a[0])).fit(0, start=a[1]))


def whole_chip(chip):
    from . import chip as C
    D = C.load(chip)
    r = pool(_chip_fit, [(chip, s) for s in (-18, -12, -6, -3, 3, 6, 12, 18)])
    T = [C.measured_total(D, i) for i in range(len(D["A"]))]
    tr = np.array([x[0] for x in T])
    ok = (np.abs(tr) > 2) & np.array([any(i in q[:2] for q in C.deviations(D)) for i in range(len(tr))])

    def score(f):
        s = np.array([sum(f[i, b] for b in D["nb"][a]) for i, a in enumerate(D["A"])])
        return {"sign_right": float((np.sign(s) == np.sign(tr))[ok].mean()), "median_abs_error_kHz": float(np.median(abs(s - tr)[ok])), "correlation": float(np.corrcoef(s[ok], tr[ok])[0, 1]),
                "median_edge_kHz": float(np.median(np.abs(list(f.values()))))}, s
    best = min(r, key=lambda x: x[1])
    f = best[2]
    sc, s = score(f)
    rng = np.random.default_rng(1)

    def ratio(x):
        a, b = x
        B = [a[i].sum() / b[i].sum() for i in rng.integers(len(a), size=(1000, len(a)))]
        return {"excited": float(a.sum() / b.sum()), "se": float(np.std(B)), "chi2_gain": float(a.sum() ** 2 / b.sum() * D["shots"] / 2)}
    return {"chip": chip, "read": len(tr), "never_read": len(D["B"]), "scored": int(ok.sum()), "edges": len(f), "pairs_sharing": len(C.deviations(D)), "values": int(C.Map(D).S.size),
            "starts": [{"start_kHz": a, "chi2": c, **score(g)[0]} for a, c, g in r], "best_start_kHz": best[0], "margin_over_opposite_sign": min(c for a, c, _ in r if a * best[0] < 0) - best[1],
            "chi2_without_unread_qubits": C.Map(D).total({e: 0. for e in f}), "best": sc, "median_measured_total_kHz": float(np.median(abs(tr[ok]))),
            "excitation_arm0": {"unread": ratio(C.rare(D, f)), "directions_reversed": ratio(C.rare(D, f, flip=-1)), "scrambled": [ratio(C.rare(D, f, seed=k)) for k in range(5)]},
            "totals": {"measured": np.round(tr, 2).tolist(), "inferred": np.round(s, 2).tolist(), "scored": ok.tolist()},
            "edges_kHz": {f"{D['A'][i]}-{b}": round(v, 2) for (i, b), v in f.items()}}


PARTS |= {"chip_phoenix": lambda: whole_chip("phoenix"), "chip_fez": lambda: whole_chip("fez")}
LABEL |= {"chip_phoenix": "development chip; the method was chosen here", "chip_fez": "confirmatory; rules C1-C3 committed before the file was opened"}


def _lima(win):
    from . import lima as L
    return L.attack(win, pool)


PARTS |= {"lima_seen": lambda: _lima("123"), "lima_window4": lambda: _lima("4")}
LABEL |= {"lima_seen": "windows 1-3, already analysed in Phase 5; rule L3 worked out here", "lima_window4": "confirmatory, window 4; rules L1-L3"}


def edges(chip):
    from . import chip as C
    D = C.load(chip)
    m = json.loads((OUT / f"chip_{chip}/metrics.json").read_text())["edges_kHz"]
    return D, {(D["A"].index(int(k.split("-")[0])), int(k.split("-")[1])): v for k, v in m.items()}


def lima_forecast():
    """Phase 5 shot-by-shot forecasts for window 4 (sweeps 5,000-10,000)."""
    from . import lima as L
    c, cal = L.R5.config(), L.R5._cal()
    jobs = [(q, s, c, cal["theta"][str(q)], "4") for q in (0, 2, 4) for s in L.R5.sessions(c)]
    pool(L.forecast, jobs)
    return {"files": len(jobs)}


def lima_duel():
    from . import lima as L
    return L.duel(pool)


def chip_rivals():
    from . import chip as C
    out = {}
    for c in ("phoenix", "fez"):
        D, f = edges(c)
        out[c] = {"arm_0": C.rivals(D, f), "arm_plus": C.pairwise_rivals(D, f)}
    return out


def direct_check():
    """Against measurements that the method never saw: edges with a prepared neighbour, and direct readout of qubits prepared in 0 (another job, hours later)."""
    from scipy.stats import spearmanr

    from . import chip as C
    out = {}
    for c in ("phoenix", "fez"):
        D, f = edges(c)
        kn, e, d = C.known_neighbour(c), C.per_unread(D, f), C.direct(c)
        s = np.array([x[2] for x in kn])
        z = np.array([(v, f[D["A"].index(a), b]) for a, b, v in kn if a in D["A"] and (D["A"].index(a), b) in f])
        q = [k for k in e if k in d]
        x, se, y = np.array([e[k][0] for k in q]), np.array([e[k][1] for k in q]), np.array([d[k][1] for k in q])
        r = spearmanr(x, y)
        out[c] = {"prepared_neighbour": {"edges": len(s), "raises": int((s > 1).sum()), "lowers": int((s < -1).sum()), "median_kHz": float(np.median(s))},
                  "same_edges": {"n": len(z), "same_sign": int((np.sign(z[:, 0]) == np.sign(z[:, 1])).sum()), "correlation": float(np.corrcoef(z.T)[0, 1]), "median_abs_difference_kHz": float(np.median(abs(z[:, 0] - z[:, 1]))), "values": z.round(2).tolist()},
                  "excitation": {"n": len(q), "inferred_mean": float((x / se ** 2).sum() / (1 / se ** 2).sum()), "inferred_se": float((1 / se ** 2).sum() ** -.5), "direct_mean_incl_readout_error": float(y.mean()),
                                 "rank_correlation": float(r.statistic), "p": float(r.pvalue), "values": {str(k): [round(e[k][0], 4), round(e[k][1], 4), round(d[k][1], 4)] for k in q}},
                  "cost": {"shots": 2 * len(D["t"]) * D["shots"], "median_se_inferred_per_qubit": float(np.median([v[1] for v in e.values()])),
                           "se_direct_same_shots": float(np.sqrt(np.median(y) * (1 - np.median(y)) / (2 * len(D["t"]) * D["shots"])))}}
        out[c]["cost"]["shots_ratio"] = (out[c]["cost"]["median_se_inferred_per_qubit"] / out[c]["cost"]["se_direct_same_shots"]) ** 2
    return out


def threshold():
    """SEMI-SYNTHETIC: real Phoenix shots with qubit 86 prepared in 0, a known share replaced by real shots with it prepared in 1. When do the four neighbours notice?"""
    Z = X.load("calibration")
    P = [np.vstack([y[:, 0] for y, _, m in Z if m.get("role") == "instrument" and m["prepared"] == s]) for s in (0, 1)]
    d = P[1].mean(0) - P[0].mean(0)
    w = np.array([d[i] * d[j] for i, j in X.PAIRS])
    rng, out = np.random.default_rng(3), {"shots_available": [len(p) for p in P], "contrast": d.tolist(), "rows": []}
    for n in (2000, 10000, 50000):
        for e in (0., .005, .01, .02, .05, .1):
            v = []
            for _ in range(200):
                k = rng.binomial(n, e)
                y = np.vstack([P[0][rng.integers(len(P[0]), size=n - k)], P[1][rng.integers(len(P[1]), size=k)]]).astype(float)
                C = np.cov(y.T)
                v.append(sum(w[q] * C[i, j] for q, (i, j) in enumerate(X.PAIRS)) / (w @ w))
            out["rows"].append({"shots": n, "excited": e, "estimate": float(np.mean(v)), "se": float(np.std(v))})
        s0 = next(r["se"] for r in out["rows"] if r["shots"] == n and r["excited"] == 0)
        for r in out["rows"]:
            if r["shots"] == n:
                r["sigma"] = r["estimate"] / s0
    return out


PARTS |= {"lima_forecast": lima_forecast, "lima_duel": lima_duel, "chip_rivals": chip_rivals, "direct_check": direct_check, "threshold": threshold}
LABEL |= {"lima_forecast": "preparation, no pair statistic", "lima_duel": "exploratory, after L3", "chip_rivals": "exploratory, after C1-C3", "direct_check": "exploratory, after C1-C3", "threshold": "SEMI-SYNTHETIC mixture of real shots"}

PARTS["signs"], LABEL["signs"] = signs, "theory only, no measured outcomes"


def main(parts):
    for p in parts:
        with run(f"phase6/{p}", {}, [], LABEL.get(p, "confirmatory, batches 1-3; rules in PREREGISTRATION_PHASE6.md")) as r:
            r.metrics.update(PARTS[p]())
        print(p, "done", flush=True)
