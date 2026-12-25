"""Excitation of a qubit that is READ and also WATCHED by a clock next to it, in the same shot.

A reading of 1 can be a wrong reading or a real excitation. Only a real one shifts the clock. The covariance of the two, compared with the known shift, counts
the real ones; it does not need the reading error, and it is immune to joint loss of clocks because only one clock takes part."""
from __future__ import annotations

import json

import numpy as np

from ..phase6 import chip as C6
from ..phase6 import run as R6
from ..phase7 import known as W


def load(chip, run):
    r = json.loads((C6.ROOT / f"job_{run}_ibm_{chip}.json").read_text())
    z = np.load(C6.ROOT / f"raw_{run}_ibm_{chip}.npz")
    T = r.get("info", r)["triples"]
    return T, [(m["tau_us"] * 1e-3, "XY".index(m["setting"]), *[C6.bits(z, f"{n}_{i}", len(T)).astype(float) for n in ("a", "b1", "b2")])
               for i, m in enumerate(r["meta"]) if m["arm"] == "Z"]


def templates(t, w, T1):
    """Covariance of 'excited at the end' with the turned clock, per unit start probability and per unit heating rate (1/ms)."""
    s = 1 / T1 + 2j * np.pi * w
    return np.exp(-s * t) - np.exp(-t / T1), (1 - np.exp(-s * t)) / s - (1 - np.exp(-t / T1)) * T1


def shifts(chip, run):
    if run == "revival_map":
        D, f = R6.edges(chip)
        return {(D["A"][i], b): v for (i, b), v in f.items()}
    return {(e["reader"], e["hidden"]): e["shift"] for e in W.edges(run, chip)[1]}


def witness(chip, run, shift=None, tmax=.1, partner=0):
    """Per edge: start excitation, its error, heating rate, share of 1-readings. partner=k reads the clock of a triple k places away (control)."""
    T, X = load(chip, run)
    f = shift or shifts(chip, "revival_map")
    prop = json.loads((C6.ROOT / f"props_{run}_ibm_{chip}.json").read_text())["qubits"]
    T1 = [{d["name"]: d["value"] for d in x}.get("T1", 150.) * 1e-3 for x in prop]
    ts = np.array(sorted({x[0] for x in X}))
    out = []
    for j, (b1, a, b2) in enumerate(T):
        g = (j + partner) % len(T)
        m = np.array([[1 - 2 * np.mean([x[2][:, g].mean() for x in X if x[0] == t and x[1] == q]) for q in (0, 1)] for t in ts])
        u = C6.clock(ts, m[:, 0] + 1j * m[:, 1])[0]
        for b, col in ((b1, 3), (b2, 4)):
            w = f.get((a, b))
            if w is None:
                continue
            G, y, V, one = [], [], [], []
            for x in X:
                if x[0] > tmax:
                    continue
                h, z, k = x[col][:, j], x[2][:, g], int(np.flatnonzero(ts == x[0])[0])
                G.append([-.5 * ((u[k] * v).real if x[1] == 0 else (u[k] * v).imag) for v in templates(x[0], w, T1[b])])
                y.append(((h - h.mean()) * (z - z.mean())).mean())
                V.append(max(z.var(), .01) * max(h.var(), 1e-3) / len(z))
                one.append((h.mean(), np.exp(-x[0] / T1[b])))
            G, y, V, one = np.array(G), np.array(y), np.array(V), np.array(one)
            F = (G / V[:, None]).T @ G
            p = float((G[:, 0] / V @ y) / F[0, 0])
            z2 = np.linalg.pinv(F) @ ((G / V[:, None]).T @ y)
            out.append(dict(hidden=b, reader=a, start=p, se=float(F[0, 0] ** -.5), start2=float(z2[0]), heat=float(z2[1]), heat_se=float(np.linalg.pinv(F)[1, 1] ** .5),
                            read=float(one[:, 0].mean()), genuine=p * float(one[:, 1].mean()), shift=float(w)))
    return out


def pooled(rows):
    w = np.array([r["se"] ** -2 for r in rows])
    s, h, hw = np.array([r["start"] for r in rows]), np.array([r["heat"] for r in rows]), np.array([r["heat_se"] ** -2 for r in rows])
    g, rd = np.array([r["genuine"] for r in rows]), np.array([r["read"] for r in rows])
    rng = np.random.default_rng(0)
    b = rng.integers(0, len(rows), (2000, len(rows)))
    share = g[b].sum(1) / rd[b].sum(1)
    return dict(n=len(rows), start=float(s @ w / w.sum()), start_se=float(w.sum() ** -.5), start_mean=float(s.mean()), start_median=float(np.median(s)), read=float(rd.mean()),
                heat=float(h @ hw / hw.sum()), heat_se=float(hw.sum() ** -.5), share=float(g.sum() / rd.sum()), share_ci=[float(x) for x in np.percentile(share, [2.5, 97.5])])


def split_shifts(chip, run):
    """Shift of every edge from the arms in which the partner is put in a superposition and read at the end: read as 1, it was in 1 all along,
    and the clock is turned by exp(-2 pi i f t) against the arm with both partners in 0. No arm with a partner prepared in 1 is needed."""
    r = json.loads((C6.ROOT / f"job_{run}_ibm_{chip}.json").read_text())
    z = np.load(C6.ROOT / f"raw_{run}_ibm_{chip}.npz")
    T = r.get("info", r)["triples"]
    ts = np.array(sorted({m["tau_us"] for m in r["meta"]}))
    acc = {}
    for i, m in enumerate(r["meta"]):
        if m["arm"] not in ("Z", "P1", "P2"):
            continue
        a, b1, b2 = [C6.bits(z, f"{n}_{i}", len(T)).astype(float) for n in ("a", "b1", "b2")]
        w = np.ones_like(a) if m["arm"] == "Z" else b1 if m["arm"] == "P1" else b2
        o = acc.setdefault((m["arm"], m["tau_us"], "XY".index(m["setting"])), [0., 0.])
        o[0] = o[0] + (w * (1 - 2 * a)).sum(0)
        o[1] = o[1] + w.sum(0)
    c = {arm: np.array([acc[arm, t, 0][0] / acc[arm, t, 0][1] + 1j * acc[arm, t, 1][0] / acc[arm, t, 1][1] for t in ts]) for arm in ("Z", "P1", "P2")}
    g, t = np.arange(.5, 45, .02), ts * 1e-3
    turn = np.exp(2j * np.pi * np.outer(g, t[t < .08]))
    out = {}
    for j, q in enumerate(T):
        for arm, col in (("P1", 0), ("P2", 2)):
            v = (c[arm] * c["Z"].conj())[t < .08, j]
            out[q[1], q[col]] = float(g[(turn @ v).real.argmax()])
    return out
