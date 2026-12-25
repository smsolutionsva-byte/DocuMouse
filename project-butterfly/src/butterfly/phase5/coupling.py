"""Exact covariance of two qubits with a constant ZZ coupling and energy relaxation, plus shared phase noise to first order.

Qubit a's coherence precesses at +zeta/2 while its partner is in 0 and at -zeta/2 while it is in 1; the partner decays from 1 to 0 at rate
1/T1. The mean coherence is therefore multiplied by F_a = c0 + c1 with
    c1' = (-i zeta/2 - G) c1,   c0' = i zeta/2 c0 + G c1,   c0(0) = c1(0) = 1/2.
The two-qubit coherences |00><11| and |01><10| commute with ZZ and are not refilled by decay, so <AB> is the product of the signals
*without* coupling. With z = observed complex signal (cos + i sin part), the covariance is
    A(z_a / F_a) B(z_b / F_b) - A(z_a) B(z_b)."""
from __future__ import annotations

import numpy as np

from . import common as C
from . import measure as M
from . import shots as S

ZETA = np.arange(-3, 3.01, .1)               # kHz


def factor(zeta_khz, t1, t=S.IDLE):
    z, G = 2e-3 * np.pi * zeta_khz, 1 / t1
    k = 1j * z + G
    return np.exp(.5j * z * t) * (.5 + .5 * G * (1 - np.exp(-k * t)) / k) + .5 * np.exp((-.5j * z - G) * t)


def covariance(za, zb, zeta, t1a, t1b):
    """za, zb: (n, 33) complex; returns (n, 66) with X (imaginary part) first, then Y (real part)."""
    ua, ub = za / factor(zeta, t1b), zb / factor(zeta, t1a)
    return np.hstack([ua.imag * ub.imag - za.imag * zb.imag, ua.real * ub.real - za.real * zb.real])


def sums(ya, qa, tha, Ta, t1a, yb, qb, thb, Tb, t1b):
    """Per zeta: sums needed for weighted least squares on [ZZ covariance, shared phase, read-out]."""
    v = qa * (1 - qa) * qb * (1 - qb)
    r = (ya - qa) * (yb - qb)
    za, zb = ((q[:, 33:] - t[3]) + 1j * (q[:, :33] - t[2]) for q, t in ((qa, tha), (qb, thb)))
    K = C.phase_slope(qa, tha) * C.phase_slope(qb, thb) * 2 * np.tile(S.IDLE, 2) / np.sqrt(Ta * Tb)
    O = np.sqrt(v)
    fixed = [(K * K / v).sum(), (K * O / v).sum(), (O * O / v).sum(), (K * r / v).sum(), (O * r / v).sum(), (r * r / v).sum()]
    out = np.empty((len(ZETA), 4))
    for i, z in enumerate(ZETA):
        m = covariance(za, zb, z, t1a, t1b)
        out[i] = (m * r / v).sum(), (m * m / v).sum(), (m * K / v).sum(), (m * O / v).sum()
    return np.r_[fixed, out.ravel()]


def solve(x):
    """Best coupling (kHz, parabola through the grid minimum), shared share and read-out term there, and the drop in chi2 against zeta = 0."""
    a, m = x[:6], x[6:].reshape(-1, 4)
    A = np.array([[a[0], a[1]], [a[1], a[2]]])
    chi, sol = np.empty(len(ZETA)), []
    for i, (mr, mm, mk, mo) in enumerate(m):
        b = np.array([a[3] - mk, a[4] - mo])
        s = np.linalg.solve(A, b)
        sol.append(s)
        chi[i] = a[5] - 2 * mr + mm - b @ s
    i = int(np.clip(chi.argmin(), 1, len(ZETA) - 2))
    p = np.polyfit(ZETA[i - 1:i + 2], chi[i - 1:i + 2], 2)
    z = float(np.clip(-p[1] / (2 * p[0]), ZETA[i - 1], ZETA[i + 1])) if p[0] > 0 else float(ZETA[i])
    g = [float(np.interp(z, ZETA, [s[k] for s in sol])) for k in (0, 1)]
    neg, pos = ZETA < -.05, ZETA > .05
    return {"zeta_kHz": z, "shared": g[0], "readout": g[1], "chi2_drop": float(chi[len(ZETA) // 2] - chi.min()),
            "sign_evidence_chi2": float(chi[neg].min() - chi[pos].min())}


def simulate(zeta, g, n, tha, thb, Ta, Tb, t1a, t1b, rng):
    """SYNTHETIC two-qubit data with a planted coupling (exact) and shared share g. Returns the arguments of `sums`."""
    f = rng.uniform(-20, 20, (2, n))
    q, z = [], []
    for i, th in enumerate((tha, thb)):
        e = .5 * th[1] * np.exp(-(S.IDLE / np.exp(th[0])) ** th[5])
        z.append(e * np.exp(1j * (2e-3 * np.pi * f[i][:, None] * S.IDLE + th[4])))
        q.append(np.hstack([th[2] + z[-1].imag, th[3] + z[-1].real]))
    K = C.phase_slope(q[0], tha) * C.phase_slope(q[1], thb) * 2 * np.tile(S.IDLE, 2) / np.sqrt(Ta * Tb)
    cov = covariance(*z, zeta, t1a, t1b) + g * K
    p11 = q[0] * q[1] + cov
    u = rng.random(p11.shape)
    ya = u < q[0]
    yb = np.where(ya, u < p11, u < q[0] + q[1] - p11)
    return ya.astype(float), q[0], tha, Ta, t1a, yb.astype(float), q[1], thb, Tb, t1b


def session(job):
    s, c, cal, rep = job
    w = slice(c["burn"], -c["burn"])
    a = {}
    for q in (0, 2, 4):
        if rep:
            z = np.load(M.store(q, s).with_name(f"rep_q{q}_s{s:02d}.npz"))
            y, p = z["y"][w].astype(float), np.clip(z["cross"][w] / 65535., S.CLIP, 1 - S.CLIP)
        else:
            y, z = M.read(q, s, c)
            y, p = y[w].astype(float), z["cross"][w]
        a[q] = (y, p, cal["theta"][str(q)], cal["Tphi_us"][str(q)], cal["T1_us"][str(q)])
    return {f"{i}-{j}": sums(*a[i], *a[j]) for i, j in ((0, 2), (0, 4), (2, 4))}
