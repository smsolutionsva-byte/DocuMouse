"""How many shots does a laboratory need? Log-likelihood argument, checked by simulation (tests/test_phase2.py)."""
from __future__ import annotations

import numpy as np
from scipy.stats import norm

from ..statistics.information import h2


def shots_needed(gain_bits, alpha=.01 / 6, power=.9):
    """Independent shots needed to see that a sensor removes `gain_bits` of log loss per shot.

    For a small true gain D (nats) the per-shot log-likelihood ratio has mean D and variance 2 D.
    """
    d = gain_bits * np.log(2)
    return int(np.ceil((norm.isf(alpha) + norm.ppf(power)) ** 2 * 2 / d))


def ramsey_gain_bits(phase_sd, visibility=.9, n=200_001):
    """Bits per shot gained at mid-fringe if a sensor gives the phase noise (rad) exactly."""
    q = norm.ppf((np.arange(n) + .5) / n) * phase_sd
    return float(1 - h2(np.clip(.5 + .5 * visibility * np.sin(q), 1e-12, 1 - 1e-12)).mean())


def table():
    return [{"phase_noise_known_to_sensor_rad": s, "gain_bits_per_shot": ramsey_gain_bits(s), "independent_shots": shots_needed(ramsey_gain_bits(s))}
            for s in (.01, .03, .1, .3, 1.)]
