"""SYNTHETIC. Single projective qubit outcomes with a synchronised sensor, under controlled kinds of change.

One world is learned; every test world changes one thing at mid-record. The truth (phase, coupling) is used only for
the oracle reference. These runs validate the method and show when a sensor *could* help. They say nothing about nature.
"""
from __future__ import annotations

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier

from ..statistics.information import log_loss_bits
from . import matched as M

REGIMES = ["stationary", "sudden_shock", "frequency_change", "amplitude_change", "calibration_drift",
           "coupling_reversed", "irregular_interference", "sensor_unrelated"]


def world(regime, n, rng, vis=.8, sensor_noise=.15):
    """Returns outcomes y, sensor s (one reading before each shot) and the true P(1)."""
    t = np.arange(n)
    ch = t >= n // 2
    f = np.where(ch & (regime == "frequency_change"), .043, .011)
    a = np.where(ch & (regime == "amplitude_change"), 2.0, .8)
    x = a * np.sin(2 * np.pi * np.cumsum(f * (1 + .3 * np.convolve(rng.standard_normal(n + 200), np.ones(201) / 14.2, "valid"))) + rng.uniform(0, 6.28))
    if regime == "sudden_shock":
        for c in rng.choice(np.arange(n // 2, n - 200), max(n // 1000, 1), replace=False):
            x[c:c + 200] += 2.5 * np.exp(-np.arange(200) / 40) * np.cos(np.arange(200) * .35)
    if regime == "irregular_interference":
        on = np.cumsum(rng.random(n) < .01) % 2 == 1
        x = x + np.where(ch & on, 1.8 * np.repeat(rng.choice([-1, 1], n // 7 + 1), 7)[:n], 0)
    g = np.where(ch & (regime == "coupling_reversed"), -1.0, 1.0)
    phi0 = np.pi / 2 + (np.where(ch, (t - n // 2) / (n / 2) * np.pi, 0) if regime == "calibration_drift" else 0)
    p = .5 - .5 * vis * np.cos(phi0 + g * x)
    y = (rng.random(n) < p).astype(np.uint8)
    s = x + sensor_noise * rng.standard_normal(n)
    if regime == "sensor_unrelated":
        s = np.roll(s, int(rng.integers(n // 4, 3 * n // 4)))
    return y, s, p


def features(y, s, t0=200):
    """Matched causal blocks (12 columns each): outcomes up to t-1, sensor readings up to just before shot t."""
    t = np.arange(t0, len(y))
    blocks = []
    for v, lag0 in ((y.astype(float), 1), (s, 0)):
        c = np.r_[0, np.cumsum(v)]
        e = t - lag0 + 1
        blocks.append(np.stack([v[t - lag0 - k] for k in range(6)] + [(c[e] - c[e - w]) / w for w in (5, 10, 20, 50, 100, 200)], 1))
    return blocks[0].astype(np.float32), blocks[1].astype(np.float32), t


def run(cfg, regimes=REGIMES):
    arms = {"history": (1, 0), "sensor": (0, 1), "both": (1, 1), "neither": (0, 0)}
    rows = {r: [] for r in regimes}
    for rep in range(cfg["reps"]):
        for r in regimes:
            r0, r1, rs = np.random.default_rng([cfg["seed"], rep, REGIMES.index(r)]).spawn(3)
            sham = r == "sensor_unrelated"
            tr = world("sensor_unrelated" if sham else "stationary", cfg["n"], r0)
            te = world(r, cfg["n"], r1)
            (h0, s0, t), (h1, s1, _) = features(*tr[:2]), features(*te[:2])
            y0, y1 = tr[0][t], te[0][t]
            late = t >= cfg["n"] // 2
            row = {"constant": log_loss_bits(y1, y0.mean())[late].mean(), "oracle": log_loss_bits(y1, te[2][t])[late].mean()}
            q = [M.sham(v, rs) for v in (h0, s0, h1, s1)]
            for a, (uh, us) in arms.items():
                X0, X1 = np.hstack([h0 if uh else q[0], s0 if us else q[1]]), np.hstack([h1 if uh else q[2], s1 if us else q[3]])
                m = HistGradientBoostingClassifier(learning_rate=.08, max_iter=80, max_leaf_nodes=12, min_samples_leaf=100,
                                                   early_stopping=False, random_state=0).fit(X0, y0)
                row[a] = log_loss_bits(y1, np.clip(m.predict_proba(X1)[:, 1], 1e-6, 1 - 1e-6))[late].mean()
            rows[r].append(row)
    out = {}
    for r, v in rows.items():
        k = {a: np.array([x[a] for x in v]) for a in v[0]}
        g = (k["history"] - k["both"]) / k["constant"]
        out[r] = {"skill": {a: float(1 - x.mean() / k["constant"].mean()) for a, x in k.items()}, "reps": len(v),
                  "sensor_over_history": float(g.mean()), "se": float(g.std(ddof=1) / np.sqrt(len(g)))}
    return out
