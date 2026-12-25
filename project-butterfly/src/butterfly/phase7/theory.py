"""How many shots does it take to notice a hidden qubit? Limits and optimal settings.

A shot: with probability p the hidden qubit H is excited. Reader j answers 1 with probability a_j if it is not and b_j if it is; given H the
readers are independent. The a_j are NOT known in advance (nobody can promise a reference run with H in its ground state), so only what the
readers have in common counts as evidence.

Reader strength: x = (b - a)^2 / (a (1 - a)), the chi-square distance of one reader."""
from __future__ import annotations

from itertools import product

import numpy as np
from scipy.stats import norm


def strength(a, b):
    return (b - a) ** 2 / (a * (1 - a))


def information(x):
    """Fisher information about p at p = 0, per shot, after the unknown a_j are projected out: prod(1 + x) - 1 - sum(x). x: (..., readers)."""
    x = np.asarray(x, float)
    return np.prod(1 + x, -1) - 1 - x.sum(-1)


def shots_gauss(p, I, alpha=.00135, power=.9):
    """Fixed number of shots of a one-sided test at 3 sigma, normal approximation (small p, many events)."""
    return (norm.isf(alpha) + norm.ppf(power)) ** 2 / (p * p * I)


def joint(a, b, p):
    """Probabilities of all outcome patterns of the readers."""
    a, b = np.asarray(a), np.asarray(b)
    Y = np.array(list(product((0, 1), repeat=len(a))))
    P0, P1 = (np.prod(np.where(Y, q, 1 - q), 1) for q in (a, b))
    return Y, (1 - p) * P0 + p * P1


def total_correlation(a, b, p):
    """Nats per shot. The closest 'no hidden qubit' world is the product of the marginals, so this is the smallest relative entropy to the null."""
    Y, P = joint(a, b, p)
    m = P @ Y
    Q = np.prod(np.where(Y, m, 1 - m), 1)
    return float((P * np.log(P / Q)).sum())


def kl_bin(u, v):
    return u * np.log(u / v) + (1 - u) * np.log((1 - u) / (1 - v))


def shots_bound(a, b, p, alpha=.00135, power=.9):
    """No test, fixed or sequential, needs fewer shots on average under the alternative (data processing; Wald)."""
    return kl_bin(power, alpha) / total_correlation(a, b, p)


def entropy_bound(d, p, alpha=.00135, power=.9):
    """The same for ANY readers, however good: total correlation <= (d - 1) h(p)."""
    return kl_bin(power, alpha) / ((d - 1) * -(p * np.log(p) + (1 - p) * np.log(1 - p)))


def quantum_strength(C, theta):
    """Best strength over all measurements of one reader: Bloch vector of length C, turned by theta. C^2 [(1 - cos)^2 / (1 - C^2) + sin^2]."""
    return C ** 2 * ((1 - np.cos(theta)) ** 2 / (1 - C ** 2) + np.sin(theta) ** 2)


def axis_strength(C, theta, phi):
    """Strength when the ground-state fringe sits at phase phi: a = (1 - C cos phi) / 2, b = (1 - C cos(phi + theta)) / 2."""
    return C ** 2 * (np.cos(phi) - np.cos(phi + theta)) ** 2 / (1 - (C * np.cos(phi)) ** 2)


def best_reader(f, T2, C0=.95, T1=np.inf, t=None):
    """Best wait (ms), its strength and probabilities for shift f (kHz) and coherence time T2 (ms). H may decay during the wait (lifetime T1)."""
    t = np.linspace(.002, max(3 * T2, 1 / f if np.isfinite(1 / f) else 1), 1500) if t is None else np.atleast_1d(t)
    C, th = C0 * np.exp(-t / T2), 2 * np.pi * f * t
    s = 1 / T1 + 1j * 2 * np.pi * f
    g = np.exp(-s * t) + (1 - np.exp(-s * t)) / (T1 * s) if np.isfinite(T1) else np.exp(-1j * th)
    r = C * np.conj(g)
    dpar, dper = C - r.real, r.imag
    x = dpar ** 2 / (1 - C ** 2) + dper ** 2
    k = int(x.argmax())
    n = np.array([dpar[k] / (1 - C[k] ** 2), -dper[k]])
    n = n / np.hypot(*n)
    a = .5 * (1 - C[k] * n[0])
    b = .5 * (1 - (r.real[k] * n[0] + r.imag[k] * n[1]))
    return {"t": float(t[k]), "x": float(x[k]), "a": float(a), "b": float(b), "C": float(C[k]), "phi": float(np.arctan2(n[1], n[0]))}


def exact_shots(a, b, p, alpha=.00135, power=.9, runs=4000, seed=0, cap=10 ** 8):
    """Shots at which the efficient-score test reaches the wanted power, by simulation from the exact pattern probabilities (SYNTHETIC).
    The marginals are estimated from the same shots; the threshold is calibrated on simulated null worlds with the same marginals."""
    rng = np.random.default_rng(seed)
    Y, P = joint(a, b, p)
    m = P @ Y
    Q = np.prod(np.where(Y, m, 1 - m), 1)

    def stat(N):
        n = N.sum(1, keepdims=True)
        h = np.clip(N @ Y / n, .5 / n, 1 - .5 / n)
        d = np.asarray(b) - np.asarray(a)
        u = d * (Y[None] - h[:, None]) / (h * (1 - h))[:, None]
        S = np.prod(1 + u, 2) - 1 - u.sum(2)
        return (N * S).sum(1)

    def ok(n):
        c = np.quantile(stat(rng.multinomial(int(n), Q, size=20 * runs)), 1 - alpha)
        return (stat(rng.multinomial(int(n), P, size=runs)) > c).mean() >= power
    lo = max(2., .3 * shots_bound(a, b, p, alpha, power))
    hi = lo
    while not ok(hi) and hi < cap:
        lo, hi = hi, hi * 1.6
    for _ in range(6):
        mid = (lo * hi) ** .5
        lo, hi = (lo, mid) if ok(mid) else (mid, hi)
    return float(hi)
