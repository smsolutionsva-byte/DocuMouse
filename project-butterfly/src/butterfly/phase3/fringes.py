"""Adaptive prediction of single atom-interferometer outcomes when the sensor-to-outcome relation changes between sessions.

EXPLORATORY: every session used here had been evaluated in Phase 2. All predictions are prequential (shot i from shots < i).

Physics-informed bank: each hypothesis fixes the two motion coefficients (a, b) of the published phase
    k_dir * (a w^2 + b w a_y) + commanded phase.
Given (a, b), the outcome is linear in (1, cos, sin), so offset, contrast and phase offset have an exact Gaussian posterior.
The weights of the hypotheses follow Bayes' rule; a small share is returned to the prior at each shot so that the bank can
notice that the relation has changed. A static bank (no share) and a frozen fit are the comparators.
"""
from __future__ import annotations

import numpy as np

from ..phase2 import atoms as A
from ..phase2.followup import _x


def shots(runs, lead=None):
    o = []
    for i, q in enumerate(runs):
        r = A.load(*q)
        om, ay, ph = _x(r, lead)
        o.append(np.stack([om, ay, ph, r["kdir"], r["R"], np.full(len(om), i)], 1))
    return np.concatenate(o)


def grid(step=(3., .5), amax=96., bmax=21.):
    a, b = np.meshgrid(np.arange(-amax, amax + 1, step[0]), np.arange(-bmax, bmax + .1, step[1]), indexing="ij")
    return np.stack([a.ravel(), b.ravel()], 1)


def features(D, H):
    om, ay, ph, kd = D[:, 0], D[:, 1], D[:, 2], D[:, 3]
    f = ph[:, None] - kd[:, None] * (np.outer(om ** 2, H[:, 0]) + np.outer(om * ay, H[:, 1]))
    return np.stack([np.ones_like(f), np.cos(f), kd[:, None] * np.sin(f)], -1)


class Bank:
    def __init__(self, H, prior=None, mean=(.48, 0., 0.), sd=(.03, .12, .12), noise=.045, share=0., forget=1.):
        self.H, self.share, self.forget, self.s2 = H, share, forget, noise ** 2
        self.prior = np.full(len(H), 1 / len(H)) if prior is None else prior
        self.m0, self.P0 = np.array(mean), np.diag(1 / np.array(sd) ** 2)
        self.reset()

    def reset(self):
        n = len(self.H)
        self.logw = np.log(self.prior + 1e-300)
        self.P = np.tile(self.P0, (n, 1, 1))
        self.q = np.tile(self.P0 @ self.m0, (n, 1))

    def step(self, X, y):
        """Predict y from X (n_hyp, 3), then learn from it. Returns (mean, predictive sd)."""
        C = np.linalg.inv(self.P)
        m = np.einsum("hij,hj->hi", C, self.q)
        mu = (X * m).sum(1)
        v = np.einsum("hi,hij,hj->h", X, C, X) + self.s2
        w = np.exp(self.logw - self.logw.max())
        w /= w.sum()
        pred = float(w @ mu)
        sd = float(np.sqrt(w @ (v + (mu - pred) ** 2)))
        self.weights = w
        self.logw = np.log(w + 1e-300) - .5 * (np.log(v) + (y - mu) ** 2 / v)
        g = self.forget
        self.P = g * self.P + (1 - g) * self.P0 + X[:, :, None] * X[:, None] / self.s2
        self.q = g * self.q + (1 - g) * (self.P0 @ self.m0) + X * (y / self.s2)
        if self.share:
            w = np.exp(self.logw - self.logw.max())
            w /= w.sum()
            self.logw = np.log((1 - self.share) * w + self.share * self.prior)
        return pred, sd


def run_bank(D, H, **kw):
    b = Bank(H, **kw)
    X = features(D, H)
    p, top = np.empty(len(D)), np.empty((len(D), 2))
    s = np.empty(len(D))
    for i in range(len(D)):
        p[i], s[i] = b.step(X[i], D[i, 4])
        top[i] = H[np.argmax(b.weights)]
    return p, s, top, b


def frozen(train, H, D):
    """Best single (a, b) with ordinary least squares on `train`, then unchanged."""
    X = features(train, H)
    best = None
    for h in range(len(H)):
        c, *_ = np.linalg.lstsq(X[:, h], train[:, 4], rcond=None)
        e = ((train[:, 4] - X[:, h] @ c) ** 2).sum()
        if best is None or e < best[0]:
            best = (e, h, c)
    _, h, c = best
    return features(D, H[h:h + 1])[:, 0] @ c, H[h], c


def periodic(D, H, every, first):
    """Refit on the latest `every` completed shots; before the first refit use `first`."""
    p = first.copy()
    for i in range(every, len(D), every):
        p[i:i + every] = frozen(D[i - every:i], H, D[i:i + every])[0]
    return p


def online_features(D, n=300, lam=.999, seed=0, ridge=3.):
    """Model-free online learning: recursive least squares on random Fourier features of (w, a_y, phase, direction)."""
    rng = np.random.default_rng(seed)
    Z = D[:, :4] / np.array([.12, 1.5, 1., 1.])
    W, u = rng.normal(size=(n, 4)) * np.array([1.2, 1.2, 1., .5]), rng.uniform(0, 2 * np.pi, n)
    F = np.hstack([np.ones((len(D), 1)), np.sqrt(2 / n) * np.cos(Z @ W.T + u)])
    P, c = np.eye(n + 1) / (ridge * .045 ** 2) * .045 ** 2, np.zeros(n + 1)
    c[0] = .48
    out = np.empty(len(D))
    for i, x in enumerate(F):
        out[i] = x @ c
        k = P @ x / (lam + x @ P @ x)
        c = c + k * (D[i, 4] - out[i])
        P = (P - np.outer(k, x @ P)) / lam
        if i % 50 == 0:
            P = (P + P.T) / 2
            P *= min(1, 50 / max(np.trace(P) / (n + 1), 1e-9))
    return out


def running_mean(D, half=100):
    g, a, n = .5 ** (1 / half), .48 * 5, 5.
    o = np.empty(len(D))
    for i, y in enumerate(D[:, 4]):
        o[i] = a / n
        a, n = g * a + y, g * n + 1
    return o


def compare(which, lead=None):
    """Prequential comparison; returns skill against a running mean, in total and for the first shots."""
    import time
    tr, t1, ju = (shots(r, lead) for r in (A.POINT_TRAIN, A.POINT_TEST, A.POINT_NEW))
    D = {"march": t1, "june": ju, "stream": np.concatenate([t1, ju])}[which]
    y, base, H, small = D[:, 4], running_mean(D), grid(), grid((6., 1.))
    P, sec = {}, {}

    def add(n, f):
        t = time.perf_counter()
        P[n] = f()
        sec[n] = 1e6 * (time.perf_counter() - t) / len(D)
    fz, h, _ = frozen(tr, H, D)
    add("frozen", lambda: fz)
    add("periodic", lambda: periodic(D, small, 240, fz))
    add("online_model_free", lambda: online_features(D))
    top = {}

    def bank(n, **kw):
        p, s, t, _ = run_bank(D, H, **kw)
        top[n] = {"final": t[-1], "path": t[::50], "z_sd": float(np.std((y - p) / s))}
        return p
    add("bank", lambda: bank("bank"))
    add("bank_with_restart", lambda: bank("bank_with_restart", share=.001, forget=.999))
    sk = lambda p, i, j: float(1 - ((y[i:j] - p[i:j]) ** 2).mean() / ((y[i:j] - base[i:j]) ** 2).mean())
    n = len(D)
    win = {"all": (0, n), "shots_1_50": (0, 50), "shots_51_200": (50, 200), "shots_201_500": (200, 500)}
    if which == "stream":
        m = len(t1)
        win = {"march": (0, m), "june_1_50": (m, m + 50), "june_51_200": (m + 50, m + 200), "june_201_500": (m + 200, m + 500), "june_all": (m, n)}
    ids = D[:, 5].astype(int) + (np.arange(n) >= len(t1)) * 100 * (which == "stream")
    return {"shots": n, "march_coefficients": h, "skill": {k: {w: sk(p, *ij) for w, ij in win.items()} for k, p in P.items()},
            "per_run": {k: [sk(p, *(np.flatnonzero(ids == r)[[0, -1]] + [0, 1])) for r in np.unique(ids)] for k, p in P.items()},
            "bank": top, "microseconds_per_shot": sec,
            "rolling": {k: [sk(p, i, i + 100) for i in range(0, n - 99, 100)] for k, p in P.items()}}
