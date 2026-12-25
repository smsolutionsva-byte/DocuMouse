"""Shared loss of contrast and shared phase noise between clocks that sit next to each other, from idle runs (all clocks in superposition, nobody measured before the end).

Data: Indahl 2026 (doi 10.5281/zenodo.25009164), runs "count", "distance", "excitation", arms without readout and with the parked qubits in 0.
For two clocks with means (x_i, y_i), (x_j, y_j) and equal-basis covariances C_X, C_Y the model is
    C_X = L x_i x_j + P y_i y_j,      C_Y = L y_i y_j + P x_i x_j.
L: both keep their contrast or both lose it (or a ZZ coupling between the two clocks, which gives tan^2 theta). P: both clocks run fast or slow together."""
from __future__ import annotations

import json

import numpy as np

from ..phase6.chip import ROOT, bits

DT = 4e-6          # ms, one unit of the delay register
BLOCK = 100        # shots; the mean is removed inside blocks, so slow drift cannot enter


def graph(p):
    n = len(p["qubits"])
    adj = [set() for _ in range(n)]
    for g in p["gates"]:
        if len(g["qubits"]) == 2:
            a, b = g["qubits"]
            adj[a].add(b)
            adj[b].add(a)
    d = np.full((n, n), 99)
    for s in range(n):
        d[s, s] = 0
        q = [s]
        for x in q:
            for y in adj[x]:
                if d[s, y] == 99:
                    d[s, y] = d[s, x] + 1
                    q.append(y)
    return d


def circuits(chip, run):
    """{(layout, N): {basis: [shots x clocks, one array per copy]}}, list of clocks per layout, step in ms, distances. Only idle arms with the parked qubits in 0."""
    r = json.loads((ROOT / f"job_{run}_ibm_{chip}.json").read_text())
    z = np.load(ROOT / f"raw_{run}_ibm_{chip}.npz")
    d = graph(json.loads((ROOT / f"props_{run}_ibm_{chip}.json").read_text()))
    I = r["info"]
    S = {k[2:] if len(k) > 1 else "": v for k, v in I.items() if k[0] == "S"}
    out = {}
    for i, m in enumerate(r["meta"]):
        if m["mode"] not in ("D", "D0"):
            continue
        k = m.get("layout", "")
        out.setdefault((k, m["N"]), {}).setdefault(m["setting"][0], []).append(1. - 2 * bits(z, f"fin_{i}", len(S[k])))
    return out, S, I["L_dt"] * DT, d


def pair_terms(Y, block=BLOCK):
    """Means and within-block covariances of one basis, pooled over copies."""
    n = Y[0].shape[1]
    c, k = np.zeros((n, n)), 0
    for y in Y:
        for b in range(0, len(y), block):
            e = y[b:b + block] - y[b:b + block].mean(0)
            c += e.T @ e
            k += len(e) - 1
    return np.mean([y.mean(0) for y in Y], 0), c / k, k


def fit(C, mask, floor=.02):
    """Common L and P of all pairs in mask, with standard errors, and the per-pair chi2 of L."""
    (mx, cx, nx), (my, cy, ny) = C
    i, j = np.nonzero(np.triu(mask, 1))
    xx, yy = mx[i] * mx[j], my[i] * my[j]
    vx = np.maximum((1 - mx[i] ** 2) * (1 - mx[j] ** 2), floor) / nx
    vy = np.maximum((1 - my[i] ** 2) * (1 - my[j] ** 2), floor) / ny
    F = np.array([[(xx * xx / vx + yy * yy / vy).sum(), (xx * yy / vx + xx * yy / vy).sum()], [0, (yy * yy / vx + xx * xx / vy).sum()]])
    F[1, 0] = F[0, 1]
    h = np.array([(xx * cx[i, j] / vx + yy * cy[i, j] / vy).sum(), (yy * cx[i, j] / vx + xx * cy[i, j] / vy).sum()])
    V = np.linalg.inv(F)
    q = V @ h
    a = xx * xx / vx + yy * yy / vy
    l = (xx * cx[i, j] / vx + yy * cy[i, j] / vy) / a
    return {"n": len(i), "L": q[0], "L_se": V[0, 0] ** .5, "P": q[1], "P_se": V[1, 1] ** .5, "scatter": float(((l - q[0]) ** 2 * a).mean())}


def table(chip, run, dist=(1, 2, 3, 4, 5, 6, 8)):
    c, S, step, d = circuits(chip, run)
    out = []
    for (k, N), Y in sorted(c.items()):
        q = S[k]
        C = [pair_terms(Y[b]) for b in "XY"]
        D = d[np.ix_(q, q)]
        contrast = float(np.median(np.hypot(C[0][0], C[1][0])))
        for x in dist:
            out.append(dict(run=run, layout=k, N=N, t_us=N * step * 1e3, distance=x, contrast=contrast, **fit(C, D == x)))
    return out
