"""What could any sensor have told us? Three bounds from outcomes alone.

Setting: outcome y has P(y=1 | L) = p(L), where L is everything a sensor could know. q is any forecast.

1. TWO-SHOT BOUND. Let y' be a second shot of the same circuit with the same L, independent of y given L, and let q use neither.
   Then E[(y-q)(y'-q) / (q(1-q))] = E[chi2(p || q)], and because KL <= log2(1 + chi2),
        loss(q) - log2(1 + E chi2)  <=  H(y | L)  <=  loss(q).
   A sensor for L can therefore improve q by at most log2(1 + C). No L is named, and no sensor is needed.
   Blind to: variables that change between the two shots.
2. COHERENCE BOUND. If the measurement is a trusted (possibly noisy) spin measurement, a sensor of *any* speed can only split the state
   into purer ones. The entropy left for the best split is h((1 + sqrt(1 - c^2)) / 2), where c is the coherence across the
   measured axis (Yuan et al. 2015, from Wootters' formula). c is measured with the other basis, conditioned on the record.
3. COMMON-MODE BOUND. A disturbance of the whole laboratory acts on two qubits in the same shot, however fast it is.
"""
from __future__ import annotations

import numpy as np

from .shots import CLIP, IDLE


def h2(p):
    p = np.clip(p, 1e-12, 1 - 1e-12)
    return -p * np.log2(p) - (1 - p) * np.log2(1 - p)


def coherence_floor(c):
    return h2((1 + np.sqrt(np.clip(1 - np.asarray(c, float) ** 2, 0, 1))) / 2)


def pair_excess(y, q, lag):
    """chi2 per sweep: (y_t - q_t)(y_{t+lag} - q_t) / v_t, averaged over circuits. q_t must not depend on either outcome."""
    q = np.clip(q.astype(float), CLIP, 1 - CLIP)
    n = len(y) - lag
    return ((y[:n] - q[:n]) * (y[lag:] - q[:n]) / (q[:n] * (1 - q[:n]))).mean(1)


def sensitivity(q, th):
    """d p / d f per kHz of each shot, from the forecast of the partner basis (sin and cos of the same phase)."""
    k = 2e-3 * np.pi * IDLE
    return np.hstack([k * (q[:, 33:] - th[3]), -k * (q[:, :33] - th[2])])


def sweep_frequency_error(y, q, th):
    """Least-squares frequency offset of each sweep left in the residuals (kHz), and its information (1/kHz^2)."""
    q = np.clip(q.astype(float), CLIP, 1 - CLIP)
    s, v = sensitivity(q, th), q * (1 - q)
    i = (s * s / v).sum(1)
    return (s * (y - q) / v).sum(1), i
