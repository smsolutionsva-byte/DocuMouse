"""Efficient detection of excited never-read qubits on a whole chip (data of phase6/chip.py, arm 0).

Per shot and unread qubit B with neighbours j: S_B = E_decay[prod(1 + u_j)] - 1 - sum E_decay[u_j], u_j = D_j (y_j - a_j) / (a_j (1 - a_j)),
D_j = change of P(1) of reader j when B is excited. It uses pairs, triples and quadruples with their optimal weights and is blind to
anything one reader does alone."""
from __future__ import annotations

import json

import numpy as np

from ..phase6 import chip as C

NODES = 5


def raw(chip, arm="0"):
    """Shots of the read qubits per circuit: {(delay index, setting index, copy): shots x readers}."""
    r = json.loads((C.ROOT / f"job_revival_ibm_{chip}.json").read_text())
    z = np.load(C.ROOT / f"raw_revival_ibm_{chip}.npz")
    t = sorted({m["tau"] for m in r["meta"]})
    return {(t.index(m["tau"]), "XY".index(m["setting"]), m["copy"]): C.bits(z, f"a_{i}", len(r["info"]["A"])).astype(np.int8) for i, m in enumerate(r["meta"]) if m["arm"] == arm}


def decay(t, T1, n=NODES):
    """Times spent excited (n equal-probability decay slices plus survival) and their weights, for a qubit excited at the start of a wait t."""
    e = np.exp(-t / T1)
    q = (np.arange(n) + .5) / n * (1 - e)
    return np.r_[-T1 * np.log(1 - q), t], np.r_[np.full(n, (1 - e) / n), e]


class Star:
    """Responses of all readers to all unread qubits, from the clocks' calibration and a map of shifts f[(reader index, unread qubit)] in kHz."""

    def __init__(s, D, f, a=None):
        s.D, s.t, s.B = D, D["t"], sorted({b for _, b in f})
        s.nb = {b: [i for i, x in f if x == b] for b in s.B}
        u = np.array([C.clock(D["t"], D["mean"]["0"][:, i])[0] for i in range(len(D["A"]))])
        s.a = np.clip(.5 * (1 - np.stack([u.real, u.imag])), .01, .99)      # setting, reader, delay
        s.d, s.w = {}, {}
        for b in s.B:
            for k, t in enumerate(s.t):
                e, w = decay(t, D["T1"][b])
                g = np.array([u[i, k] * (np.exp(-2j * np.pi * f[i, b] * e) - 1) for i in s.nb[b]])
                s.d[b, k] = -.5 * np.stack([g.real, g.imag])                 # setting, reader, node
                s.w[b, k] = w

    def info(s, b, k, q, c=None, a=None, readers=None):
        """Information about unread qubit b per shot of circuit (delay k, setting q); with c the cross information with unread qubit c."""
        a = s.a[q, :, k] if a is None else a
        v = a * (1 - a)
        if c is None:
            r = [(n, n, i) for n, i in enumerate(s.nb[b]) if readers is None or i in readers]
            c = b
        else:
            r = [(s.nb[b].index(i), s.nb[c].index(i), i) for i in s.nb[b] if i in s.nb[c]]
        if len(r) < 2:
            return 0.
        x = np.array([np.outer(s.d[b, k][q, m], s.d[c, k][q, n]) / v[i] for m, n, i in r])
        return float(s.w[b, k] @ (np.prod(1 + x, 0) - 1 - x.sum(0)) @ s.w[c, k])

    def score(s, b, k, q, y, a=None):
        a = s.a[q, :, k] if a is None else a
        j = s.nb[b]
        u = s.d[b, k][q][None] * ((y[:, j] - a[j]) / (a[j] * (1 - a[j])))[:, :, None]
        return (np.prod(1 + u, 1) - 1 - u.sum(1)) @ s.w[b, k]

    def cross(s, k, q, a=None):
        """Information about ONE excitation probability common to all unread qubits (per shot of the whole chip)."""
        near = {b: [c for c in s.B if c != b and len(set(s.nb[b]) & set(s.nb[c])) > 1] for b in s.B}
        return sum(s.info(b, k, q, a=a) + sum(s.info(b, k, q, c, a=a) for c in near[b]) for b in s.B)


def means(Y, a0, weight=50):
    """P(1) in this circuit, shrunk to the smooth calibration; drift between circuits is absorbed here."""
    return np.clip((Y.sum(0) + weight * a0) / (len(Y) + weight), .004, .996)


def common(S, R, circuits=None):
    """Chip average: slope sum S / sum I with its standard error from the scatter over blocks of 100 consecutive shots."""
    num, den, blocks = 0., 0., []
    for (k, q, c), Y in R.items():
        if circuits is not None and (k, q) not in circuits:
            continue
        a = means(Y, S.a[q, :, k])
        v = sum(S.score(b, k, q, Y, a) for b in S.B if len(S.nb[b]) > 1)
        i = S.cross(k, q, a)
        num, den = num + v.sum(), den + i * len(Y)
        blocks += [(x.sum(), i * len(x)) for x in np.array_split(v, max(1, len(v) // 100))]
    x = np.array(blocks)
    p = num / den
    return {"excited": float(p), "se": float(np.sqrt(((x[:, 0] - p * x[:, 1]) ** 2).sum()) / den), "se_theory": float(den ** -.5), "shots": int(sum(len(Y) for (k, q, c), Y in R.items() if circuits is None or (k, q) in circuits))}


def pairs_weighted(S, R, circuits=None):
    """Stronger baseline than Phase 6: every pair covariance with its optimal (inverse-variance) weight, but no triples and no cross terms."""
    num = den = var = 0.
    for (k, q, c), Y in R.items():
        if circuits is not None and (k, q) not in circuits:
            continue
        a, n = means(Y, S.a[q, :, k]), len(Y)
        v, Z, E = a * (1 - a), Y - Y.mean(0), {}
        for b in S.B:
            j, w = S.nb[b], S.w[b, k]
            for m in range(len(j)):
                for l in range(m):
                    e = tuple(sorted((j[m], j[l])))
                    E[e] = E.get(e, 0.) + float((w * S.d[b, k][q, m] * S.d[b, k][q, l]).sum())
        for (i, l), g in E.items():
            num += g * (Z[:, i] @ Z[:, l]) / (v[i] * v[l])
            den += n * g * g / (v[i] * v[l])
    return {"excited": float(num / den), "se_theory": float(den ** -.5)}


def tuned(S, b, grid=None):
    """PROJECTED: best common wait for unread qubit b when every reader may choose its own axis (a virtual Z per reader, no extra pulse).
    Uses each reader's measured clock (length of the Bloch vector) and the measured shifts."""
    best = None
    for k, t in enumerate(S.t):
        a, d, w = [], [], S.w[b, k]
        for m, i in enumerate(S.nb[b]):
            r0 = np.array([1 - 2 * S.a[0, i, k], 1 - 2 * S.a[1, i, k]])
            dr = -2 * S.d[b, k][:, m]                                  # change of the Bloch vector per decay node
            C2, mean = min(r0 @ r0, .97 ** 2), dr @ w
            par, per = mean @ r0 / max(C2 ** .5, 1e-9), mean @ np.array([-r0[1], r0[0]]) / max(C2 ** .5, 1e-9)
            n = np.array([par / (1 - C2), per])
            n = n / max(np.hypot(*n), 1e-12)
            ax = (n[0] * r0 + n[1] * np.array([-r0[1], r0[0]])) / max(C2 ** .5, 1e-9)
            a.append(np.clip(.5 * (1 - ax @ r0), .004, .996))
            d.append(-.5 * ax @ dr)
        a, d = np.array(a), np.array(d)
        x = np.einsum("jn,jm->jnm", d, d) / (a * (1 - a))[:, None, None]
        I = float(w @ (np.prod(1 + x, 0) - 1 - x.sum(0)) @ w)
        if best is None or I > best["I"]:
            best = {"I": I, "t": float(t), "a": a.tolist(), "b": (a + d @ w).tolist()}
    return best
