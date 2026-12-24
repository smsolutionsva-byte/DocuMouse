"""Equal-capacity comparisons: every contrast uses one learner, one column count and one training set.

Phase 1 showed that a sham sensor can look useful when the two sides use different learners. Here the weaker side is
always padded with *sham* columns: real telemetry (or history) shifted in time within its own record, so its
distribution and autocorrelation are intact but its relation to the outcome is not.
"""
from __future__ import annotations

import numpy as np
from sklearn.ensemble import ExtraTreesRegressor, HistGradientBoostingRegressor
from sklearn.linear_model import RidgeCV
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from ..statistics.inference import holm
from ..statistics.information import h2


def regressor(name, seed=0):
    if name == "trees":
        return ExtraTreesRegressor(400, min_samples_leaf=4, max_features=.5, random_state=seed, n_jobs=4)
    if name == "ridge":
        return make_pipeline(StandardScaler(), RidgeCV(np.logspace(-2, 5, 22), cv=TimeSeriesSplit(5)))
    if name == "hgb":
        return HistGradientBoostingRegressor(learning_rate=.05, max_iter=150, max_leaf_nodes=8, min_samples_leaf=20,
                                             l2_regularization=1., random_state=seed)
    raise ValueError(name)


def sham(x, rng, lo=.25, hi=.75):
    """Circular time shift of whole rows by a random 25-75 % of the record."""
    n = len(x)
    return np.roll(x, int(rng.integers(int(lo * n), max(int(hi * n), int(lo * n) + 1))), axis=0)


ARMS = {"history": (True, False), "telemetry": (False, True), "both": (True, True), "neither": (False, False)}


def design(settings, hist, tele, arm, rng):
    """Columns are always settings | history slot | telemetry slot; a slot not granted to the arm holds a sham."""
    uh, ut = ARMS[arm]
    s1, s2 = rng.spawn(2)
    return np.hstack([settings, hist if uh else sham(hist, s1), tele if ut else sham(tele, s2)])


def fit_arms(train, test, learner, seed=0, arms=tuple(ARMS), n_sham=1):
    """train/test: lists of (settings, history, telemetry, y) records. Returns arm -> list of test predictions.

    Predictions are averaged over `n_sham` independent sham draws so that no arm depends on one lucky shift.
    """
    out = {}
    for arm in arms:
        acc = [0.0] * len(test)
        for d in range(n_sham):
            rng = np.random.default_rng([seed, d, 17])        # same shifts for every arm
            rs = rng.spawn(len(train) + len(test))
            X = np.vstack([design(s, h, t, arm, r) for (s, h, t, _), r in zip(train, rs)])
            y = np.concatenate([r[3] for r in train])
            m = regressor(learner, seed + d).fit(X, y)
            P = m.predict(np.vstack([design(s, h, t, arm, r) for (s, h, t, _), r in zip(test, rs[len(train):])]))
            for i, v in enumerate(np.split(P, np.cumsum([len(r[3]) for r in test])[:-1])):
                acc[i] = acc[i] + v / n_sham
        out[arm] = acc
    return out


def blocks(lengths, size):
    """Block ids that never straddle two records."""
    out, k = [], 0
    for n in lengths:
        b = np.arange(n) // size
        out.append(b + k)
        k += b[-1] + 1
    return np.concatenate(out)


def paired_gain(loss_a, loss_b, loss_ref, block_id, n_boot=4000, seed=0, alpha=.01):
    """Relative reduction (sum a - sum b) / sum ref with a block bootstrap that resamples all three together."""
    k = block_id.max() + 1
    a, b, c = (np.bincount(block_id, v, k) for v in (loss_a, loss_b, loss_ref))
    ix = np.random.default_rng(seed).integers(0, k, (n_boot, k))
    boot = (a[ix] - b[ix]).sum(1) / c[ix].sum(1)
    est = float((a.sum() - b.sum()) / c.sum())
    lo, hi = np.quantile(boot, [alpha / 2, 1 - alpha / 2])
    return {"gain": est, "ci_low": float(lo), "ci_high": float(hi), "se": float(boot.std(ddof=1)),
            "p_one_sided": float((1 + np.sum(boot - est >= est)) / (n_boot + 1)), "blocks": int(k), "n": int(len(loss_a))}


def verdicts(tests: dict, alpha=.01):
    """Holm across the family; `mme` is stored with each test."""
    names = list(tests)
    _, adj = holm([tests[k]["p_one_sided"] for k in names], alpha)
    for k, p in zip(names, adj):
        t = tests[k]
        sig = p <= alpha and t["ci_low"] > 0
        t["p_holm"] = float(p)
        t["verdict"] = ("supported (meaningful)" if sig and t["ci_low"] >= t["mme"] else
                        "supported but below meaningful effect" if sig and t["ci_high"] < t["mme"] else
                        "supported, size inconclusive" if sig else "not supported")
    return tests


def atom_bits(r, p):
    """Mean log loss (bits) for the state of ONE atom when a fraction r is found in F=2 and p was forecast."""
    p = np.clip(p, 1e-3, 1 - 1e-3)
    r = np.clip(r, 0, 1)
    return -(r * np.log2(p) + (1 - r) * np.log2(1 - p))


def irreducible_atom_bits(r):
    """Entropy left in one atom's outcome even if the ensemble fraction were known exactly."""
    return h2(np.clip(r, 0, 1))
