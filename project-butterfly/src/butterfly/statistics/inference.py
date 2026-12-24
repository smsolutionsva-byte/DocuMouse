"""Resampling inference for dependent data, and multiplicity correction."""
from __future__ import annotations

import numpy as np


def block_bootstrap_mean(x, n=None, block: int = 10, n_boot: int = 4000, seed: int = 0, alpha: float = 0.01):
    """Bootstrap the ratio sum(x)/sum(n) by resampling non-overlapping blocks of consecutive units.

    x: per-unit totals (unit = acquisition sequence); n: per-unit sample counts.
    Returns estimate, two-sided (1-alpha) percentile CI, bootstrap SE and one-sided p for mean <= 0.
    """
    x = np.asarray(x, float)
    n = np.ones_like(x) if n is None else np.asarray(n, float)
    starts = np.arange(0, len(x), block)
    bx, bn = np.add.reduceat(x, starts), np.add.reduceat(n, starts)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(bx), (n_boot, len(bx)))
    boot = bx[idx].sum(1) / bn[idx].sum(1)
    est = x.sum() / n.sum()
    lo, hi = np.quantile(boot, [alpha / 2, 1 - alpha / 2])
    # shift-null p value: how often a centred bootstrap mean reaches the estimate
    p = (1 + np.sum(boot - est >= est)) / (n_boot + 1)
    return {"estimate": est, "ci_low": lo, "ci_high": hi, "se": boot.std(ddof=1), "p_one_sided": float(p),
            "alpha": alpha, "n_blocks": len(bx), "n_samples": float(n.sum())}


def benjamini_hochberg(p, q: float = 0.05):
    """Returns (rejected mask, adjusted p-values)."""
    p = np.asarray(p, float)
    m, order = len(p), np.argsort(p)
    adj = np.minimum.accumulate((p[order] * m / np.arange(1, m + 1))[::-1])[::-1].clip(max=1)
    out = np.empty(m)
    out[order] = adj
    return out <= q, out


def holm(p, alpha: float = 0.01):
    p = np.asarray(p, float)
    m, order = len(p), np.argsort(p)
    adj = np.maximum.accumulate(p[order] * (m - np.arange(m))).clip(max=1)
    out = np.empty(m)
    out[order] = adj
    return out <= alpha, out


def wilson(k: float, n: float, z: float = 2.5758293035489):
    """Wilson score interval (default 99%)."""
    if n == 0:
        return 0.0, 1.0
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    w = z / d * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return float(max(0, c - w)), float(min(1, c + w))
