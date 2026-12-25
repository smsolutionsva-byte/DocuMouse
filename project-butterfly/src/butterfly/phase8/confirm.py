"""The four preregistered tests of Phase 8 (PREREGISTRATION_PHASE8.md). Written and pushed before the data they read were opened."""
from __future__ import annotations

import json

import numpy as np

from ..phase6.chip import ROOT
from . import cowitness as W
from . import idle as I
from . import mains as M


def mains_flat(run="flat", chip="phoenix", f=60., dead_us=9.55, tol=.0125):
    """C1. Strongest line of every chunk against the alias computed from the circuit list alone."""
    L = M.lines(chip, run, f, dead_us)
    hit = [abs(q["found"] - q["predicted"]) <= tol for q in L]
    c = 2 * tol / (.5 - .0125)
    from math import comb
    k, n = sum(hit), len(hit)
    return dict(lines=L, hits=k, chunks=n, chance_per_chunk=c, p=sum(comb(n, x) * c ** x * (1 - c) ** (n - x) for x in range(k, n + 1)), confirmed=bool(k >= n - 1))


def witness_flat(run="flat", chip="phoenix", se_max=.004):
    """C2. Most readings of 1 of a qubit left in 0 are wrong readings, not excitation."""
    s = W.split_shifts(chip, run)
    r = [x for x in W.witness(chip, run, s) if x["se"] < se_max]
    c = [x for x in W.witness(chip, run, s, partner=3) if x["se"] < se_max]
    p = W.pooled(r)
    return dict(edges=r, pooled=p, wrong_partner=W.pooled(c), confirmed=bool(p["share_ci"][1] < .5 and p["start"] + 2 * p["start_se"] < .003))


def names(chip, run, pairs):
    """Stated ZZ of a coupled pair in kHz; the names are zz_<a><b> without a separator, looked up in both orders."""
    s = {g["name"]: abs(g["value"]) * 1e6 for g in json.loads((ROOT / f"props_{run}_ibm_{chip}.json").read_text())["general"] if g["name"].startswith("zz_")}
    return [s.get(f"zz_{a}{b}", s.get(f"zz_{b}{a}", np.nan)) for a, b in pairs]


def pairs_of(chip, d0, Nmax=9, runs=("distance", "excitation", "count")):
    """Per pair at graph distance d0: contrast term L of every idle circuit with N <= Nmax, its error, wait, stated coupling (d0 = 1)."""
    out = {}
    for run in runs:
        c, S, step, d = I.circuits(chip, run)
        for (k, N), Y in c.items():
            if N > Nmax:
                continue
            (mx, cx, nx), (my, cy, ny) = [I.pair_terms(Y[b]) for b in "XY"]
            q = S[k]
            D = d[np.ix_(q, q)]
            i, j = np.nonzero(np.triu(D == d0, 1))
            xx, yy = mx[i] * mx[j], my[i] * my[j]
            vx = np.maximum((1 - mx[i] ** 2) * (1 - mx[j] ** 2), .02) / nx
            vy = np.maximum((1 - my[i] ** 2) * (1 - my[j] ** 2), .02) / ny
            F = xx * xx / vx + yy * yy / vy
            G = xx * yy * (1 / vx + 1 / vy)
            H = yy * yy / vx + xx * xx / vy
            a, b = xx * cx[i, j] / vx + yy * cy[i, j] / vy, yy * cx[i, j] / vx + xx * cy[i, j] / vy
            for n in range(len(i)):
                out.setdefault((q[i[n]], q[j[n]]), []).append((N * step, F[n], G[n], H[n], a[n], b[n]))
    return out


def near(chip, zero=False):
    """Excess of L over tan^2(pi J t) for coupled pairs, J the maker's stated ZZ, waits with pi J t < 0.6; bootstrap over pairs."""
    P = pairs_of(chip, 1)
    k = list(P)
    J = np.array(names(chip, "distance", k))
    rows = []
    for (p, v), s in zip(P.items(), J):
        for t, F, G, H, a, b in v:
            if np.isfinite(s) and (t == 0) == zero and np.pi * s * t < .6 and F > 0 and F ** -.5 < .15:
                rows.append((k.index(p), t, a / F - np.tan(np.pi * s * t) ** 2, F ** -.5, s))
    r = np.array(rows)
    ids, rng = np.unique(r[:, 0]), np.random.default_rng(0)
    if zero:
        w = r[:, 3] ** -2
        return dict(pairs=len(ids), L=float(r[:, 2] @ w / w.sum()), se=float(w.sum() ** -.5))
    per = np.array([np.median(r[r[:, 0] == i, 2] / r[r[:, 0] == i, 1]) for i in ids])          # per ms, one number per pair
    b = np.median(per[rng.integers(0, len(per), (4000, len(per)))], 1)
    byt = {round(t * 1e3, 1): [float(np.median(r[np.isclose(r[:, 1], t), 2])), int(np.isclose(r[:, 1], t).sum()), float(np.median(np.tan(np.pi * r[np.isclose(r[:, 1], t), 4] * t) ** 2))] for t in np.unique(r[:, 1])}
    js = np.array([J[int(i)] for i in ids])
    return dict(pairs=len(ids), rate=float(np.median(per)), ci=[float(x) for x in np.percentile(b, [2.5, 97.5])], excess_by_wait_us=byt,
                rate_weak=float(np.median(per[js <= np.median(js)])), rate_strong=float(np.median(per[js > np.median(js)])))


def far(chip, d0, zero=False):
    """Common joint-loss rate (per ms) of pairs at distance d0 with a common phase noise per wait fitted beside it; error by bootstrap over pairs."""
    P = pairs_of(chip, d0)
    ts = sorted({v[0] for x in P.values() for v in x if (v[0] == 0) == zero})
    A = np.zeros((len(P), 2 * len(ts) + 0, 5))
    for n, x in enumerate(P.values()):
        for t, F, G, H, a, b in x:
            if t in ts:
                A[n, ts.index(t)] += (F, G, H, a, b)
    s = np.array([1. if zero else t for t in ts])

    def rate(q):
        F, G, H, a, b = q[:len(ts)].T
        return ((a - G * b / H) * s).sum() / ((F - G * G / H) * s * s).sum(), ((F - G * G / H) * s * s).sum() ** -.5
    rng = np.random.default_rng(0)
    r, se = rate(A.sum(0))
    b = [rate(A[rng.integers(0, len(A), len(A))].sum(0))[0] for _ in range(2000)]
    return dict(distance=d0, pairs=len(P), rate=float(r), se=float(se), ci=[float(x) for x in np.percentile(b, [2.5, 97.5])])


def idle_chip(chip):
    """C3 and C4 for one processor."""
    return dict(near=near(chip), near_zero=near(chip, True), two=far(chip, 2), two_zero=far(chip, 2, True), others=[far(chip, d) for d in (3, 4, 5, 6)])
