"""Shot-by-shot tracking of a qubit whose frequency drifts and flips (NPL Ramsey record, Zenodo 24310750).

Phase 3 updated its belief once per 18.8 ms block. Here every outcome counts as soon as it is measured (95 us per circuit), in
the documented order: idle time 0..32, and X, Y (, Z) within each. Three uses of the same hidden-frequency model:
  causal()   forecast of each shot from earlier shots only;
  smooth()   forecast of held-out circuits from all *other* circuits, earlier and later. No predictor may do this in practice; it
             shows what a sensor that sees the hidden variable would be worth;
  fit()      calibration of the fringe by expectation maximisation at shot resolution.
"""
from __future__ import annotations

import h5py
import numpy as np
from scipy.optimize import minimize
from scipy.signal import lfilter

from ..phase3.ramsey import IDLE, QUBITS, RAW
from ..runinfo import data_dir

ORDER = np.array([c for i in range(33) for c in (i, 33 + i)])     # columns 0-32 X, 33-65 Y, in the order they were measured
GROUPS = 11                                                       # the hidden frequency may change every 3 idle times (0.85 ms)
PER = 66 // GROUPS
CLIP = .003


def load(qubit, session, n=None, basis=(0, 1)):
    with h5py.File(data_dir() / "raw" / RAW) as h:
        y = h["measurements/outcomes"][session, :, :, QUBITS[qubit], :n]
    return y[:, list(basis)].transpose(2, 1, 0).reshape(y.shape[-1], -1).astype(np.int8)


def grid(c):
    return np.arange(-c["fmax_khz"], c["fmax_khz"] + c["df_khz"] / 2, c["df_khz"]).astype(np.float32)


def table(th, f):
    """P(1) for (66 circuits, frequencies). th = log T2 (us), visibility, offset X, offset Y, phase, exponent of the decay."""
    e = .5 * th[1] * np.exp(-(IDLE / np.exp(th[0])) ** th[5])
    a = 2e-3 * np.pi * np.outer(IDLE, f) + th[4]
    return np.clip(np.vstack([th[2] + e[:, None] * np.sin(a), th[3] + e[:, None] * np.cos(a)]), CLIP, 1 - CLIP).astype(np.float32)


class Tracker:
    def __init__(self, th, c):
        self.f, self.c = grid(c), c
        self.P = table(th, self.f)
        self.L = np.log(np.stack([1 - self.P, self.P]))
        k = np.exp(-.5 * ((self.f[:, None] - self.f[None]) / c["drift"]) ** 2)
        self.K = (k / k.sum(1, keepdims=True)).astype(np.float32)
        self.j = 1 - (1 - c["jump"]) ** (1 / GROUPS)
        self.g = .5 ** (1 / c["half"])

    def causal(self, y, posterior=False):
        """Forecast of every shot from strictly earlier shots. A jump lands on a frequency visited before (weight `memory`)."""
        N, G, m, j = len(y), len(self.f), self.c["memory"], self.j
        L = np.exp(self.L)
        PT = [self.P[c] for c in ORDER]
        q = np.full(G, 1 / G, np.float32)
        T, occ, tot = q.copy(), np.zeros(G, np.float32), 0.
        out = np.empty((N, 66), np.float32)
        post = np.empty((N, G), np.float32) if posterior else None
        for t in range(N):
            row, yt = out[t], y[t]
            for a, c in enumerate(ORDER):
                p = q @ PT[a]
                row[c] = p
                q = q * L[yt[c], c]
                if a % PER == PER - 1:
                    q /= q.sum()
                    q = (1 - j) * q + j * T
                else:
                    q /= p if yt[c] else 1 - p
            if posterior:
                post[t] = q
            occ = self.g * occ + q
            tot = self.g * tot + 1
            T = (1 - m) / G + m * occ / tot
            q = q @ self.K
        return (out, post) if posterior else out

    def _evidence(self, y, use):
        e = np.zeros((len(y), GROUPS, len(self.f)), np.float32)
        for a, c in enumerate(ORDER):
            if use[c]:
                e[:, a // PER] += self.L[y[:, c], c]
        return np.exp(e - e.max(2, keepdims=True))

    def smooth(self, y, use, held=(), stats=False):
        """Posterior from the circuits in `use`, past and future; returns forecasts of `held` circuits.

        With stats=True returns instead, per circuit, the posterior-weighted counts of ones and shots at each frequency."""
        N, G, m, j = len(y), len(self.f), self.c["memory"], self.j
        e = self._evidence(y, use)
        q = np.full(G, 1 / G, np.float32)
        T, occ, tot, po = q.copy(), np.zeros(G, np.float32), 0., np.empty((N, G), np.float32)
        for t in range(N):
            for b in range(GROUPS):
                q = q * e[t, b]
                q /= q.sum()
                q = (1 - j) * q + j * T
            po[t] = q
            occ = self.g * occ + q
            tot = self.g * tot + 1
            T = (1 - m) / G + m * occ / tot
            q = q @ self.K
        # landing places of jumps: frequencies visited shortly before or after, from the same circuits only
        fl = lambda x: lfilter([1 - self.g], [1, -self.g], x, axis=0)
        n = fl(np.ones(N))
        T2 = ((1 - m) / G + m * (fl(po) + fl(po[::-1])[::-1]) / (n + n[::-1])[:, None]).astype(np.float32)
        T2 /= T2.sum(1, keepdims=True)
        F = np.empty((N, GROUPS, G), np.float32)
        q = np.full(G, 1 / G, np.float32)
        for t in range(N):
            for b in range(GROUPS):
                F[t, b] = q
                q = q * e[t, b]
                q /= q.sum()
                q = (1 - j) * q + j * T2[t]
            q = q @ self.K
        be = np.ones(G, np.float32)
        post = np.empty((N, GROUPS, G), np.float32)
        for t in range(N - 1, -1, -1):
            be = self.K @ be
            for b in range(GROUPS - 1, -1, -1):
                be = ((1 - j) * be + j * (T2[t] @ be)) * e[t, b]
                be /= be.max()
                x = F[t, b] * be
                post[t, b] = x / x.sum()
        if stats:
            n1, n0 = np.empty((66, G)), np.empty((66, G))
            for a, c in enumerate(ORDER):
                w = post[:, a // PER]
                n1[c] = y[:, c].astype(np.float32) @ w
                n0[c] = w.sum(0) - n1[c]
            return n1, n0
        out = np.full((N, 66), np.nan, np.float32)
        for a, c in enumerate(ORDER):
            if c in held:
                out[:, c] = post[:, a // PER] @ self.P[c]
        return out


def folds(k):
    """X and Y at the same idle time are held out together."""
    return [np.array([i % 33 % k == r for i in range(66)]) for r in range(k)]


def crossfit(tr, y, k):
    """Smoothed forecast of every shot that never used any outcome of the *same circuit*."""
    out = np.empty((len(y), 66), np.float32)
    for h in folds(k):
        out[:, h] = tr.smooth(y, ~h, np.flatnonzero(h))[:, h]
    return out


def fit(ys, th, c, iters=6, log=None):
    f = grid(c)
    for i in range(iters):
        tr = Tracker(th, c)
        n1, n0 = (sum(x) for x in zip(*(tr.smooth(y, np.ones(66, bool), stats=True) for y in ys)))

        def cost(x):
            if not (.3 < x[1] < 1.05 and 2 < x[0] < 8 and .3 < x[2] < .7 and .3 < x[3] < .7 and .5 < x[5] < 3):
                return 1e9
            P = table(x, f).astype(float)
            return -(n1 * np.log(P) + n0 * np.log1p(-P)).sum() / (n1.sum() + n0.sum())
        r = minimize(cost, th, method="Nelder-Mead", options={"maxiter": 600, "xatol": 1e-4, "fatol": 1e-9})
        th = r.x
        if log:
            log(i, np.round(th, 4), round(r.fun / np.log(2), 5))
    return th


def bits(y, p):
    p = np.clip(p, CLIP, 1 - CLIP)
    return -np.where(y == 1, np.log2(p), np.log2(1 - p))
