"""Positive control: IBM Phoenix, qubit 86 hidden behind its four measured neighbours 76, 85, 87, 96 (Zenodo 10.5281/zenodo.24527678).

In every cycle the four neighbours run a 9.98 us Ramsey experiment, are measured and reset. Qubit 86 is prepared in a known state or flipped
with probability 0.1 per cycle, is never reset, and is measured once at the end. `load` keeps that last bit apart from the neighbours' bits,
so that every blind function below receives only the latter."""
from __future__ import annotations

import json

import numpy as np

from ..runinfo import data_dir

ROOT = data_dir() / "raw" / "phoenix2026" / "data"
RUN = ROOT / "phoenix-2026-11-22-matched-feedback"
Q = (76, 85, 87, 96)
PAIRS = [(0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3)]
# On the square grid (10 qubits per row) these pairs touch a second common neighbour besides 86; the other two pairs do not.
OTHER = {(0, 1): 75, (0, 2): 77, (1, 3): 95, (2, 3): 97}
TAU = 9.984e-3                                                    # ms, so that phase = 2 pi * kHz * TAU


def bits(strings):
    """Shots x classical bits; Qiskit prints bit 0 on the right."""
    return np.array([[int(x) for x in s[::-1]] for s in strings], np.int8)


def load(which):
    """List of (neighbour bits [shots, cycles, 4], last bit of 86, metadata). which: 'calibration' or batch number 0-3."""
    p = RUN / ("calibration" if which == "calibration" else f"measurement/batch-{which:02d}") / "shots.json"
    out = []
    for r in json.loads(p.read_text()):
        m, z = r["metadata"], np.array([int(x) for x in r["battery_out"]], np.int8)
        if m["role"] == "assignment":
            out.append((np.zeros((len(z), 0, 4), np.int8), z, m))
            continue
        y = bits(r["record"])
        if "history" in r:
            y = np.hstack([bits(r["history"]), y])
        out.append((y.reshape(len(z), -1, 4), z, m))
    return out


def covariances(y):
    """y: shots x 4, one circuit type. Second and third central moments with their standard errors."""
    d = y - y.mean(0)
    n = len(y)
    f = lambda idx: (lambda x: (x.mean(), x.std() / n ** .5))(np.prod([d[:, i] for i in idx], 0))
    return {p: f(p) for p in PAIRS}, {p: f(p) for p in ((0, 1, 2), (0, 1, 3), (0, 2, 3), (1, 2, 3))}


def latent(H, starts=20, seed=0, w0=None):
    """Two-state hidden variable behind four independent observers, fitted to the 16 counts H of the joint outcome.
    Returns (weight of state B, P(1 | A), P(1 | B)); A is the more frequent state. No knowledge of the hidden qubit is used."""
    X = np.array([[k >> j & 1 for j in range(4)] for k in range(16)])
    rng, best = np.random.default_rng(seed), None
    for _ in range(starts):
        w, a, b = .3 if w0 is None else w0, rng.uniform(.1, .9, 4), rng.uniform(.1, .9, 4)
        for it in range(3000):
            la, lb = (1 - w) * np.prod(np.where(X, a, 1 - a), 1), w * np.prod(np.where(X, b, 1 - b), 1)
            r = lb / (la + lb)
            n1, n0 = (H * r).sum(), (H * (1 - r)).sum()
            a2, b2, w2 = (H * (1 - r)) @ X / n0, (H * r) @ X / n1, n1 / H.sum()
            done = abs(w2 - w) + abs(a2 - a).max() + abs(b2 - b).max() < 1e-9
            w, a, b = w2, np.clip(a2, 1e-6, 1 - 1e-6), np.clip(b2, 1e-6, 1 - 1e-6)
            if done:
                break
        L = float((H * np.log((1 - w) * np.prod(np.where(X, a, 1 - a), 1) + w * np.prod(np.where(X, b, 1 - b), 1))).sum())
        if best is None or L > best[0] + 1e-7:
            best = (L, w, a, b)
    L, w, a, b = best
    return (w, a, b, L) if w <= .5 else (1 - w, b, a, L)


def table(y):
    return np.bincount(y @ (1 << np.arange(4)), minlength=16).astype(float)


# ------------------------------------------------------------------ hidden chain: 86 keeps its state from cycle to cycle, flips and decays

def group(data):
    """Neighbour outcomes as numbers 0-15, stacked by number of cycles: {N: [shots, N]}, and the matching (circuit, last bit, metadata)."""
    out = {}
    for y, z, m in data:
        out.setdefault(y.shape[1], []).append((y @ (1 << np.arange(4)), z, m))
    return {n: (np.vstack([a for a, _, _ in v]), v) for n, v in sorted(out.items())}


BITS = np.array([[k >> j & 1 for j in range(4)] for k in range(16)])


def emission(p):
    """p: [2, 4] = P(neighbour reads 1 | hidden state). Returns [2, 16]."""
    return np.array([np.prod(np.where(BITS, x, 1 - x), 1) for x in p])


def passes(o, B, A, pi):
    """Forward and backward messages. o: [shots, N]; A[i, j] = P(next j | i) before each cycle's sensing; pi = state before the first cycle."""
    S, N = o.shape
    f, b, L = np.empty((N, S, 2)), np.ones((N, S, 2)), 0.
    x = np.broadcast_to(pi @ A, (S, 2))
    for k in range(N):
        g = x * B[:, o[:, k]].T
        s = g.sum(1)
        L += np.log(s).sum()
        f[k] = g / s[:, None]
        x = f[k] @ A
    for k in range(N - 2, -1, -1):
        g = (b[k + 1] * B[:, o[:, k + 1]].T) @ A.T
        b[k] = g / g.sum(1, keepdims=True)
    return f, b, L


def learn(G, starts=4, iters=150, seed=0, tol=1e-7):
    """Expectation maximisation from the neighbours' outcomes alone. Nothing about 86 is used. State 0 is defined as the one that is more
    likely before the first cycle (processors start from the ground state)."""
    rng, best = np.random.default_rng(seed), None
    for _ in range(starts):
        p, A, pi, old = np.sort(rng.uniform(.15, .8, (2, 4)), 0) if _ % 2 else rng.uniform(.15, .8, (2, 4)), np.array([[.8, .2], [.3, .7]]), np.array([.7, .3]), -np.inf
        tot = sum(o.size for o, _ in G.values())
        for it in range(iters):
            B, L, n, _t, e, c = emission(p), 0., np.zeros((2, 2)), np.zeros(2), np.zeros((2, 16)), np.zeros(2)
            for o, _v in G.values():
                f, b, l = passes(o, B, A, pi)
                L += l
                g = f * b
                g /= g.sum(2, keepdims=True)
                for s in (0, 1):
                    e[s] += np.bincount(o.T.ravel(), g[:, :, s].ravel(), 16)
                m = b * B[:, o.T].transpose(1, 2, 0)                       # message arriving at cycle k
                j0 = (pi[:, None] * A)[None] * m[0][:, None, :]
                j0 /= j0.sum((1, 2), keepdims=True)
                n += j0.sum(0)
                c += j0.sum((0, 2))
                if len(f) > 1:
                    j = f[:-1][:, :, :, None] * A * m[1:][:, :, None, :]
                    n += (j / j.sum((2, 3), keepdims=True)).sum((0, 1))
            p = np.clip(e @ BITS / e.sum(1, keepdims=True), 1e-5, 1 - 1e-5)
            A, pi = n / n.sum(1, keepdims=True), c / c.sum()
            if L - old < tol * tot:
                break
            old = L
        if best is None or L > best[0]:
            best = (L, p, A, pi, it)
    L, p, A, pi, it = best
    if pi[0] < .5:
        p, A, pi = p[::-1], A[::-1, ::-1], pi[::-1]
    return {"loglik": L, "p": p, "A": A, "pi": pi, "iterations": it}


def forecast_last(G, M):
    """P(86 excited after the last cycle), from the neighbours alone, one array per circuit in the order of G."""
    out = {}
    for n, (o, _) in G.items():
        out[n] = passes(o, emission(M["p"]), M["A"], M["pi"])[0][-1][:, 1]
    return out


def signed_shift(p0, p1, axis, contrast):
    """Frequency shift in kHz implied by the two readout probabilities, for the circuit H - idle - Rz(-axis) - H with textbook gates.
    P(1) = (1 - contrast * cos(phase - axis)) / 2 and an increase of the frequency by z changes the phase by -2 pi z TAU. One readout axis
    leaves a two-fold ambiguity; the solution with the smaller phase in state 0 (a neighbour close to its drive frequency) is taken."""
    c = [np.arccos(np.clip((1 - 2 * np.asarray(p)) / contrast, -1, 1)) for p in (p0, p1)]
    return ((np.asarray(axis) - c[0]) - (np.asarray(axis) - c[1])) / (2 * np.pi * TAU)


# ------------------------------------------------ one shared hidden state plus one private slow flipper per neighbour (32 joint states)

STATES = np.array([[k >> i & 1 for i in range(5)] for k in range(32)])              # column 0: hidden qubit, 1-4: private state of neighbour j


def cross_moments(G, lags=4):
    """Covariance between *different* neighbours, in the same cycle and up to `lags` cycles apart. Private noise cannot contribute."""
    C, n = np.zeros((lags + 1, 4, 4)), np.zeros(lags + 1)
    for o, v in G.values():
        i = 0
        for a, _, _ in v:
            y = BITS[a].astype(float)
            i += 1
            r = y - y.mean(0)
            for d in range(min(lags + 1, y.shape[1])):
                C[d] += np.einsum("skj,skl->jl", r[:, :y.shape[1] - d], r[:, d:])
                n[d] += len(y) * (y.shape[1] - d)
    C /= n[:, None, None]
    return (C + C.transpose(0, 2, 1)) / 2


def start_values(G):
    """Loadings from the off-diagonal covariances; orientation from the drift of the neighbours after the first cycle."""
    C = cross_moments(G)
    off = ~np.eye(4, dtype=bool)
    l = np.ones(4) * max(C[0][off].mean(), 1e-5) ** .5
    for _ in range(500):
        l = .5 * l + .5 * np.array([(C[0][j][off[j]] * l[off[j]]).sum() / (l[off[j]] ** 2).sum() for j in range(4)])
    lam = float(np.clip((C[1][off] * C[0][off]).sum() / (C[0][off] ** 2).sum(), .05, .98))
    first = np.mean([BITS[o[:, 0]].mean(0) for o, _ in G.values()], 0)
    late = np.mean([BITS[o[:, -1]].mean(0) for n, (o, _) in G.items() if n >= 8] or [first], 0)
    s = np.sign((late - first) @ l) or 1.
    return first, l * s / .45, lam, C


def learn_private(G, iters=60, tol=2e-7, seed=0):
    first, D, lam, C = start_values(G)
    rng = np.random.default_rng(seed)
    p = np.clip(np.array([[[first[j] + b * D[j] + (s - .5) * .1 for s in (0, 1)] for b in (0, 1)] for j in range(4)]), .03, .97)    # [neighbour, hidden, private]
    p += rng.normal(0, .005, p.shape)
    A, pi = np.array([[(1 + lam) / 2, (1 - lam) / 2]] * 2), np.array([.95, .05])
    A[1] = A[1][::-1]
    keep, start = np.full(4, .97), np.full(4, .5)                       # P(private state stays), P(private state 1 at the start of a shot)
    tot, old, out = sum(o.size for o, _ in G.values()), -np.inf, None
    for it in range(iters):
        E = np.stack([np.prod([np.where(BITS[:, j], q, 1 - q) for j in range(4) for q in [p[j, x[0], x[1 + j]]]], 0) for x in STATES])
        T = np.array([[A[x[0], z[0]] * np.prod([keep[j] if x[1 + j] == z[1 + j] else 1 - keep[j] for j in range(4)]) for z in STATES] for x in STATES])
        # the first charging acts on the hidden qubit only
        first_state = np.array([(pi @ A)[x[0]] * np.prod([start[j] if x[1 + j] else 1 - start[j] for j in range(4)]) for x in STATES])
        T32, E32, F32 = T.astype(np.float32), E.astype(np.float32), first_state.astype(np.float32)
        L, e, n, g0 = 0., np.zeros((32, 16)), np.zeros((32, 32)), np.zeros(32)
        for o, _ in G.values():
            S, N = o.shape
            f, x = [], np.broadcast_to(F32, (S, 32))
            for k in range(N):
                g = x * E32[:, o[:, k]].T
                s = g.sum(1)
                L += float(np.log(s.astype(float)).sum())
                f.append(g / s[:, None])
                x = f[-1] @ T32
            b = np.ones((S, 32), np.float32)
            for k in range(N - 1, -1, -1):
                g = f[k] * b
                g /= g.sum(1, keepdims=True)
                hot = np.zeros((S, 16), np.float32)
                hot[np.arange(S), o[:, k]] = 1
                e += (g.T @ hot).astype(float)
                m = b * E32[:, o[:, k]].T
                if k:
                    w = f[k - 1]
                    z = ((w @ T32) * m).sum(1)
                    n += ((w / z[:, None]).T @ m).astype(float) * T
                    b = m @ T32.T
                    b /= b.sum(1, keepdims=True)
                else:
                    g0 += g.sum(0).astype(float)
        for j in range(4):
            for h in (0, 1):
                for s in (0, 1):
                    r = e[(STATES[:, 0] == h) & (STATES[:, 1 + j] == s)].sum(0)
                    p[j, h, s] = np.clip((r @ BITS[:, j]) / max(r.sum(), 1e-9), 1e-4, 1 - 1e-4)
            same = STATES[:, None, 1 + j] == STATES[None, :, 1 + j]
            keep[j] = np.clip(n[same].sum() / n.sum(), .5, 1 - 1e-5)
            start[j] = np.clip(g0[STATES[:, 1 + j] == 1].sum() / g0.sum(), .01, .99)
        first1 = g0[STATES[:, 0] == 1].sum() / g0.sum()
        A = np.array([[n[np.ix_(STATES[:, 0] == a, STATES[:, 0] == b_)].sum() for b_ in (0, 1)] for a in (0, 1)])
        A /= A.sum(1, keepdims=True)
        # state before the first cycle, from the state during it
        q = float(np.clip((first1 - A[0, 1]) / max(A[1, 1] - A[0, 1], 1e-6), 1e-4, 1 - 1e-4))
        pi = np.array([1 - q, q])
        out = {"loglik": L, "p": p.copy(), "A": A.copy(), "pi": pi.copy(), "keep": keep.copy(), "start": start.copy(), "iterations": it + 1, "T": T, "E": E, "F": first_state}
        if L - old < tol * tot:
            break
        old = L
    if out["pi"][1] > .5:
        raise RuntimeError("orientation of the hidden state is ambiguous")
    w = out["start"]                                                    # average over the private state
    out["p_mean"] = np.array([[p[j, h, 0] * (1 - w[j]) + p[j, h, 1] * w[j] for j in range(4)] for h in (0, 1)])
    return out


def forecast_private(o, M):
    """P(hidden qubit excited after the last cycle) for every shot, from the neighbours alone."""
    x = np.broadcast_to(M["F"], (len(o), 32))
    for k in range(o.shape[1]):
        g = x * M["E"][:, o[:, k]].T
        g /= g.sum(1, keepdims=True)
        x = g @ M["T"]
    return g[:, STATES[:, 0] == 1].sum(1)


def auc(q, z):
    r = np.empty(len(q))
    k = np.argsort(q, kind="stable")
    v, i, c = np.unique(q[k], return_inverse=True, return_counts=True)
    r[k] = (np.cumsum(c) - (c - 1) / 2)[i]
    return float((r[z == 1].mean() - (z.sum() + 1) / 2) / (z == 0).sum())


def logloss(q, z):
    q = np.clip(q, 1e-4, 1 - 1e-4)
    return float(-(z * np.log2(q) + (1 - z) * np.log2(1 - q)).mean())


def supervised(o):
    """Upper benchmark: the authors' filter, whose outcome matrices were measured with qubit 86 prepared in known states."""
    A = np.array(json.loads((RUN / "calibration" / "frozen-calibration.json").read_text())["population_instrument"])   # [outcome, after, before]
    x = np.tile([1., 0.], (len(o), 1))
    for k in range(o.shape[1]):
        x = np.einsum("sij,sj->si", A[o[:, k]], x)
        x /= x.sum(1, keepdims=True)
    return x[:, 1]


def excess(G, M):
    """Covariance of each pair in the same cycle beyond the one explained by the fitted model. The expectation for a pair uses all other
    outcomes of the shot (other cycles, and the other two neighbours in this cycle) but not the two outcomes themselves.
    Returns one row per circuit: sum over the 6 pairs, and the number of cycles."""
    P = np.array([[M["p"][j, x[0], x[1 + j]] for j in range(4)] for x in STATES], np.float32)
    T = M["T"].astype(np.float32)
    rows = []
    for o, v in G.values():
        S, N = o.shape
        E = M["E"][:, :].astype(np.float32)
        pri, x = [], np.broadcast_to(M["F"].astype(np.float32), (S, 32))
        for k in range(N):
            pri.append(x)
            g = x * E[:, o[:, k]].T
            x = (g / g.sum(1, keepdims=True)) @ T
        D, b = np.zeros((S, 6)), np.ones((S, 32), np.float32)
        for k in range(N - 1, -1, -1):
            y = BITS[o[:, k]].astype(np.float32)
            lik = np.where(y[:, None, :] == 1, P[None], 1 - P[None])                # shots x states x neighbours
            for r, (i, j) in enumerate(PAIRS):
                a, c = [l for l in range(4) if l not in (i, j)]
                w = pri[k] * b * lik[:, :, a] * lik[:, :, c]
                w /= w.sum(1, keepdims=True)
                mi, mj = w @ P[:, i], w @ P[:, j]
                D[:, r] += (y[:, i] - mi) * (y[:, j] - mj) - (w @ (P[:, i] * P[:, j]) - mi * mj)
            b = (b * E[:, o[:, k]].T) @ T.T
            b /= b.sum(1, keepdims=True)
        n = S // len(v)
        rows += [np.r_[D[c * n:(c + 1) * n].sum(0), n * N] for c in range(len(v))]
    return np.array(rows)


def joint(M):
    """Rebuild the 32-state matrices from the parameters."""
    p, A, pi, keep, start = (np.asarray(M[k], float) for k in ("p", "A", "pi", "keep", "start"))
    E = np.array([np.prod([np.where(BITS[:, j], p[j, x[0], x[1 + j]], 1 - p[j, x[0], x[1 + j]]) for j in range(4)], 0) for x in STATES])
    T = np.array([[A[x[0], z[0]] * np.prod([keep[j] if x[1 + j] == z[1 + j] else 1 - keep[j] for j in range(4)]) for z in STATES] for x in STATES])
    F = np.array([(pi @ A)[x[0]] * np.prod([start[j] if x[1 + j] else 1 - start[j] for j in range(4)]) for x in STATES])
    return {**{k: np.asarray(v) for k, v in M.items()}, "p": p, "E": E, "T": T, "F": F}


def own_contrast():
    """Contrast of each neighbour after 9.984 us with qubit 86 in its ground state: an ordinary Ramsey calibration of the *measured* qubits."""
    c = json.loads((ROOT / "phoenix-2026-11-17-single-cycle" / "calibration.json").read_text())
    return np.array([c["eta"][j][0][5] for j in range(4)])


AXES = np.array([.9431669, .9369451, 1.97599439, .73543977])
KNOWN = {"sweep_kHz": [11.25, 14.66, 15.96, 10.26], "sweep_se": [.70, .42, 3.76, .45], "calibration_kHz": [11.337, 13.824, 17.312, 9.439]}


def shuffle(G, seed=1):
    """Negative control: the shots of neighbours 85, 87 and 96 are permuted within each circuit. Private memories survive, shared ones cannot."""
    rng, out = np.random.default_rng(seed), {}
    for n, (o, v) in G.items():
        w = []
        for a, z, m in v:
            y = BITS[a].copy()
            for j in (1, 2, 3):
                y[:, :, j] = y[rng.permutation(len(y)), :, j]
            w.append((y @ (1 << np.arange(4)), z, m))
        out[n] = (np.vstack([a for a, _, _ in w]), w)
    return out


def last_bits(G, M):
    """Blind forecast, supervised forecast and truth for the circuits without extraction pulse; plus the circuit number for the bootstrap."""
    q, s, z, k = [], [], [], []
    for n, (o, v) in G.items():
        for i, (a, last, m) in enumerate(v):
            if m["arm"] == "before":
                q.append(forecast_private(a, M))
                s.append(supervised(a))
                z.append(last)
                k.append(np.full(len(last), 1000 * n + i))
    return tuple(map(np.concatenate, (q, s, z, k)))


def slope(q, z):
    """Calibration slope: logistic regression of the truth on the logit of the forecast."""
    x = np.log(np.clip(q, 1e-4, 1 - 1e-4) / (1 - np.clip(q, 1e-4, 1 - 1e-4)))
    b = np.zeros(2)
    X = np.stack([np.ones_like(x), x], 1)
    for _ in range(30):
        r = 1 / (1 + np.exp(-X @ b))
        b += np.linalg.solve((X * (r * (1 - r))[:, None]).T @ X, X.T @ (z - r))
    return b.tolist()


def _boot_learn(job):
    seed, data, iters = job
    rng = np.random.default_rng(seed)
    M = learn_private(group([data[i] for i in rng.integers(len(data), size=len(data))] if seed else data), iters=iters)
    return M, signed_shift(M["p_mean"][0], M["p_mean"][1], AXES, own_contrast()).tolist()
