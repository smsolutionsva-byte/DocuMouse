"""Information measures in bits, with analytic references."""
from __future__ import annotations

import numpy as np


def h2(p):
    """Binary entropy (bits), safe at 0 and 1."""
    p = np.asarray(p, float)
    q = 1 - p
    with np.errstate(divide="ignore", invalid="ignore"):
        out = -(np.where(p > 0, p * np.log2(p), 0) + np.where(q > 0, q * np.log2(q), 0))
    return out if out.ndim else float(out)


def log_loss_bits(y, p, eps: float = 1e-9):
    """Per-sample log loss in bits (not averaged)."""
    p = np.clip(np.asarray(p, float), eps, 1 - eps)
    return -np.where(np.asarray(y) > 0, np.log2(p), np.log2(1 - p))


def mutual_information(counts, corrected: bool = True) -> float:
    """Plug-in MI of a contingency table in bits; Roulston (1999) bias correction if requested.

    `corrected` uses the first-order term (Bxy - Bx - By + 1) / 2N expressed in *nats*, exactly as in the
    Kono et al. analysis code when `corrected="kono"`; the default converts that term to bits.
    """
    c = np.asarray(counts, float)
    n = c.sum()
    p = c / n
    px, py = p.sum(1, keepdims=True), p.sum(0, keepdims=True)
    nz = p > 0
    mi = float((p[nz] * np.log2(p[nz] / (px @ py)[nz])).sum())
    if corrected:
        bias = ((c > 0).sum() - (px > 0).sum() - (py > 0).sum() + 1) / (2 * n)
        mi -= bias if corrected == "kono" else bias / np.log(2)
    return mi


def conditional_mi(x, y, z, nz: int, rng=None, n_perm: int = 0, blocks=None):
    """I(X;Y|Z) for binary x,y and integer z; optional permutation null that preserves z.

    With `blocks` (one id per sample) x is permuted only among samples of equal z, which destroys any
    within-block dependence between x and y while keeping P(x|z) and P(y|z).
    """
    def cmi(xv):
        k = (z * 4 + 2 * xv + y).astype(np.int64)
        c = np.bincount(k, minlength=4 * nz).reshape(nz, 2, 2)
        w = c.sum((1, 2)) / c.sum()
        return float(sum(wi * mutual_information(ci, corrected=False) for wi, ci in zip(w, c) if wi > 0))
    obs = cmi(x)
    if not n_perm:
        return obs, None
    order = np.argsort(z, kind="stable")
    bounds = np.searchsorted(z[order], np.arange(nz + 1))
    null = np.empty(n_perm)
    for b in range(n_perm):
        xp = np.empty_like(x)
        for a, e in zip(bounds[:-1], bounds[1:]):
            idx = order[a:e]
            xp[idx] = x[rng.permutation(idx)]
        null[b] = cmi(xp)
    return obs, null


def mcv_min_entropy(bits, alphabet: int = 2) -> float:
    """NIST SP 800-90B section 6.3.1 Most Common Value estimate (min-entropy per sample, bits).

    This is a *statistical estimate under the stated model*, not a certification of randomness.
    """
    c = np.bincount(np.asarray(bits, int), minlength=alphabet)
    n = c.sum()
    p = c.max() / n
    pu = min(1.0, p + 2.5758293035489 * np.sqrt(p * (1 - p) / (n - 1)))
    return float(-np.log2(pu))


def markov_min_entropy(bits, k: int = 128) -> float:
    """NIST SP 800-90B section 6.3.3 Markov estimate for binary data (min-entropy per bit)."""
    s = np.asarray(bits, int)
    p1 = s.mean()
    pi = np.array([1 - p1, p1])
    c = np.bincount(2 * s[:-1] + s[1:], minlength=4).reshape(2, 2).astype(float)
    t = c / np.maximum(c.sum(1, keepdims=True), 1)
    with np.errstate(divide="ignore"):
        lp, lt = np.log2(pi), np.log2(t)
    # the six candidate most-likely sequences listed in the standard
    cands = [lp[0] + (k - 1) * lt[0, 0], lp[0] + k / 2 * lt[0, 1] + (k / 2 - 1) * lt[1, 0],
             lp[0] + lt[0, 1] + (k - 2) * lt[1, 1], lp[1] + lt[1, 0] + (k - 2) * lt[0, 0],
             lp[1] + k / 2 * lt[1, 0] + (k / 2 - 1) * lt[0, 1], lp[1] + (k - 1) * lt[1, 1]]
    return float(min(-np.nanmax(cands) / k, 1.0))
