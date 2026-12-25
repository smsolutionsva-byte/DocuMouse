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


def main(parts):
    for p in parts:
        with run(f"phase6/{p}", {}, [], LABEL.get(p, "confirmatory, batches 1-3; rules in PREREGISTRATION_PHASE6.md")) as r:
            r.metrics.update(PARTS[p]())
        print(p, "done", flush=True)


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
