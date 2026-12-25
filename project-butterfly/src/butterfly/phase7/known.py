"""Readers next to a neighbour whose state was prepared by the experimenters (runs "zz" and "direct" of the same archive).

Copy 0 of every circuit is the calibration: it gives clock, shift and hence the predicted best circuit. Copy 1 is only used to measure how
often the reader answers 1 there with the neighbour in 0 (a) and in 1 (b)."""
from __future__ import annotations

import json

import numpy as np
from scipy.optimize import least_squares

from ..phase6 import chip as C
from . import theory as T


def load(run, chip):
    r = json.loads((C.ROOT / f"job_{run}_ibm_{chip}.json").read_text())
    z = np.load(C.ROOT / f"raw_{run}_ibm_{chip}.npz")
    tr, n = r.get("info", r)["triples"], {}
    for i, m in enumerate(r["meta"]):
        if m["arm"] in ("Z", "O1", "O2"):
            n[m["arm"], m["copy"], "XY".index(m["setting"]), m["tau_us"]] = C.bits(z, f"a_{i}", len(tr)).mean(0)
    t = np.array(sorted({k[3] for k in n}))
    arms = sorted({k[0] for k in n})
    P = {(a, c): np.array([[n[a, c, s, x] for x in t] for s in (0, 1)]) for a in arms for c in (0, 1)}     # setting, delay, reader
    return t * 1e-3, tr, P, r["shots"]


def model(x, t):
    """Clock (length, phase, detuning, decay, Gaussian decay) and the same with the neighbour starting in 1: shift f, contrast loss, lifetime."""
    u = x[0] * np.exp(-1j * (x[1] + 2 * np.pi * x[2] * t) - abs(x[3]) * t - (x[4] * t) ** 2)
    s = abs(x[6]) + 2j * np.pi * x[5]
    e = np.exp(-s * t)
    g = e + abs(x[6]) * (1 - e) / s
    return u, u * (x[7] * g + 1 - x[7])


def calibrate(t, pz, po):
    """pz, po: P(1) [setting, delay] with the neighbour in 0 and in 1 (copy 0)."""
    z, o = (1 - 2 * p[0] + 1j * (1 - 2 * p[1]) for p in (pz, po))
    g = np.arange(-60, 60.1, .5)
    d0 = g[np.argmax([abs((z * np.exp(2j * np.pi * a * t) * np.exp(-5 * t)).sum()) for a in g])]
    f0 = g[np.argmax([(o * z.conj() * np.exp(2j * np.pi * a * t)).sum().real for a in g])]

    def res(x):
        u, v = model(x, t)
        e = np.r_[u - z, v - o]
        return np.r_[e.real, e.imag, .02 * (x[6] - 5) / 5, .5 * (x[7] - .97)]
    return min((least_squares(res, [.9, np.pi / 2, d0 + a, 4., 3., f0 + b, 5., .97], bounds=([.3, -4, -90, 0, 0, -90, 0, .7], [1, 8, 90, 80, 40, 90, 60, 1])) for a in (-1, 1) for b in (-1, 1)), key=lambda r: r.cost).x


def edge(t, P, arm, j, shots):
    """Predicted strength of every circuit from copy 0; measured a, b from copy 1."""
    x = calibrate(t, P["Z", 0][:, :, j], P[arm, 0][:, :, j])
    u, v = model(x, t)
    a, b = (np.clip(.5 * (1 - np.stack([w.real, w.imag])), .012, .988) for w in (u, v))
    m = [(P[k, 1][:, :, j] * shots + .5) / (shots + 1) for k in ("Z", arm)]
    return {"shift": float(x[5]), "pred": T.strength(a, b), "a_pred": a, "b_pred": b, "a": m[0], "b": m[1]}


def edges(run, chip):
    t, tr, P, n = load(run, chip)
    out = []
    for arm, col in (("O1", 0), ("O2", 2)):
        if (arm, 0) in P:
            out += [{"reader": q[1], "hidden": q[col], **edge(t, P, arm, j, n)} for j, q in enumerate(tr)]
    return t, out, n


def prediction_check(E):
    """At each edge's best predicted circuit: predicted against measured a, b and strength."""
    k = [np.unravel_index(e["pred"].argmax(), e["pred"].shape) for e in E]
    g = lambda n: np.array([e[n][i] for e, i in zip(E, k)])
    return {"edges": len(E), "predicted_strength": g("pred"), "measured_strength": T.strength(g("a"), g("b")), "a_predicted": g("a_pred"), "a": g("a"), "b_predicted": g("b_pred"), "b": g("b"), "circuit": k}


def stars(t, E, d, p=(.01, .02), n=40, seed=0, same_wait=True):
    """SEMI-SYNTHETIC: d readers that really sit at different places are treated as neighbours of one hidden qubit. Each reader uses the better
    of its two settings at a common wait chosen from copy 0; its answers have the frequencies measured in copy 1.
    'uniform': all circuits equally often (settings common to all readers), once with Phase 6's unweighted covariances, once with the efficient score."""
    rng, out = np.random.default_rng(seed), []
    for _ in range(n):
        s = [E[i] for i in rng.choice(len(E), d, replace=False)]
        k = int(np.argmax(T.information(np.array([e["pred"].max(0) for e in s]).T)))
        q = [int(e["pred"][:, k].argmax()) for e in s]
        a, b = (np.array([e[m][i, k] for e, i in zip(s, q)]) for m in "ab")
        x = np.array([T.strength(e["a"], e["b"]) for e in s])
        D, V = np.array([e["b"] - e["a"] for e in s]), np.array([e["a"] * (1 - e["a"]) for e in s])
        pairs = [(i, j) for i in range(d) for j in range(i)]
        G2 = sum(((D[i] * D[j]) ** 2).mean() for i, j in pairs)
        old = G2 ** 2 / sum(((D[i] * D[j]) ** 2 * V[i] * V[j]).mean() for i, j in pairs)
        r = {"wait_us": float(t[k] * 1e3), "a": a.tolist(), "b": b.tolist(), "info_best": float(T.information(T.strength(a, b))), "info_uniform": float(T.information(np.moveaxis(x, 0, -1)).mean()), "info_phase6": float(old)}
        for u in p:
            r[f"shots_{u}"] = T.exact_shots(a, b, u, runs=600, seed=1)
            r[f"bound_{u}"] = T.shots_bound(a, b, u)
        out.append(r)
    return out
