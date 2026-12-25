"""An unmeasured qubit seen only through the qubits it touches.

If a neighbour is excited, a measured qubit next to it runs at a frequency shifted by their ZZ coupling. If the *same* neighbour touches two
measured qubits, both shift together, in the same shot. The neighbour is excited with probability p0 when the shot starts, is excited
during the shot at rate u, and decays with lifetime T. To first order in p0 and u the covariance of the two measured qubits is
    p0 * pattern_start(fa, fb, T) + u * pattern_during(fa, fb, T) + const,
where fa, fb are the two shifts and const allows for errors that do not depend on idle time. For every pair (fa, fb) on a grid the three
strengths follow from linear least squares, so the map needs no starting guess.

Published values for ibmq_lima come from IBM's snapshot in qiskit-ibm-runtime (2021-03-15). The dataset's authors name the device
(arXiv:2505.23622), and the snapshot's frequencies agree with the dataset's metadata.json within 0.3 MHz. Frequencies of 0 and 2 below are
the dataset's; qubit 1 and the couplings are the snapshot's."""
from __future__ import annotations

import numpy as np

from . import pairs as P
from . import shots as S

t = S.IDLE
LIMA = {"frequency_GHz": {0: 5.0297396, 1: 32.222195539816184 / (2 * np.pi), 2: 5.2473605}, "anharmonicity_GHz": {0: -.33574, 1: -.3183, 2: -.33360},
        "J_rad_per_ns": {"01": .011088625669671271, "12": .011792549393436342}, "T1_us_of_1": 83.06}


def zz(J, wa, wb, aa, ab, n=5):
    """Static ZZ shift (kHz) of two coupled transmons, from exact diagonalisation with n levels each. Frequencies in GHz, J in rad/ns."""
    a = np.diag(np.sqrt(np.arange(1, n)), 1)
    I, N = np.eye(n), a.T @ a
    H = np.kron(wa * N + aa / 2 * N @ (N - I), I) + np.kron(I, wb * N + ab / 2 * N @ (N - I)) + J / (2 * np.pi) * (np.kron(a, a.T) + np.kron(a.T, a))
    e, V = np.linalg.eigh(H)
    f = lambda i, j: e[np.abs(V[i * n + j]).argmax()]
    return float(1e6 * (f(1, 1) - f(1, 0) - f(0, 1) + f(0, 0)))


def published():
    w, a, J = LIMA["frequency_GHz"], LIMA["anharmonicity_GHz"], LIMA["J_rad_per_ns"]
    return zz(J["01"], w[0], w[1], a[0], a[1]), zz(J["12"], w[2], w[1], a[2], a[1])


def _first(w, G):
    x = 1j * w - G
    return np.exp(x * t) + G * (1 - np.exp(x * t)) / -x - 1


def _during(w, G):
    x = 1j * w - G
    k = G / -x
    return (1 - k) * (np.exp(x * t) - 1) / x + (k - 1) * t


def basis(fa, fb, life):
    """Three patterns (signal*signal, slope*slope, slope*signal, signal*slope) x idle time. The minus sign was set after windows 1
    and 2 had been seen, so that the data's preferred shifts are positive. It is NOT derived: with the paper's Eq. (3), and with the textbook
    circuit, fa, fb > 0 here means that the excited neighbour LOWERS the measured frequency. See sign_check and REPORT_PHASE5.md."""
    a, b, G = -2e-3 * np.pi * fa, -2e-3 * np.pi * fb, 1 / life
    out = []
    for h in (_first, _during):
        p, n = h(a + b, G) - h(a, G) - h(b, G), h(a - b, G) - h(a, G) - np.conj(h(b, G))
        out.append([(n.real + p.real) / 2, (n.real - p.real) / 2, (p.imag + n.imag) / 2, (p.imag - n.imag) / 2])
    c = np.zeros((4, 33))
    c[0, 1:] = 1
    return np.array([*out, c])


def strengths(T, fa, fb, life):
    """Best (p0, u, const) with p0, u >= 0, and the chi-square they explain."""
    X = basis(fa, fb, life)
    M = np.einsum("pit,ijt,qjt->pq", X, T[:16].reshape(4, 4, 33), X)
    v = (X * T[16:]).sum((1, 2))
    best = (-np.inf, None)
    for keep in ([0, 1, 2], [1, 2], [0, 2], [2]):
        s = np.linalg.lstsq(M[np.ix_(keep, keep)], v[keep], rcond=1e-10)[0]
        if (s[:-1] >= 0).all() and s @ v[keep] > best[0]:
            best = (float(s @ v[keep]), np.eye(3)[:, keep] @ s)
        if len(keep) == 3 and best[1] is not None:
            break
    return best


def scan(T, life, grid):
    return np.array([[strengths(T, a, b, life)[0] for b in grid] for a in grid])


def peak(T, life, start, half=8):
    """Local maximum near `start` by a parabola on a 1 kHz grid; used for bootstrap errors once the full map has found the peak."""
    g = np.arange(-half, half + 1.)
    R = np.array([[strengths(T, start[0] + a, start[1] + b, life)[0] for b in g] for a in g])
    i, j = np.unravel_index(R.argmax(), R.shape)
    i, j = int(np.clip(i, 1, len(g) - 2)), int(np.clip(j, 1, len(g) - 2))
    y, X = R[i - 1:i + 2, j - 1:j + 2].ravel(), []
    for a in (-1, 0, 1):
        X += [[1, a, b, a * a, b * b, a * b] for b in (-1, 0, 1)]
    c = np.linalg.lstsq(np.array(X, float), y, rcond=None)[0]
    d = np.linalg.solve([[2 * c[3], c[5]], [c[5], 2 * c[4]]], -c[1:3])
    return start[0] + g[i] + np.clip(d[0], -1, 1), start[1] + g[j] + np.clip(d[1], -1, 1)


def _scan(job):
    T, life, rows, grid = job
    return [[strengths(T, a, b, life)[0] for b in grid] for a in rows]


def _boot(job):
    T, life, start, seed, n, block = job
    b = [T[i:i + block].sum(0) for i in range(0, len(T), block)]
    rng = np.random.default_rng(seed)
    return [peak(np.sum([b[j] for j in rng.integers(len(b), size=len(b))], 0), life, start) for _ in range(n)]


def analyse(c, cal, win, pool, ses):
    """The full map for one window (or a list of windows pooled), bootstrap errors, and the frozen prediction."""
    r = [np.array([x[0] for x in pool(P.patterns, [(s, c, cal, w) for s in ses])]) for w in win]
    r = np.sum(r, 0)
    life, pub = LIMA["T1_us_of_1"], published()
    out = {"windows": list(win), "published_shift_kHz": list(pub), "lifetime_us": life}
    grid = np.arange(-200, 201, 4.)
    for k, (i, j) in enumerate(P.PAIRS):
        T = r[:, k].sum(0)
        R = np.concatenate(pool(_scan, [(T, life, x, grid) for x in np.array_split(grid, 8)]))
        a, b = np.unravel_index(R.argmax(), R.shape)
        far = (np.abs(grid[:, None] - grid[a]) > 8) | (np.abs(grid[None] - grid[b]) > 8)
        const = strengths(T, 1e-6, 1e-6, life)[0]
        o = {"map_peak_kHz": [float(grid[a]), float(grid[b])], "chi2_at_peak": float(R[a, b]), "chi2_best_elsewhere": float(R[far].max()), "chi2_constant_only": const}
        if (i, j) == (0, 2):
            f = peak(T, life, (grid[a], grid[b]))
            B = np.array(sum(pool(_boot, [(r[:, k], life, f, [c["seed"], n], 50, 5) for n in range(4)]), []))
            chi, s = strengths(T, *pub, life)
            fz = c["frozen_neighbour"]
            m = np.tensordot([fz["p0"], fz["u"], fz["const"]], basis(*pub, life), 1)
            o |= {"shift_kHz": list(map(float, f)), "shift_se": B.std(0, ddof=1).tolist(), "chi2_at_published": chi, "at_published": dict(zip(("p0", "u_per_us", "const"), map(float, s))),
                  "excited_share_in_equilibrium": float(s[1] / (s[1] + 1 / life)), "chi2_frozen_prediction": P.explained(m, T),
                  "chi2_other_lifetimes": {str(l): float(max(strengths(T, x, y, l)[0] for x in np.arange(20, 141, 4.) for y in np.arange(20, 141, 4.))) for l in (5, 20, 83, 300)},
                  "map": R.round(1).tolist(), "grid": grid.tolist(), "model_curve": np.tensordot(s, basis(*pub, life), 1).round(6).tolist(), "data_curve": P.curve(T, 2)}
        out[f"{i}-{j}"] = o
    return out


def simulate(job):
    """SYNTHETIC: two measured qubits, one hidden neighbour with planted shifts. Oracle forecasts of the mean. Returns pattern sums."""
    fa, fb, p0, u, life, n, tha, thb, seed = job
    rng = np.random.default_rng(seed)
    q, sig, slo, y = [], [], [], []
    ex = rng.random((n, 66)) < p0                                    # state of the neighbour, followed in steps of 1/8 of an idle interval
    tt, d = np.tile(t, 2), t[1] / 8
    on = np.zeros((n, 66))
    for k in range(32 * 8):
        go = tt > k * d + 1e-9
        r = rng.random((n, 66))
        on += (ex & go) * d
        ex = np.where(ex, r >= d / life, r < u * d)
    for th, f in ((tha, fa), (thb, fb)):
        w = 2e-3 * np.pi * rng.uniform(-20, 20, (n, 1)) * tt + th[4]
        e = .5 * th[1] * np.exp(-(tt / np.exp(th[0])) ** th[5])
        kick = -2e-3 * np.pi * f * on
        F = np.exp(1j * kick).mean(0)
        X = np.arange(66) < 33
        comp = lambda z: np.where(X, z.imag, z.real)
        off = np.where(X, th[2], th[3])
        p = off + comp(e * np.exp(1j * (w + kick)))
        m = e * np.exp(1j * w) * F
        q.append(np.clip(off + comp(m), S.CLIP, 1 - S.CLIP))
        sig.append(comp(m))
        slo.append(np.where(X, m.real, -m.imag))
        y.append(rng.random((n, 66)) < p)
    v, r = q[0] * (1 - q[0]) * q[1] * (1 - q[1]), (y[0] - q[0]) * (y[1] - q[1])
    X = [sig[0] * sig[1], slo[0] * slo[1], slo[0] * sig[1], sig[0] * slo[1]]
    g = lambda w: w.sum(0)[:33] + w.sum(0)[33:]
    return np.array([g(x * z / v) for x in X for z in X] + [g(x * r / v) for x in X])


def validate(c, cal, pool):
    out = {"label": "SYNTHETIC"}
    grid = np.arange(-200, 201, 4.)
    for n, (fa, fb, p0, u) in {"planted 43/49": (43, 49, .0015, .0003), "planted 90/-30": (90, -30, .0015, .0003), "no neighbour": (0, 0, 0., 0.)}.items():
        T = np.sum(pool(simulate, [(fa, fb, p0, u, 83., 15000, cal["theta"]["0"], cal["theta"]["2"], [c["seed"], s, int(abs(fa))]) for s in range(28)]), 0)
        R = np.concatenate(pool(_scan, [(T, 83., x, grid) for x in np.array_split(grid, 8)]))
        a, b = np.unravel_index(R.argmax(), R.shape)
        out[n] = {"map_peak_kHz": [float(grid[a]), float(grid[b])], "chi2_at_peak": float(R[a, b]), "chi2_constant_only": strengths(T, 1e-6, 1e-6, 83.)[0],
                  "strengths_at_peak": strengths(T, grid[a], grid[b], 83.)[1].tolist()}
    return out


def checks(c, cal, pool, ses):
    """After F3: is the order of the two shifts determined, does shared phase noise survive next to the neighbour, and is the method unbiased?"""
    T = np.sum([x[0][0] for w in "123" for x in pool(P.patterns, [(s, c, cal, w) for s in ses])], 0)
    life, pub = LIMA["T1_us_of_1"], published()
    ph = np.zeros((1, 4, 33))
    k = np.sqrt(cal["Tphi_us"]["0"] * cal["Tphi_us"]["2"])
    ph[0, 1] = 2 * t / k                                                       # shared share of the dephasing, as in T4
    A = T[:16].reshape(4, 4, 33)
    out = {}
    for n, X in (("shared phase noise alone", ph), ("neighbour and shared phase noise", np.concatenate([basis(*pub, life), ph]))):
        M, v = np.einsum("pit,ijt,qjt->pq", X, A, X), (X * T[16:]).sum((1, 2))
        s, C = np.linalg.solve(M, v), np.linalg.inv(M)
        out[n] = {"chi2": float(s @ v), "shared_share": float(s[-1]), "se": float(C[-1, -1] ** .5)}
    out["chi2_published"], out["chi2_published_swapped"], out["chi2_published_sign_reversed"] = (strengths(T, a, b, life)[0] for a, b in (pub, pub[::-1], (-pub[0], -pub[1])))
    r = []
    for seed in range(100, 108):
        S1 = np.sum(pool(simulate, [(*pub, .0014, .00033, life, 15000, cal["theta"]["0"], cal["theta"]["2"], [seed, s]) for s in range(28)]), 0)
        r.append(list(map(float, peak(S1, life, (43, 49), 12))))
    out["SYNTHETIC_recovery"] = {"planted": list(pub), "sweeps_per_run": 420000, "found": r, "mean": np.mean(r, 0).tolist(), "sd": np.std(r, 0, ddof=1).tolist()}
    return out


def sign_check(c, cal, pool, ses):
    """Can any lifetime rescue the predicted sign? In this module's convention, positive shifts are the ones the data prefer; negative ones
    raise the qubit frequency when the paper's Eq. (3) is taken literally, and that is what the published couplings predict."""
    T = np.sum([x[0][0] for w in "123" for x in pool(P.patterns, [(s, c, cal, w) for s in ses])], 0)
    pub, g, out = published(), np.arange(4, 201, 4.), {}
    for l in (3, 10, 30, 83, 300, 1000):
        r = {"observed_sign_at_published_size": strengths(T, *pub, l)[0], "predicted_sign_at_published_size": strengths(T, -pub[0], -pub[1], l)[0]}
        for n, k in (("observed_sign", 1), ("predicted_sign", -1)):
            R = np.concatenate(pool(_scan, [(T, l, x, k * g) for x in np.array_split(k * g, 4)]))
            i, j = np.unravel_index(R.argmax(), R.shape)
            r[n + "_best"] = {"chi2": float(R[i, j]), "size_kHz": [float(g[i]), float(g[j])]}
        out[str(l)] = r
    return out
