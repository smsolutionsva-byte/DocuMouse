"""Inference written independently of Phase 1/2 code: clusters are resampled whole; intervals are studentised."""
from __future__ import annotations

import numpy as np


def cluster_ratio(num, den, cluster, seed=0, n_boot=4000, alpha=.01):
    """Ratio sum(num)/sum(den) with clusters as the unit. Bootstrap-t interval, one-sided p for ratio <= 0, and the
    share of the total denominator held by the largest cluster (a warning sign for heavy tails)."""
    _, k = np.unique(np.asarray(cluster), return_inverse=True)
    a, b = np.bincount(k, num), np.bincount(k, den)
    n = len(a)
    est = a.sum() / b.sum()

    def se(x, y, r):
        e = x - r[..., None] * y
        return np.sqrt(n / (n - 1) * (e ** 2).sum(-1)) / y.sum(-1)
    s0 = float(se(a, b, np.asarray(est)))
    if n < 8:                                   # too few clusters to resample: Student t
        from scipy import stats
        q = stats.t(n - 1)
        return {"gain": float(est), "ci_low": float(est - q.isf(alpha / 2) * s0), "ci_high": float(est + q.isf(alpha / 2) * s0), "se": s0,
                "p_one_sided": float(q.sf(est / s0)), "clusters": int(n), "largest_cluster_share": float(b.max() / b.sum())}
    ix = np.random.default_rng(seed).integers(0, n, (n_boot, n))
    x, y = a[ix], b[ix]
    r = x.sum(1) / y.sum(1)
    t = (r - est) / np.maximum(se(x, y, r), 1e-15)
    lo, hi = est - s0 * np.quantile(t, [1 - alpha / 2, alpha / 2])
    return {"gain": float(est), "ci_low": float(lo), "ci_high": float(hi), "se": s0,
            "p_one_sided": float((1 + np.sum(t >= est / s0)) / (n_boot + 1)), "clusters": int(n), "largest_cluster_share": float(b.max() / b.sum())}


def widest(*r):
    """The most cautious of several analyses of the same contrast."""
    i = int(np.argmax([x["ci_high"] - x["ci_low"] for x in r]))
    return {**r[i], "p_one_sided": max(x["p_one_sided"] for x in r), "chosen": i}


def holm(p):
    p = np.asarray(p, float)
    o = np.argsort(p)
    q = np.empty(len(p))
    q[o] = np.minimum(1, np.maximum.accumulate(p[o] * np.arange(len(p), 0, -1)))
    return q


def verdict(t, alpha=.01):
    """MME in t['mme']; needs t['p_holm']."""
    if t["p_holm"] <= alpha and t["ci_low"] > 0:
        return ("supported" if t["ci_low"] >= t["mme"] else "detected, below the meaningful size" if t["ci_high"] < t["mme"]
                else "detected, size inconclusive")
    return "not supported; harmful" if t["ci_high"] < 0 else "not supported"
