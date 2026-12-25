"""SYNTHETIC: does choosing the next wait with Bayes' rule save shots when the shifts are unknown? Same evidence process for every policy:
E = average over prior draws (p, f_1..f_d) of prod_t (1 + p S(y_t; wait_t, f)). Under 'no hidden excitation' every factor has mean one whatever
the policy did before, so stopping at E > 1 / alpha keeps the false-alarm rate below alpha. The readers' own clocks are taken as known."""
from __future__ import annotations

from itertools import product

import numpy as np

from . import theory as T

WAITS = np.geomspace(.004, .1, 12)


def laws(f, t, C0=.95, T2=.12, T1=.2):
    """P(1) without and with the excitation, dark-fringe axis. f: (..., readers); t: waits. Returns a (waits), b (..., waits, readers)."""
    C, s = C0 * np.exp(-t / T2), 1 / T1 + 2j * np.pi * f[..., None, :]
    e = np.exp(-s * t[:, None])
    return .5 * (1 - C), .5 * (1 - C[:, None] * (e + (1 - e) / (T1 * s)).real)


def simulate(policy, p, d=3, runs=200, batch=50, limit=400000, particles=1200, spread=.5, centre=13., alpha=.00135, seed=0):
    rng = np.random.default_rng(seed)
    Y = np.array(list(product((0, 1), repeat=d)))
    draw = lambda n: centre * np.exp(spread * rng.normal(size=(n, d)))
    F, q = draw(particles), np.exp(rng.uniform(np.log(.002), np.log(.06), particles))
    a, B = laws(F, WAITS)
    u = (B - a[:, None])[..., None, :] * ((Y[None] - a[:, None, None]) / (a * (1 - a))[:, None, None])         # particle, wait, pattern, reader
    S = np.prod(1 + u, -1) - 1 - u.sum(-1)
    L = np.log(np.maximum(1 + q[:, None, None] * S, 1e-6))
    I = T.information((B - a[:, None]) ** 2 / (a * (1 - a))[:, None])                                         # particle, wait
    f = draw(runs)
    _, b = laws(f, WAITS)
    I0 = T.information((b - a[:, None]) ** 2 / (a * (1 - a))[:, None])
    P0 = np.prod(np.where(Y[None], a[:, None, None], 1 - a[:, None, None]), -1)
    P1 = np.prod(np.where(Y[None, None], b[:, :, None], 1 - b[:, :, None]), -1)
    law = (1 - p) * P0 + p * P1                                                                              # run, wait, pattern
    law /= law.sum(-1, keepdims=True)
    w, stop, live = np.zeros((runs, particles)), np.full(runs, limit), np.arange(runs)
    n = 0
    while n < limit and len(live):
        m = min(max(batch, n // 20), limit - n)   # looks get rarer as time goes on
        n += m
        if policy == "uniform":
            k = rng.integers(len(WAITS), size=len(live))
        elif policy == "fixed":
            k = np.full(len(live), int(np.median(I, 0).argmax()))
        elif policy == "oracle":
            k = I0[live].argmax(1)
        else:
            g = np.exp(w[live] - w[live].max(1, keepdims=True))
            k = (g @ np.log(I) / g.sum(1, keepdims=True)).argmax(1)
        N = np.array([rng.multinomial(m, law[r, j]) for r, j in zip(live, k)])
        w[live] += np.einsum("ry,ryp->rp", N, L[:, k].transpose(1, 2, 0))
        top = w[live].max(1)
        E = top + np.log(np.exp(w[live] - top[:, None]).mean(1))
        done = E > np.log(1 / alpha)
        stop[live[done]] = n
        live = live[~done]
    return {"policy": policy, "p": p, "readers": d, "mean": float(stop.mean()), "median": float(np.median(stop)), "se": float(stop.std() / runs ** .5), "unfinished": int(len(live)), "runs": runs}


def table(d=3):
    rows = [simulate(k, p, d, seed=1) for p in (.01, .03) for k in ("uniform", "fixed", "adaptive", "oracle")]
    null = [simulate(k, 0., d, runs=1000, limit=5000, particles=400, seed=2) for k in ("adaptive",)]
    return {"rows": rows, "null": [{"policy": r["policy"], "false_alarms": 1000 - r["unfinished"], "runs": 1000, "shots": 5000} for r in null]}
