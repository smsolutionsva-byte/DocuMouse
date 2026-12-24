"""Reproduction of published numbers from Kono et al. (2024) before any new analysis."""
from __future__ import annotations

import numpy as np
from scipy.optimize import curve_fit

from ..datasets import epfl
from ..statistics.information import mutual_information
from ..telemetry.phase import PERIOD_MS, causal_offset, circular_error, fit_profile, phase_bins

PUBLISHED = {
    "PE_off_%": 0.12371766, "PE_on_%": 1.24960613, "PF_on_%": 0.14570036,  # Fig. 2f fit, notebook output
    "pop_Q0": [0.984786860888860, 0.013447423135080645, 0.001765688004032258],  # run 751, notebook output
    "pop_Q1": [0.9848606823336693, 0.013143349924395161, 0.001995967741935484],
    "MI_bits": 0.0027806634947902496, "flip_MI_bits": 0.13284413557470037, "period_ms": PERIOD_MS,
    "PT_frequency_Hz": 1.4,
}


def _gauss_mix(x, *p):
    n = len(p) // 3
    return sum(p[2 * n + i] * np.exp(-(x - p[i]) ** 2 / 2 / p[n + i] ** 2) for i in range(n))


def mixture_populations(r, n_comp):
    """Fig. 2f: least-squares Gaussian mixture fitted to the quadrature histogram (separation errors removed)."""
    c, e = np.histogram(r, bins=100, range=(-25 / epfl.NORMS[0], 35 / epfl.NORMS[0]))
    x = (e[1:] + e[:-1]) / 2
    mu = np.array([-9, 8, 21][:n_comp]) / epfl.NORMS[0]
    sg = np.full(n_comp, 2 / epfl.NORMS[0])
    a = np.array([.98, .012, .0015][:n_comp]) * c.max()
    # Poisson weights; the authors used unweighted least squares, so small differences are expected
    p, _ = curve_fit(_gauss_mix, x, c, p0=np.r_[mu, sg, a], sigma=np.sqrt(c + 1), maxfev=20000)
    area = np.abs(p[n_comp:2 * n_comp] * p[2 * n_comp:])
    return (area / area.sum()).tolist()


def ordered(mat):
    """Reindex the authors' 4x4 (initial, flip) table to (Q0 transition, Q1 transition)."""
    out = np.zeros((4, 4))
    for ti in range(4):
        for tj in range(4):
            out[ti, tj] = mat[2 * (ti // 2) + tj // 2][2 * (ti % 2) + tj % 2]
    return out


def reproduce():
    raw = epfl.raw_dir()
    s, off = epfl.load()
    out = {}
    for q in (0, 1):
        pops = np.bincount(s[q].ravel(), minlength=3) / s[q].size
        out[f"pop_Q{q}"] = pops.tolist()
    y = (s > 0).astype(np.uint8)
    out["MI_bits_our_classifier"] = mutual_information(np.bincount((2 * y[0] + y[1]).ravel(), minlength=4).reshape(2, 2), "kono")
    stat = np.array(epfl.load_pickles(raw / "Fig3aceFig5Fig7FigS11/data/statistics_wrapped_period")[0], float)
    out["MI_bits"] = mutual_information(stat.sum(0).reshape(2, 2), "kono")
    out["MI_bits_with_nat_to_bit_fix"] = mutual_information(stat.sum(0).reshape(2, 2), True)
    _, mats = epfl.load_pickles(raw / "Fig3aceFig5Fig7FigS11/data/error_mat")
    out["flip_MI_bits"] = max(mutual_information(ordered(m), "kono") for m in mats)

    on = np.load(next((raw / "Fig2").glob("*582*_r.npy")))[0].ravel() / epfl.NORMS[0]
    offd = np.load(next((raw / "Fig2").glob("*774, 797*_r.npy")))[0].ravel() / epfl.NORMS[0]
    p_on, p_off = mixture_populations(on, 3), mixture_populations(offd, 2)
    out |= {"PE_off_%": 100 * p_off[1], "PE_on_%": 100 * p_on[1], "PF_on_%": 100 * p_on[2]}

    v, fs = epfl.load_vibration()
    env = np.abs(v)
    w = np.ones(50) / 50
    lags = []
    for e in env:
        e = np.convolve(e, w, "same")
        e = e - e.mean()
        ac = np.fft.irfft(np.abs(np.fft.rfft(e, 2 * len(e))) ** 2)[: len(e)]
        lo, hi = int(.5 * fs), int(.9 * fs)
        lags.append((lo + int(np.argmax(ac[lo:hi]))) / fs * 1e3)
    out["period_ms"] = float(np.mean(lags))
    out["period_ms_sd"] = float(np.std(lags, ddof=1))
    out["PT_frequency_Hz"] = 1000 / out["period_ms"]

    # the record starts 0.5 s before the first shot; same phase origin as the qubit data
    ph = np.mod(off[:len(v), None] + np.arange(v.shape[1]) / fs * 1e3 - 500, PERIOD_MS)
    b = np.minimum((ph / PERIOD_MS * 143).astype(int), 142).ravel()
    out["vibration_rms_by_phase"] = np.sqrt(np.bincount(b, (v ** 2).ravel(), 143) / np.bincount(b, minlength=143)).tolist()

    pr = np.stack([fit_profile(y[q], phase_bins(off, y.shape[2], 143), 143, smooth=1, prior=0) for q in (0, 1)])
    out["phase_resolved_nonG_min_max"] = [[float(p.min()), float(p.max())] for p in pr]
    out["causal_alignment"] = {}
    for win in (.25, .5, 1.0, 2.0):
        r = [causal_offset(v[0], v[k], fs, win) for k in range(1, len(v))]
        out["causal_alignment"][str(win)] = {
            "error_ms": [float(circular_error(a, o)) for (a, _), o in zip(r, off[1:10])], "corr": [float(c) for _, c in r]}
    return {"published": PUBLISHED, "reproduced": out}
