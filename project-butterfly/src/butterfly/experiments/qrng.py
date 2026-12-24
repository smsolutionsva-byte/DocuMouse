"""S7 / A1b: history-only predictability of real quantum bits. No telemetry, so no bearing on Hypothesis A."""
from __future__ import annotations

import numpy as np
from sklearn.linear_model import LogisticRegression

from ..datasets import qrng
from ..statistics.inference import benjamini_hochberg, block_bootstrap_mean
from ..statistics.information import log_loss_bits, markov_min_entropy, mcv_min_entropy

LAGS = 16


def _xy(files):
    X = np.concatenate([np.stack([f[LAGS - k: len(f) - k] for k in range(1, LAGS + 1)], 1) for f in files]).astype(np.float32)
    # adjacent products let a linear model see short parity patterns
    X = np.hstack([X, X[:, :3] * X[:, 1:4]])
    return X, np.concatenate([f[LAGS:] for f in files])


def stuck(f, tol=0.1):
    """Files whose bias differs from the group median by more than `tol` (iid sampling SD is 0.0055)."""
    m = f.mean(1)
    return np.abs(m - np.median(m)) > tol


def shot_structure(f, m=4):
    """Correlations inside consecutive m-bit groups versus between neighbouring groups (post hoc).

    Same-group correlation without next-group correlation means correlated errors between qubits read out
    together, not predictability of later measurements. That one group is one shot is inferred from the
    period-4 structure of the data, not documented by the dataset.
    """
    s = f[:, :f.shape[1] // m * m].reshape(len(f), -1, m).astype(float)
    x = s - s.mean((0, 1))
    sd = x.std((0, 1))
    within = np.einsum("fti,ftj->ij", x, x) / (x.shape[0] * x.shape[1]) / np.outer(sd, sd)
    nxt = np.einsum("fti,ftj->ij", x[:, :-1], x[:, 1:]) / (x.shape[0] * (x.shape[1] - 1)) / np.outer(sd, sd)
    return {"within_group": within.tolist(), "next_group": nxt.tolist(), "se": float((x.shape[0] * x.shape[1]) ** -.5),
            "max_abs_within": float(np.abs(within - np.eye(m)).max()), "max_abs_next": float(np.abs(nxt).max())}


def analyse(log=print):
    data = qrng.load()
    faults = {f"{d}/{a}": (np.flatnonzero(stuck(f)) + 1).tolist() for (d, a), f in data.items() if stuck(f).any()}
    # exploratory (post hoc): repeat affected groups without the faulty files
    cleaned = {(d, a + " [faulty files removed]"): f[~stuck(f)] for (d, a), f in data.items() if stuck(f).any()}
    rows = _rows(data, log)
    out = {"rows": rows, "n_quantum_groups": sum(r["authentic_quantum"] for r in rows),
           "n_quantum_significant": sum(r["fdr_significant"] for r in rows if r["authentic_quantum"]),
           "exploratory_shot_structure": {f"{d}/{a}": shot_structure(f) for (d, a), f in data.items() if "Type_3" in a},
           "faulty_files": faults, "exploratory_cleaned": _rows(cleaned, log) if cleaned else []}
    return out


def _rows(data, log):
    rows = []
    for (dev, alg), f in data.items():
        n = len(f)
        a, b = int(.6 * n), int(.62 * n)  # chronological by file index with a small gap
        Xa, ya = _xy(f[:a])
        Xt, yt = _xy(f[b:])
        base = float(ya.mean())
        m = LogisticRegression(max_iter=200).fit(Xa, ya)
        d = (log_loss_bits(yt, base) - log_loss_bits(yt, m.predict_proba(Xt)[:, 1])).reshape(n - b, -1)
        r = block_bootstrap_mean(d.sum(1), np.full(n - b, d.shape[1]), 1, 4000, 7, .01)
        rows.append({"source": dev, "algorithm": alg, "authentic_quantum": dev != "PRNGs", "files": n,
                     "bias_train": base, "bias_test": float(yt.mean()), "gain_vs_bias_bits": r["estimate"], "ci": [r["ci_low"], r["ci_high"]],
                     "p": r["p_one_sided"], "bias_gain_vs_fair_bits": float(1 - log_loss_bits(yt, base).mean()),
                     "lag1_coef": float(m.coef_[0, 0]), "mcv_min_entropy": mcv_min_entropy(f.ravel()),
                     "markov_min_entropy": markov_min_entropy(f.ravel()),
                     "file_bias_overdispersion": float(f.mean(1).var(ddof=1) / (f.mean() * (1 - f.mean()) / f.shape[1]))})
    log(f"{len(rows)} groups")
    q = [r for r in rows if r["authentic_quantum"]]
    for grp in (q, [r for r in rows if not r["authentic_quantum"]]):
        if not grp:
            continue
        rej, adj = benjamini_hochberg([r["p"] for r in grp])
        for r, k, v in zip(grp, rej, adj):
            r["fdr_significant"], r["p_bh"] = bool(k), float(v)
    return rows
