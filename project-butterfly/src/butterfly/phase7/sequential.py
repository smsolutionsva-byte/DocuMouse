"""Stop as soon as the evidence suffices. Evidence process: product of (1 + lambda_t S_t); under 'no hidden excitation' the score S_t has mean
zero, so by Ville's inequality the process passes 1 / alpha with probability at most alpha, whenever one looks (given correct reader calibration)."""
from __future__ import annotations

import numpy as np

from . import chip as K


def stream(S, R, circuits, scramble=None):
    """Chip-wide score per shot, circuits taken in turn (shot 1 of each, shot 2 of each, ...), with the information per shot of each circuit.
    scramble: every reader's shots are rotated by its own random offset, which removes any link."""
    V, I = [], []
    rng = np.random.default_rng(scramble)
    for (k, q, c), Y in sorted(R.items()):
        if (k, q) in circuits:
            if scramble is not None:
                Y = np.stack([np.roll(Y[:, j], rng.integers(1, len(Y))) for j in range(Y.shape[1])], 1)
            a = K.means(Y, S.a[q, :, k])
            V.append(sum(S.score(b, k, q, Y, a) for b in S.B if len(S.nb[b]) > 1))
            I.append(S.cross(k, q, a))
    return np.array(V).T.ravel(), np.tile(I, len(V[0]))


def floor(S, R, circuits):
    """The lowest score any shot of these circuits can have (worst answers of every group of readers added up)."""
    from itertools import product
    low = 0.
    for (k, q, c), Y in R.items():
        if (k, q) in circuits:
            a, tot = K.means(Y, S.a[q, :, k]), 0.
            for b in S.B:
                j = S.nb[b]
                if len(j) > 1:
                    y = np.zeros((2 ** len(j), len(a)))
                    y[:, j] = list(product((0, 1), repeat=len(j)))
                    tot += S.score(b, k, q, y, a).min()
            low = min(low, tot)
    return float(low)


def evidence(v, I, cap, prior=.01, weight=400.):
    """Log evidence after every shot; the bet is the running estimate of p from EARLIER shots only (shrunk to prior), between 0.001 and cap.
    cap < 1 / |lowest possible score| keeps every factor positive, so nothing has to be clipped."""
    n, d = np.cumsum(v, -1), np.cumsum(np.broadcast_to(I, v.shape), -1)
    w = weight * I.mean()
    est = np.clip((prior * w + n) / (w + d), min(.001, cap), cap)
    lam = np.concatenate([np.full(v.shape[:-1] + (1,), min(prior, cap)), est[..., :-1]], -1)
    return np.cumsum(np.log1p(lam * v), -1)


def resample(v, I, n, runs, block=40, seed=0):
    """Streams made of random blocks of consecutive shots; order inside a block is kept."""
    rng = np.random.default_rng(seed)
    m = len(v) // block
    X, J = v[:m * block].reshape(m, block), I[:m * block].reshape(m, block)
    i = rng.integers(m, size=(runs, -(-n // block)))
    return X[i].reshape(runs, -1)[:, :n], J[i].reshape(runs, -1)[:, :n]


def compare(v, I, v0, I0, low, alpha=.00135, power=.9, runs=2000, limit=20000):
    """Average number of shots of the sequential test against the smallest fixed number with the same power; v0 are scrambled streams (no link)."""
    A, J = resample(v, I, limit, runs)
    N, J0 = resample(v0, I0, limit, runs, seed=1)
    z = lambda X, Q: np.cumsum(X, 1) / np.sqrt(np.cumsum(Q, 1))
    pw = (z(A, J) > 3).mean(0)
    ok = np.flatnonzero(pw >= power)
    fixed = int(ok[0]) + 1 if len(ok) else None
    cap = .95 / abs(low)
    e, e0 = evidence(A, J, cap), evidence(N, J0, cap)
    hit = e > np.log(1 / alpha)
    stop = np.where(hit.any(1), hit.argmax(1) + 1, limit)
    out = {"largest_bet": cap, "fixed_shots": fixed, "sequential_mean": float(stop.mean()), "sequential_median": float(np.median(stop)), "sequential_90_percent": float(np.quantile(stop, .9)),
           "false_alarms_sequential": float((e0 > np.log(1 / alpha)).any(1).mean())}
    if fixed:
        out |= {"false_alarms_fixed": float((z(N, J0)[:, fixed - 1] > 3).mean()), "saving": fixed / float(stop.mean()), "peeking_false_alarms_without_correction": float((z(N, J0)[:, 100:] > 3).any(1).mean())}
    return out
