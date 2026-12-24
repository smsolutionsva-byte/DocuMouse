"""Binary error processes with *exactly matched marginal* error probability p. All are synthetic.

Each generator returns (errors, truth). `truth` (rates, hidden states) is ground truth for scoring and for
oracle bounds and must never be passed to a learned predictor.
"""
from __future__ import annotations

import numpy as np

from ..statistics.information import h2

CONTRAST = 0.8      # modulation depth relative to min(p, 1-p)
DWELL = 50          # mean dwell of the two-state (Gilbert-Elliott) process, in shots
STREAK_RHO = 0.8    # lag-1 autocorrelation of the streaky Markov process
PERIOD = 200


def _delta(p):
    return CONTRAST * min(p, 1 - p)


def iid(p, n, rng):
    return (rng.random(n) < p).astype(np.uint8), {"rate": np.full(n, p)}


def gilbert_elliott(p, n, rng):
    """Symmetric two-state Markov-modulated Bernoulli process: rates p -/+ delta, stationary weight 1/2."""
    sw = rng.random(n) < 1 / DWELL
    s = (np.cumsum(sw) + rng.integers(2)) % 2
    rate = np.where(s, p + _delta(p), p - _delta(p))
    return (rng.random(n) < rate).astype(np.uint8), {"rate": rate, "state": s}


def streaky(p, n, rng):
    """First-order Markov errors: P(e'|e) = p + rho (e - p). Long runs of identical errors."""
    u = rng.random(n)
    keep = rng.random(n) < STREAK_RHO
    keep[0] = False
    last = np.maximum.accumulate(np.where(keep, 0, np.arange(n)))
    return (u < p).astype(np.uint8)[last], {"rate": np.full(n, p)}


def periodic(p, n, rng):
    t = np.arange(n) + rng.integers(PERIOD)
    rate = p + _delta(p) * np.sin(2 * np.pi * t / PERIOD)
    return (rng.random(n) < rate).astype(np.uint8), {"rate": rate}


def drifting(p, n, rng):
    """Nonstationary linear drift, mean exactly p over the record."""
    rate = p + _delta(p) * np.linspace(-1, 1, n) * rng.choice([-1, 1])
    return (rng.random(n) < rate).astype(np.uint8), {"rate": rate}


PROCESSES = {"iid": iid, "gilbert_elliott": gilbert_elliott, "streaky": streaky, "periodic": periodic,
             "drifting": drifting}


def spatial(p, n, k, rho, rng):
    """k qubits: with probability rho all share one Bernoulli(p) draw, otherwise independent draws."""
    common = rng.random(n) < rho
    e = (rng.random((n, k)) < p)
    return np.where(common[:, None], e[:, :1], e).astype(np.uint8)


def ge_filter(e, p):
    """Exact Bayes-optimal one-step prediction for the Gilbert-Elliott process with known parameters."""
    r = np.array([p - _delta(p), p + _delta(p)])
    a = 1 / DWELL
    out = np.empty(len(e))
    w = 0.5  # P(state = high)
    lik1, lik0 = r, 1 - r
    for t, x in enumerate(e):
        out[t] = (1 - w) * r[0] + w * r[1]
        l = lik1 if x else lik0
        num = w * l[1]
        den = num + (1 - w) * l[0]
        w = num / den if den > 0 else w
        w = w * (1 - a) + (1 - w) * a
    return out


def optimal_prediction(kind, e, truth, p):
    """Best possible P(error at t | past) under the generating model (periodic/drifting: rate known)."""
    if kind == "iid":
        return np.full(len(e), p)
    if kind == "streaky":
        prev = np.r_[p, e[:-1]].astype(float)
        out = p + STREAK_RHO * (prev - p)
        out[0] = p
        return out
    if kind == "gilbert_elliott":
        return ge_filter(e, p)
    return truth["rate"]


def entropy_rate(kind, p, n_mc: int = 200_000, seed: int = 12345):
    """Entropy rate (bits/shot): closed form where it exists, else Monte Carlo on the exact filter."""
    if kind == "iid":
        return h2(p)
    if kind == "streaky":
        s = STREAK_RHO
        return p * h2(p + s * (1 - p)) + (1 - p) * h2(p - s * p)
    d = _delta(p)
    if kind == "periodic":
        return float(np.mean(h2(p + d * np.sin(2 * np.pi * np.arange(PERIOD) / PERIOD))))
    if kind == "drifting":
        return float(np.mean(h2(p + d * np.linspace(-1, 1, 20001))))
    e, _ = gilbert_elliott(p, n_mc, np.random.default_rng(seed))
    f = np.clip(ge_filter(e, p), 1e-12, 1 - 1e-12)
    return float(np.mean(h2(f)))
