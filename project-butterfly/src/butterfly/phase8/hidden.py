"""Which process makes the covariances that Phases 6 and 7 read as "the hidden qubit was excited"?

For clocks i, j with mean signals u_i, u_j the data give two numbers per wait t (basis X and Y added / subtracted):
    D = Re E[s_i s_j*] - Re(u_i u_j*),   S = Re E[s_i s_j] - Re(u_i u_j).
Every process predicts D = Re(u_i u_j* q_-), S = Re(u_i u_j q_+) with its own q_-(t), q_+(t); see REPORT_PHASE8.md section 2."""
from __future__ import annotations

import json

import numpy as np

from ..phase6 import chip as C6
from ..phase6 import run as R6
from ..phase7 import chip as C7
from . import mains
from .idle import graph

NAMES = ("excited at start", "jumps up during wait", "joint loss ~ t", "joint loss ~ t^2", "common phase ~ t^2", "readout link")


class Chip:
    def __init__(s, chip, arm="0", block=100, lines=None, u=None):
        s.chip, s.arm = chip, arm
        s.D, s.f = R6.edges(chip)
        s.t, s.A, s.N = s.D["t"], s.D["A"], s.D["shots"]
        s.m = s.D["mean"][arm]
        s.u = np.array([C6.clock(s.t, s.m[:, i])[0] for i in range(len(s.A))]) if u is None else u
        s.d = graph(json.loads((C6.ROOT / f"props_revival_ibm_{chip}.json").read_text()))[np.ix_(s.A, s.A)]
        s.lines = mains.hum(chip) if lines is None else lines
        s.cov = s._cov(block)
        s.pairs = [(i, j, b) for i, j, b in C6.deviations(s.D)]
        s.shared = {(i, j): b for i, j, b in s.pairs}

    def shots(s):
        meta = json.loads((C6.ROOT / f"job_revival_ibm_{s.chip}.json").read_text())["meta"]
        pos = {(q["arm"], round(q["tau"]), "XY".index(q["setting"]), q["copy"]): n for n, q in enumerate(meta)}
        for (k, q, c), Y in C7.raw(s.chip, s.arm).items():
            yield k, q, pos[s.arm, round(s.t[k] * 1e3), q, c], 1. - 2 * Y

    def clean(s, z, where, block=100):
        """Remove block means and, where a mains line was found, its first two harmonics."""
        r = np.arange(len(z))
        B = [(r // block == h) * 1. for h in range(-(-len(z) // block))]
        a = s.lines[where // mains.CHUNK]
        if a:
            w = 2 * np.pi * a
            B += [np.cos(w * r), np.sin(w * r), np.cos(2 * w * r), np.sin(2 * w * r)]
        B = np.linalg.qr(np.array(B).T)[0]
        return z - B @ (B.T @ z), len(z) - B.shape[1]

    def _cov(s, block):
        n = len(s.A)
        c, k0 = np.zeros((2, len(s.t), n, n)), np.zeros((2, len(s.t)))
        for k, q, w, z in s.shots():
            y, dof = s.clean(z, w, block)
            c[q, k] += y.T @ y
            k0[q, k] += dof
        return c / k0[:, :, None, None]

    def data(s, i, j):
        v = ((1 - s.m[:, i].real ** 2) * (1 - s.m[:, j].real ** 2) + (1 - s.m[:, i].imag ** 2) * (1 - s.m[:, j].imag ** 2)) / s.N
        x, y = s.cov[0][:, i, j], s.cov[1][:, i, j]
        return np.concatenate([x + y, x - y]), np.tile(v, 2)

    def turn(s, w, k, kind):
        """E exp(-i w x time excited) - 1, per unit probability (start) or per unit rate (jump)."""
        g, e = k + 1j * w, np.exp(-(k + 1j * w) * s.t)
        if kind == "start":
            return e + k * (1 - e) / g - 1
        x = s.t[:, None] * (np.arange(60) + .5) / 60
        return (np.exp(-g * x) + k * (1 - np.exp(-g * x)) / g - 1).mean(1) * s.t

    def excited(s, i, j, v, kind="start"):
        k, a, b = 1 / s.D["T1"][v], 2 * np.pi * s.f[i, v], 2 * np.pi * s.f[j, v]
        p, q = s.u[i] * s.u[j].conj(), s.u[i] * s.u[j]
        ga, gb = s.turn(a, k, kind), s.turn(b, k, kind)
        return np.concatenate([(p * (s.turn(a - b, k, kind) - ga - gb.conj())).real, (q * (s.turn(a + b, k, kind) - ga - gb)).real])

    def templates(s, i, j, both=()):
        p, q, t, o = (s.u[i] * s.u[j].conj()).real, (s.u[i] * s.u[j]).real, s.t, np.zeros_like(s.t)
        z = np.zeros(2 * len(t))
        return np.array([sum((s.excited(i, j, v) for v in both), z), sum((s.excited(i, j, v, "jump") for v in both), z), np.concatenate([p, q]) * np.tile(t, 2),
                         np.concatenate([p, q]) * np.tile(t, 2) ** 2, np.concatenate([p, -q]) * np.tile(t, 2) ** 2, np.concatenate([o + 1, o])])


def normal(s, pairs):
    """Per pair: normal matrix, right side and chi2 of zero for all templates."""
    out = []
    for i, j, b in pairs:
        y, v = s.data(i, j)
        X = s.templates(i, j, b) / v ** .5
        out.append((X @ X.T, X @ (y / v ** .5), float((y * y / v).sum()), len(y)))
    return out


def solve(N, ix):
    F, h = sum(n[0] for n in N)[np.ix_(ix, ix)], sum(n[1] for n in N)[list(ix)]
    V = np.linalg.inv(F)
    z = V @ h
    return dict(gain=float(z @ h), value={NAMES[i]: [float(a), float(b)] for i, a, b in zip(ix, z, np.diag(V) ** .5)})


def by_distance(s, skip=()):
    """Joint loss per ms of pairs at each graph distance (start excitation left out: it needs a shared hidden qubit)."""
    out, n = {}, len(s.A)
    for i in range(n):
        for j in range(i + 1, n):
            if {s.A[i], s.A[j]} in skip or s.d[i, j] > 12:
                continue
            y, v = s.data(i, j)
            X = s.templates(i, j)[2]
            o = out.setdefault((int(s.d[i, j]), len(s.shared.get((i, j), ()))), [0., 0., 0])
            o[0] += float((X * y / v).sum())
            o[1] += float((X * X / v).sum())
            o[2] += 1
    return [dict(distance=k[0], shared_hidden=k[1], pairs=o[2], rate=o[0] / o[1], se=o[1] ** -.5) for k, o in sorted(out.items())]


def per_qubit(s, joint=True, skip=()):
    """Start excitation of every unread qubit, all fitted together; with joint=True one common joint-loss rate per number of shared qubits is fitted beside them."""
    B = sorted({v for *_, b in s.pairs for v in b})
    n = len(B) + 2 * joint
    F, h = np.zeros((n, n)), np.zeros(n)
    kinds = set()
    for i, j, b in s.pairs:
        if {s.A[i], s.A[j]} in skip:
            continue
        y, v = s.data(i, j)
        X = [s.excited(i, j, q) for q in b]
        ix = [B.index(q) for q in b]
        if joint:
            X.append(s.templates(i, j)[2])
            ix.append(len(B) + len(b) - 1)
            kinds.add(len(b) - 1)
        X = np.array(X) / v ** .5
        F[np.ix_(ix, ix)] += X @ X.T
        h[ix] += X @ (y / v ** .5)
    ok = np.diag(F) > 0
    V = np.linalg.inv(F[np.ix_(ok, ok)])
    z, e = np.full(n, np.nan), np.full(n, np.nan)
    z[ok], e[ok] = V @ h[ok], np.diag(V) ** .5
    r = {int(q): (float(z[k]), float(e[k])) for k, q in enumerate(B) if ok[k]}
    return (r, [(float(z[len(B) + k]), float(e[len(B) + k])) for k in sorted(kinds)]) if joint else (r, [])


def triples(s, far=600, seed=0):
    """Third cumulant of three clocks divided by u u u t: minus the rate of events that hit all three."""
    from itertools import combinations
    n, nb = len(s.A), [set(s.D["nb"][a]) for a in s.A]
    rng = np.random.default_rng(seed)
    T = {"around one hidden qubit": [], "chain": [], "far apart": []}
    for x in combinations(range(n), 3):
        k = sum(bool(nb[a] & nb[b]) for a, b in combinations(x, 2))
        if nb[x[0]] & nb[x[1]] & nb[x[2]]:
            T["around one hidden qubit"].append(x)
        elif k == 2:
            T["chain"].append(x)
        elif k == 0 and len(T["far apart"]) < far and rng.random() < .05:
            T["far apart"].append(x)
    acc = {k: [0., 0.] for k in T}
    for k, q, w, z in s.shots():
        y, _ = s.clean(z, w)
        x = s.u[:, k].real if q == 0 else s.u[:, k].imag
        v = 1 - z.mean(0) ** 2
        for name, L in T.items():
            i, j, m = np.array(L).T
            a = x[i] * x[j] * x[m] * s.t[k]
            V = v[i] * v[j] * v[m] / len(z)
            acc[name][0] += float((a * (y[:, i] * y[:, j] * y[:, m]).mean(0) / V).sum())
            acc[name][1] += float((a * a / V).sum())
    return {k: dict(n=len(T[k]), rate=a / b, se=b ** -.5) for k, (a, b) in acc.items()}
