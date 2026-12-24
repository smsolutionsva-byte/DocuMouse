"""Measured pulse-tube-resolved transition rates (EPFL Fig. 4i) as input for simulated codes."""
from __future__ import annotations

import numpy as np

from ..datasets import epfl

Q0 = 1  # the authors' Fig. 4 notebook orders qubits [2, 3]; device qubit 3 is the paper's Q0


def _nominal(s):
    return s.state["_nominal_value"] if hasattr(s, "state") else float(s)


def relaxation_by_phase(n_phase: int, qubit: int = Q0):
    """Total G<->E rate (up + down, 1/s) on a uniform phase grid of the 714 ms cycle.

    File units are kHz. Upward: total rate out of G. Downward: E->G. A 3-point running median removes isolated
    fit failures; non-finite fits are interpolated.
    """
    objs = epfl.load_pickles(epfl.raw_dir() / "Fig4FigS6FigS7" / "rates")
    t = np.asarray([float(x) for x in objs[0]])
    up = np.array([_nominal(x) for x in objs[1][qubit][0]])
    down = np.array([_nominal(x) for x in objs[2][qubit][1][0]])
    tot = (up + down) * 1e3
    ok = np.isfinite(tot) & (tot > 0)
    tot = np.interp(t, t[ok], tot[ok])
    tot = np.median(np.stack([np.roll(tot, 1), tot, np.roll(tot, -1)]), 0)
    g = (np.arange(n_phase) + .5) / n_phase * t[-1]
    # average the measured rate inside each phase bin so that the cycle mean is preserved
    fine = np.interp((np.arange(n_phase * 40) + .5) / (n_phase * 40) * t[-1], t, tot).reshape(n_phase, 40).mean(1)
    return g / t[-1], fine, {"qubit": "Q0", "non_finite_fits": int((~ok).sum()),
                             "up_kHz_range": [float(np.nanmin(up)), float(np.nanmax(up))],
                             "down_kHz_range": [float(np.nanmin(down)), float(np.nanmax(down))],
                             "caveat": "rates measured under continuous readout, which itself adds state flips"}
