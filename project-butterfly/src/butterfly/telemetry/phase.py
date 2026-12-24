"""Pulse-tube phase: profile estimation, qubit-only tracking and causal estimation from raw vibration."""
from __future__ import annotations

import numpy as np
from scipy import signal

PERIOD_MS = 714.4833333333334  # published pulse-tube period (Kono et al. analysis code, Fig. 3)


def phase_bins(offset_ms, n_shots: int, nb: int, period: float = PERIOD_MS) -> np.ndarray:
    """Phase bin of every shot; offset_ms has one entry per sequence, shots are 1 ms apart."""
    t = np.asarray(offset_ms, float)[:, None] + np.arange(n_shots)[None]
    return np.minimum((np.mod(t, period) / period * nb).astype(np.int32), nb - 1)


def fit_profile(y, bins, nb: int, smooth: int = 5, prior: float = 50.0) -> np.ndarray:
    """Periodic event-rate profile lambda(phase): smoothed histogram shrunk to the mean rate."""
    b = bins.ravel()
    k = np.bincount(b, weights=y.ravel().astype(float), minlength=nb)
    n = np.bincount(b, minlength=nb).astype(float)
    if smooth > 1:
        w = np.ones(smooth) / smooth
        pad = smooth // 2
        k = np.convolve(np.r_[k[-pad:], k, k[:pad]], w, "valid")
        n = np.convolve(np.r_[n[-pad:], n, n[:pad]], w, "valid")
    m = y.mean()
    return np.clip((k + prior * m) / (n + prior), 1e-6, 1 - 1e-6)


def track_phase(y, profiles, readouts=None, period: float = PERIOD_MS):
    """Qubit-only Bayesian phase tracker (no telemetry at prediction time).

    y: (n_qubits, n_seq, n_shots) binary outcomes. profiles: (n_qubits, nb) event rates used as likelihood.
    readouts: (n_out, nb) functions of the *current* phase whose posterior mean is returned; defaults to the
    event rates themselves. Entry t of the output uses only outcomes at shots < t.
    """
    nq, ns, nt = y.shape
    nb = profiles.shape[1]
    lam = profiles.astype(np.float32)
    read = lam if readouts is None else np.asarray(readouts, np.float32)
    l1, l0 = np.log(lam), np.log1p(-lam)
    logw = np.zeros((ns, nb), np.float32)
    out = np.empty((len(read), ns, nt), np.float32)
    grid = (np.arange(nb) + 0.5) / nb * period
    for t in range(nt):
        b = np.minimum((np.mod(grid + t, period) / period * nb).astype(int), nb - 1)
        w = np.exp(logw - logw.max(1, keepdims=True))
        w /= w.sum(1, keepdims=True)
        out[:, :, t] = (w @ read[:, b].T).T
        for q in range(nq):
            hit = y[q, :, t][:, None] > 0
            logw += np.where(hit, l1[q, b][None], l0[q, b][None])
        logw -= logw.max(1, keepdims=True)
    return out


def window_profile(profile, w: int, period: float = PERIOD_MS):
    """P(at least one event in the next w shots | current phase) for independent shots with rate profile."""
    nb = len(profile)
    grid = (np.arange(nb) + 0.5) / nb * period
    b = np.minimum((np.mod(grid[:, None] + np.arange(w)[None], period) / period * nb).astype(int), nb - 1)
    return 1 - np.exp(np.log1p(-profile[b]).sum(1))


def causal_offset(reference, x, fs: float, window_s: float):
    """Offset (ms) of the first `window_s` of x inside `reference`, by normalised matched filtering."""
    n = int(window_s * fs)
    seg = x[:n] - x[:n].mean()
    c = signal.correlate(reference, seg, "valid")
    c = c / (np.sqrt(np.convolve(reference ** 2, np.ones(n), "valid")) * np.linalg.norm(seg) + 1e-30)
    i = int(np.argmax(c))
    return i / fs * 1e3, float(c[i])


def circular_error(a, b, period: float = PERIOD_MS):
    return (np.asarray(a, float) - np.asarray(b, float) + period / 2) % period - period / 2
