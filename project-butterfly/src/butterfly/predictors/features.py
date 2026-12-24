"""Strictly causal feature construction for the per-shot and windowed tasks."""
from __future__ import annotations

import numpy as np

from ..telemetry.phase import PERIOD_MS, window_profile

LAGS = (1, 2, 3, 5)
ROLL = (5, 20, 80)


def _roll(cs, t, w):
    """Mean of y over [t-w, t-1]; cs has a leading zero column."""
    return (cs[:, t] - cs[:, np.maximum(t - w, 0)]) / w


def history(y, tracked, t):
    """Features at prediction times t (1-D shot indices) for all sequences.

    y: (2, n_seq, n_shots) binary, tracked: output of track_phase. Nothing at index >= t is read.
    Returns dict name -> (n_seq, len(t)).
    """
    f = {}
    ns, nt = y.shape[1:]
    p1 = int(round(PERIOD_MS))
    for q in (0, 1):
        cs = np.concatenate([np.zeros((ns, 1), np.float32), np.cumsum(y[q], 1, dtype=np.float32)], 1)
        for lag in LAGS:
            f[f"q{q}_lag{lag}"] = y[q][:, t - lag].astype(np.float32)
        for w in ROLL:
            f[f"q{q}_roll{w}"] = _roll(cs, t, w)
        # the same phase one and two pulse-tube periods ago, inferred from outcomes alone
        for k in (1, 2):
            for hw in (4, 15):
                c = t - k * p1
                f[f"q{q}_per{k}_{hw}"] = (cs[:, np.maximum(c + hw + 1, 0)] - cs[:, np.maximum(c - hw, 0)]) / (2 * hw + 1)
        f[f"q{q}_sofar"] = cs[:, t] / t
    # posterior means of the same phase functions the telemetry models receive (see readout_profiles)
    for i, r in enumerate(tracked):
        f[f"track{i}"] = _logit(r[:, t]) if i < N_RATE else r[:, t]
    return f


N_RATE = 4  # number of leading readouts that are probabilities


def readout_profiles(profiles, joint_profile, w, period=PERIOD_MS):
    """Functions of phase offered to *both* sides: exactly (telemetry) or as posterior means (qubit-only)."""
    nb = profiles.shape[1]
    ang = 2 * np.pi * (np.arange(nb) + 0.5) / nb
    return np.stack([profiles[0], profiles[1], joint_profile, window_profile(joint_profile, w, period)] +
                    [g(k * ang) for k in (1, 2, 3) for g in (np.sin, np.cos)])


def telemetry(readouts, bins, t):
    """Phase features; `bins` must come from the telemetry offset only."""
    v = readouts[:, bins[:, t]]
    return {f"phase{i}": (_logit(r) if i < N_RATE else r).astype(np.float32) for i, r in enumerate(v)}


def _logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def stack(*groups):
    names, cols = [], []
    for g in groups:
        for k, v in g.items():
            names.append(k)
            cols.append(np.asarray(v, np.float32).ravel())
    return np.stack(cols, 1), names
