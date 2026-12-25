"""Common-mode bound: which share of two qubits' dephasing comes from one shared source, however fast?

Let a random phase d_a with variance 2 t / Tphi_a act on qubit a during a shot of idle time t, and let g be the shared share:
cov(d_a, d_b) = g * 2 t / sqrt(Tphi_a Tphi_b). To first order the two residuals of the same shot then have covariance
    s_a s_b g 2 t / sqrt(Tphi_a Tphi_b),      s = dp / dphase,
so g is a regression slope. Sum of squared weights sets the error, not any assumption about what the source is.
g < 0 would mean that the source moves the two qubits in opposite directions."""
from __future__ import annotations

import numpy as np
from scipy.optimize import curve_fit

from . import bounds as B
from . import shots as S


def relaxation(qubit, cfg):
    """T1 in us from the Z circuits of the calibration sessions."""
    z = np.mean([S.load(qubit, s, cfg["sweeps"], (2,)).mean(0) for s in cfg["calibration_sessions"]], 0)
    p, _ = curve_fit(lambda t, a, b, T: a + b * np.exp(-t / T), S.IDLE, z, (.02, .4, 100.), bounds=([0, 0, 5], [.2, 1, 2000]))
    return float(p[2])


def pure(th, t1):
    """Pure dephasing time; the decay exponent is close to one, and T2 is used as the 1/e time."""
    return float(1 / max(1 / np.exp(th[0]) - .5 / t1, 1e-4))


def phase_slope(q, th):
    return np.hstack([q[:, 33:] - th[3], -(q[:, :33] - th[2])])


def share(ya, qa, tha, ya_phi, yb, qb, thb, yb_phi, shift=0):
    """Returns numerator and denominator of g; shift > 0 compares different sweeps (control)."""
    n = len(ya) - shift
    k = 2 * np.tile(S.IDLE, 2) / np.sqrt(ya_phi * yb_phi)
    va, vb = qa * (1 - qa), qb * (1 - qb)
    ra, rb = (ya - qa) / va, (yb - qb) / vb
    sa, sb = phase_slope(qa, tha), phase_slope(qb, thb)
    a, b = slice(0, n), slice(shift, shift + n)
    m = sa[a] * sb[b] * k
    return float((m * ra[a] * rb[b]).sum()), float((m * m / (va[a] * vb[b])).sum())


def synthetic(g, n, tha, thb, ta, tb, rng):
    """SYNTHETIC check: two qubits with fast random phases, share g of them common. Returns estimate and its expected error."""
    t = np.tile(S.IDLE, 2)
    f = rng.uniform(-20, 20, (2, n))
    c = rng.normal(size=(n, 66))
    out = []
    for i, (th, T) in enumerate(((tha, ta), (thb, tb))):
        own = rng.normal(size=(n, 66))
        d = np.sqrt(2 * t / T) * (np.sqrt(abs(g)) * c * (np.sign(g) if i else 1) + np.sqrt(1 - abs(g)) * own)
        amp = .5 * th[1] * np.exp(-(t / np.exp(th[0])) ** th[5]) * np.exp(t / T)      # decay not caused by the random phase
        ph = 2e-3 * np.pi * f[i][:, None] * t + th[4]
        off = np.repeat([th[2], th[3]], 33)
        fn = lambda x: np.hstack([np.sin(x[:, :33]), np.cos(x[:, 33:])])
        p = off + amp * fn(ph + d)
        q = off + amp * np.exp(-t / T) * fn(ph)
        out += [(rng.random(p.shape) < p).astype(np.int8), np.clip(q, S.CLIP, 1 - S.CLIP)]
    a, b = share(out[0], out[1], tha, ta, out[2], out[3], thb, tb)
    return a / b, b ** -.5


def known_kicks(q, th, tphi, share=1.):
    """Entropy that would remain if a sensor reported every dephasing kick within the shot (model-based). The phase comes from the
    forecast; the coherence lost to dephasing is put back; energy relaxation and readout error stay. With share < 1 the sensor sees only
    that part of the variance of the kicks."""
    x, y = q[:, :33] - th[2], q[:, 33:] - th[3]
    ph = np.arctan2(x, y)
    a = np.minimum(.5 * th[1] * np.exp(-(S.IDLE / np.exp(th[0])) ** th[5] + share * S.IDLE / tphi), .5 * th[1])
    z, w = np.polynomial.hermite_e.hermegauss(9)
    out = 0.
    for zi, wi in zip(z, w / w.sum()):
        d = ph + zi * np.sqrt(2 * share * S.IDLE / tphi)
        out += wi * (B.h2(th[2] + a * np.sin(d)).mean() + B.h2(th[3] + a * np.cos(d)).mean()) / 2
    return float(out)
