"""How are two qubits linked within one shot? Exploratory on windows 1 and 2, then one frozen test (F2) on window 3.

The covariance of the two residuals is split, at every idle time, into four patterns: signal x signal, slope x slope and the two mixed
products. Each explanation predicts how these depend on idle time t:
  shared phase noise    slope x slope, growing like t
  constant ZZ coupling  signal x signal, growing like t^2 (exact version with energy loss in coupling.py)
  hidden neighbour      an unmeasured qubit that is excited in a share p of the shots shifts both frequencies: oscillations in all four
  joint scrambling      in a share P of the shots both qubits lose their phase within a time tau: signal x signal, levelling off"""
from __future__ import annotations

import numpy as np
from scipy.ndimage import uniform_filter1d
from scipy.optimize import minimize

from . import common as C
from . import coupling as Z
from . import measure as M
from . import shots as S

PAIRS = ((0, 2), (0, 4), (2, 4))
WINDOWS = {"1": (0, 5000), "2": (10000, 15000), "3": (15000, 20000)}
LAGS = [-66, -6, -3, -2, -1, 0, 1, 2, 3, 6, 66]
t = S.IDLE


def path(q, s, win):
    return M.store(q, s).with_name(f"rep_q{q}_s{s:02d}.npz" if win == "2" else f"win{win}_q{q}_s{s:02d}.npz")


def forecast(job):
    q, s, c, th, win = job
    if not path(q, s, win).exists():
        a, b = WINDOWS[win]
        y = S.load(q, s, b)[a:]
        np.savez_compressed(path(q, s, win), y=y, cross=np.round(S.crossfit(S.Tracker(np.array(th), c["tracker"]), y, c["folds"]) * 65535).astype(np.uint16))


def read(q, s, c, win):
    if win == "1":
        y, z = M.read(q, s, c)
        p = z["cross"]
    else:
        z = np.load(path(q, s, win))
        y, p = z["y"], np.clip(z["cross"] / 65535., S.CLIP, 1 - S.CLIP)
    w = slice(c["burn"], -c["burn"])
    return y[w].astype(float), p[w]


def patterns(job):
    """Normal equations per idle time (16 products of regressors, 4 with the residual product), and the lag curve in shots."""
    s, c, cal, win = job
    a = {}
    for q in (0, 2, 4):
        y, p = read(q, s, c, win)
        th = cal["theta"][str(q)]
        a[q] = (y - p, p * (1 - p), p - np.repeat([th[2], th[3]], 33), C.phase_slope(p, th))
    out, lag = np.zeros((3, 20, 33)), np.zeros((3, len(LAGS), 5))
    f = lambda w: w.sum(0)[:33] + w.sum(0)[33:]
    late = np.tile(np.repeat(np.arange(33), 2) > 3, len(a[0][0]))
    for k, (i, j) in enumerate(PAIRS):
        A, B = a[i], a[j]
        v, r = A[1] * B[1], A[0] * B[0]
        X = [A[2] * B[2], A[3] * B[3], A[3] * B[2], A[2] * B[3]]
        out[k] = [f(x * z / v) for x in X for z in X] + [f(x * r / v) for x in X]
        FA, FB = ([x[:, S.ORDER].ravel() for x in w] for w in (A, B))
        for n, l in enumerate(LAGS):
            G = [np.roll(x, -l) for x in FB]
            m = late & np.roll(late, -l)
            v, r, x, z = (FA[1] * G[1])[m], (FA[0] * G[0])[m], (FA[2] * G[2])[m], (FA[3] * G[3])[m]
            lag[k, n] = (x * x / v).sum(), (x * z / v).sum(), (z * z / v).sum(), (x * r / v).sum(), (z * r / v).sum()
    return out, lag


def hidden(p, fa, fb, G):
    """Unmeasured neighbour, excited with probability p at the start, shifting the two qubits by fa and fb kHz until it decays at rate G."""
    g = lambda w: np.exp((1j * w - G) * t) + G * (1 - np.exp((1j * w - G) * t)) / (G - 1j * w)
    a, b, E = 2e-3 * np.pi * fa, 2e-3 * np.pi * fb, lambda w: 1 - p + p * g(w)
    P, N = E(a + b) / (E(a) * E(b)) - 1, E(a - b) / (E(a) * np.conj(E(b))) - 1
    return np.array([(N.real + P.real) / 2, (N.real - P.real) / 2, (P.imag + N.imag) / 2, (P.imag - N.imag) / 2])


O = np.zeros(33)
MODELS = {"shared phase noise": (lambda x: np.array([O, x[0] * t / 30, O, O]), [[.005]]),
          "constant coupling": (lambda x: np.array([x[0] * (t / 30) ** 2, O, O, O]), [[.01]]),
          "hidden neighbour": (lambda x: hidden(np.clip(x[0], 0, .3), x[1], x[2], abs(x[3]) + 1e-9), [[.004, 39, 39, .01], [.004, 39, -39, .01], [.004, 60, 60, .03], [.01, 20, 20, .03]]),
          "joint scrambling": (lambda x: np.array([x[0] * (1 - np.exp(-t / abs(x[1]))), O, O, O]), [[.02, 10.]]),
          "joint scrambling + shared phase noise": (lambda x: np.array([x[0] * (1 - np.exp(-t / abs(x[1]))), x[2] * t / 30, O, O]), [[.02, 10., .003]])}


def explained(m, T):
    """Chi-square removed by a fixed prediction m (4 patterns x 33 idle times); negative if it is worse than no link at all."""
    A, b = T[:16].reshape(4, 4, 33), T[16:]
    return float(2 * (m * b).sum() - np.einsum("it,ijt,jt->", m, A, m))


def fit(T):
    out = {}
    for n, (f, starts) in MODELS.items():
        r = min((minimize(lambda x: -explained(f(x), T), x0, method="Nelder-Mead", options={"maxiter": 6000, "xatol": 1e-6, "fatol": 1e-5}) for x0 in starts), key=lambda r: r.fun)
        out[n] = {"parameters": r.x.tolist(), "chi2_explained": -float(r.fun)}
    return out


def curve(T, bins=3):
    """Free strength of each pattern in bins of idle times, with standard errors."""
    out = []
    for i in range(1, 33, bins):
        z = T[:, i:i + bins].sum(1)
        A = z[:16].reshape(4, 4)
        out.append({"idle_us": float(t[i:i + bins].mean()), "strength": np.linalg.solve(A, z[16:]).tolist(), "se": np.sqrt(np.diag(np.linalg.inv(A))).tolist()})
    return out


def lag_curve(L):
    out = {}
    for l, z in zip(LAGS, L):
        A = np.array([[z[0], z[1]], [z[1], z[2]]])
        out[str(l)] = {"signal": float(np.linalg.solve(A, z[3:])[0]), "se": float(np.linalg.inv(A)[0, 0] ** .5)}
    return out


def collect(c, cal, win, pool, ses):
    pool(forecast, [(q, s, c, cal["theta"][str(q)], win) for q in (0, 2, 4) for s in ses] if win != "1" else [])
    r = pool(patterns, [(s, c, cal, win) for s in ses])
    return sum(x[0] for x in r), sum(x[1] for x in r)


def energy(job):
    """Correlation of the two qubits' Z outcomes in the same shot and in neighbouring sweeps, after removing slow drifts."""
    s, _ = job
    e = {}
    for q in (0, 2, 4):
        y = S.load(q, s, None, (2,)).astype(float)
        e[q] = y - uniform_filter1d(y, 2001, axis=0)
    out = []
    for i, j in PAIRS:
        sd = np.sqrt(e[i].var(0) * e[j].var(0))
        out.append([((e[i] * e[j]).mean(0) / sd).mean(), ((e[i][1:] * e[j][:-1]).mean(0) / sd).mean()])
    return out


def explore(c, cal, pool, ses, boot):
    """Windows 1 and 2: every explanation is fitted to window 1 and then scored, unchanged, on window 2."""
    T = {w: collect(c, cal, w, pool, ses) for w in "12"}
    out = {}
    e = np.array(pool(energy, [(s, c) for s in ses]))
    x = {w: pool(Z.session, [(s, c, cal, w == "2") for s in ses]) for w in "12"}
    for k, (i, j) in enumerate(PAIRS):
        n = f"{i}-{j}"
        F = fit(T["1"][0][k])
        for m in F:
            F[m]["chi2_explained_window2"] = explained(MODELS[m][0](F[m]["parameters"]), T["2"][0][k])
        out[n] = {"models": F, "curve_window1": curve(T["1"][0][k]), "curve_window2": curve(T["2"][0][k]), "lags_window2": lag_curve(T["2"][1][k]),
                  "exact_coupling": {w: Z.solve(np.sum([d[n] for d in x[w]], 0)) for w in "12"},
                  "energy_correlation": {"same_shot": boot(e[:, k, 0], c), "next_sweep": boot(e[:, k, 1], c)}}
    return out


def frozen(c, cal, pool, ses):
    """F2: the parameters in the configuration, on window 3, without refitting."""
    T = collect(c, cal, "3", pool, ses)
    out = {}
    for k, (i, j) in enumerate(PAIRS):
        A = T[0][k]
        o = {"chi2_explained_by_frozen_model": {m: explained(MODELS[m][0](x), A) for m, x in c["frozen_link_0_2"].items()}, "curve_window3": curve(A), "lags_window3": lag_curve(T[1][k])}
        g = MODELS["joint scrambling"][0](c["frozen_link_0_2"]["joint scrambling"])
        N, b = A[:16].reshape(4, 4, 33), A[16:]
        d = np.einsum("it,ijt,jt->", g, N, g)
        o["scale_of_frozen_scrambling"] = {"estimate": float((g * b).sum() / d), "se": float(d ** -.5)}
        out[f"{i}-{j}"] = o
    return out
