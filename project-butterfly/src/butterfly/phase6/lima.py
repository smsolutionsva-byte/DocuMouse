"""Attacks on the hidden-neighbour explanation for ibmq_lima (qubits 0 and 2), using the Phase 5 forecasts and code unchanged.

Window 4 (sweeps 5000-10000 of every session) was never used for any two-qubit analysis before Phase 6.
Sign convention here is the one of phase5/neighbour.basis: positive = the direction the data prefer = the excited neighbour LOWERS the
measured qubits (paper's Eq. 3 and textbook circuit). The Hamiltonian predicts negative values."""
from __future__ import annotations


import numpy as np

from ..phase5 import neighbour as N
from ..phase5 import pairs as P
from ..phase5 import run as R5
from ..runinfo import ROOT

P.WINDOWS.setdefault("4", (5000, 10000))
CACHE = ROOT / "data/processed/phase6"
LIVES = (1, 2, 4, 7, 12, 20, 35, 60, 83.06, 120, 200, 400, 1000)


def forecast(job):
    P.forecast(job)


def sums(win):
    """Normal equations of pair 0-2 per session, cached."""
    f = CACHE / f"lima_pairs_{win}.npy"
    if not f.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        c = R5.config()
        np.save(f, np.array([x[0][0] for x in R5.pool(P.patterns, [(s, c, R5._cal(), win) for s in R5.sessions(c)])]))
    return np.load(f)


def best(T, X, positive):
    """Least squares of the patterns X (parameters x 4 x 33); the first `positive` strengths must not be negative."""
    M, v = np.einsum("pit,ijt,qjt->pq", X, T[:16].reshape(4, 4, 33), X), (X * T[16:]).sum((1, 2))
    out = (-np.inf, None)
    for m in range(2 ** positive):
        k = [i for i in range(len(X)) if i >= positive or m >> i & 1]
        s = np.linalg.lstsq(M[np.ix_(k, k)], v[k], rcond=1e-10)[0]
        if (s[:sum(i < positive for i in k)] >= 0).all() and s @ v[k] > out[0]:
            out = (float(s @ v[k]), np.eye(len(X))[:, k] @ s)
    return out


def objects(a, b, life):
    """free: any excitation at the start of a shot. never reset: the object starts with its equilibrium excitation u * life. always reset: starts in 0."""
    X = N.basis(a, b, life)
    return {"free": (X, 2), "never reset": (np.array([life * X[0] + X[1], X[2]]), 1), "always reset": (X[1:], 1)}


def _life(job):
    T, life, g = job
    out = {}
    for n in ("free", "never reset", "always reset"):
        r = max((best(T, *objects(a, b, life)[n])[0], a, b) for a in g for b in g)
        for h in (4., 2., 1.):
            r = max((best(T, *objects(r[1] + i * h, r[2] + j * h, life)[n])[0], r[1] + i * h, r[2] + j * h) for i in (-1, 0, 1) for j in (-1, 0, 1))
        out[n] = {"chi2": r[0], "shift_kHz": r[1:], "strengths": best(T, *objects(*r[1:], life)[n])[1].tolist()}
    return life, out


def reset_test(T, pool):
    r = pool(_life, [(T, l, np.arange(-196, 197, 14.)) for l in LIVES])
    top = {n: max(({"lifetime_us": l, **o[n]} for l, o in r), key=lambda x: x["chi2"]) for n in ("free", "never reset", "always reset")}
    return {"best": top, "never_reset_worse_by": top["free"]["chi2"] - top["never reset"]["chi2"], "always_reset_worse_by": top["free"]["chi2"] - top["always reset"]["chi2"],
            "by_lifetime": {str(l): {n: o[n]["chi2"] for n in o} for l, o in r},
            "never_reset_at_T1_of_qubit_1": {k: v for l, o in r if l == 83.06 for k, v in o["never reset"].items()}}


def attack(win, pool):
    """L1-L3 on one window or several pooled."""
    c, S = R5.config(), np.sum([sums(w) for w in win], 0)
    T, life, pub = S.sum(0), N.LIMA["T1_us_of_1"], N.published()
    g = np.arange(-200, 201, 4.)
    M = np.concatenate(pool(N._scan, [(T, life, x, g) for x in np.array_split(g, 8)]))
    i, j = np.unravel_index(M.argmax(), M.shape)
    f = N.peak(T, life, (g[i], g[j]))
    B = np.array(sum(pool(N._boot, [(S, life, f, [6, k], 40, 5) for k in range(4)]), []))
    neg = M[np.ix_(g < 0, g < 0)]
    q = c["frozen_link_0_2"]["joint scrambling + shared phase noise"]
    q = {str(k): v for k, v in enumerate(q)} if isinstance(q, list) else q
    fz = c["frozen_neighbour"]
    frozen = P.explained(np.tensordot([fz["p0"], fz["u"], fz["const"]], N.basis(*pub, life), 1), T)
    rival = P.explained(P.MODELS["joint scrambling + shared phase noise"][0](list(q.values())), T)
    return {"windows": list(win), "map_peak_kHz": [float(g[i]), float(g[j])], "shift_kHz": list(map(float, f)), "shift_se": B.std(0, ddof=1).tolist(), "published_kHz": list(pub),
            "chi2_observed_direction_best": float(M[np.ix_(g > 0, g > 0)].max()), "chi2_predicted_direction_best": float(neg.max()),
            "chi2_observed_direction_published_size": N.strengths(T, *pub, life)[0], "chi2_predicted_direction_published_size": N.strengths(T, -pub[0], -pub[1], life)[0],
            "chi2_level_2_of_qubit_1": {s: N.strengths(T, k * 184., -k * 136., life)[0] for s, k in (("+184/-136", 1), ("-184/+136", -1))},
            "chi2_opposite_directions_best": float(max(M[np.ix_(g > 0, g < 0)].max(), M[np.ix_(g < 0, g > 0)].max())), "chi2_constant_only": N.strengths(T, 1e-6, 1e-6, life)[0],
            "chi2_frozen_neighbour": frozen, "chi2_frozen_scrambling": rival, "reset": reset_test(T, pool)}


def duel(pool, n=4000):
    """After L3 (exploratory): the qubit (published sizes and lifetime) against the best never-reset object, all four windows, bootstrap over blocks of five sessions.
    Parameters are fixed at their pooled best values, so the difference is a sum over sessions."""
    S = {w: sums(w) for w in "1234"}
    T = sum(x.sum(0) for x in S.values())
    r = pool(_life, [(T, l, np.arange(-196, 197, 14.)) for l in (6, 8, 10, 12, 14, 17, 20, 25)])
    l, o = max(r, key=lambda x: x[1]["never reset"]["chi2"])
    o = o["never reset"]
    pub, life = N.published(), N.LIMA["T1_us_of_1"]
    m = {"qubit 1": np.tensordot(N.strengths(T, *pub, life)[1], N.basis(*pub, life), 1),
         "never reset": np.tensordot(o["strengths"], objects(*o["shift_kHz"], l)["never reset"][0], 1)}
    out = {"never_reset": {"lifetime_us": l, **o}, "qubit_1_chi2": P.explained(m["qubit 1"], T)}
    rng = np.random.default_rng(6)
    for w in ("1", "2", "3", "4", "1234"):
        s = sum(S[x] for x in w)
        d = np.array([P.explained(m["qubit 1"], s[i:i + 5].sum(0)) - P.explained(m["never reset"], s[i:i + 5].sum(0)) for i in range(0, len(s), 5)])
        b = d[rng.integers(len(d), size=(n, len(d)))].sum(1)
        out["window " + w] = {"qubit_minus_never_reset": float(d.sum()), "low95": float(np.quantile(b, .025)), "high95": float(np.quantile(b, .975))}
    return out
