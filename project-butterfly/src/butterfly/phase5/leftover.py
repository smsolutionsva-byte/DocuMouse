"""Is there *any* pattern left? A tree-boosting learner may use whatever it likes in the past of the shot: the tracker's forecast, the
last outcomes in time order, the same circuit in earlier sweeps, and the other two qubits. It corrects the forecast on the logit scale."""
from __future__ import annotations

import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor

from . import measure as M
from . import shots as S

LAST, SWEEPS = 12, 6


def features(qubit, session, cfg, qubits, every=1):
    y, q = M.read(qubit, session, cfg)
    p = q["causal"]
    r = ((y - p) / np.sqrt(p * (1 - p))).astype(np.float32)
    N, o = len(y), S.ORDER
    flat = r[:, o].ravel()
    X = [np.log(p / (1 - p))[:, o].ravel(), np.tile(np.arange(66), N)]
    X += [np.roll(flat, l) for l in range(1, LAST + 1)]
    X += [np.roll(r, l, 0)[:, o].ravel() for l in range(1, SWEEPS + 1)]
    X += [np.roll(np.convolve(flat, np.ones(k) / k)[:len(flat)], 1) for k in (66, 660, 6600)]
    for b in qubits:
        if b != qubit:
            yb, qb = M.read(b, session, cfg)
            g = ((yb - qb["causal"]) / np.sqrt(qb["causal"] * (1 - qb["causal"])))[:, o].ravel()
            X += [np.roll(g, l) for l in (1, 2, 66)]
    k = slice(cfg["burn"] * 66, (N - cfg["burn"]) * 66, every)
    return np.column_stack([x[k] for x in X]).astype(np.float32), y[:, o].ravel()[k], p[:, o].ravel()[k]


def train(qubit, cfg, qubits, rounds=40, rate=.1):
    """Newton boosting of the logit with the tracker's forecast as offset; stops when a held-out calibration session stops improving."""
    parts = [features(qubit, s, cfg, qubits, 5) for s in cfg["calibration_sessions"]]
    X, y, p = (np.concatenate([a[i] for a in parts[:-1]]) for i in range(3))
    Xv, yv, pv = parts[-1]
    lg, lv = np.log(p / (1 - p)), np.log(pv / (1 - pv))
    base = best = S.bits(yv, pv).mean()
    trees, keep = [], 0
    for i in range(rounds):
        m = 1 / (1 + np.exp(-lg))
        h = m * (1 - m)
        t = HistGradientBoostingRegressor(max_iter=1, learning_rate=1., max_leaf_nodes=15, min_samples_leaf=2000, early_stopping=False)
        t.fit(X, (y - m) / h, sample_weight=h)
        lg = lg + rate * t.predict(X)
        lv = lv + rate * t.predict(Xv)
        trees.append(t)
        l = S.bits(yv, 1 / (1 + np.exp(-lv))).mean()
        if l < best:
            best, keep = l, i + 1
    return trees[:keep], {"validation_loss_tracker": float(base), "validation_loss_corrected": float(best), "trees_kept": keep}


def score(trees, qubit, session, cfg, qubits, rate=.1):
    X, y, p = features(qubit, session, cfg, qubits, 1)
    l = np.log(p / (1 - p))
    for t in trees:
        l = l + rate * t.predict(X)
    return float(S.bits(y, p).mean()), float(S.bits(y, 1 / (1 + np.exp(-l))).mean())
