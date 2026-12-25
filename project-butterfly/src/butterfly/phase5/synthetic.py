"""SYNTHETIC worlds with known hidden variables, to find out where the two-shot bound holds and where it is blind."""
from __future__ import annotations

import numpy as np

from . import bounds as B
from . import shots as S


def frequency(N, rng, rate=.06, drift=.1, levels=(-20., 0., 20.)):
    """Hidden telegraph noise plus drift, one value per sweep."""
    s = np.empty(N, int)
    s[0] = 0
    for t in range(1, N):
        s[t] = rng.integers(len(levels)) if rng.random() < rate else s[t - 1]
    return np.array(levels)[s] + np.cumsum(rng.normal(0, drift / 5, N))


def truth(th, f):
    e = .5 * th[1] * np.exp(-(S.IDLE / np.exp(th[0])) ** th[5])
    a = 2e-3 * np.pi * f[:, None] * S.IDLE + th[4]
    return np.clip(np.hstack([th[2] + e * np.sin(a), th[3] + e * np.cos(a)]), S.CLIP, 1 - S.CLIP)


def logistic_uniform(n, rng):
    """Chaotic sequence with uniform marginal: the tent map in disguise, computed from a random binary expansion so that
    rounding does not collapse it. u_{t+1} is a deterministic function of u_t."""
    b = rng.integers(0, 2, n + 60).astype(np.int8)
    w = .5 ** np.arange(1, 51)
    return np.array([b[t:t + 50] @ w for t in range(n)])


def world(name, N, th, rng):
    """Returns outcomes and the entropy that remains for someone who knows the hidden variable."""
    f = frequency(N, rng)
    p = truth(th, f)
    if name == "telegraph":                             # everything the tracker assumes
        pass
    elif name == "unmodelled slow":                     # a second slow variable that the tracker knows nothing about
        x = np.sign(np.sin(np.arange(N) * 2 * np.pi / 170.))[:, None] * np.where(np.arange(66) % 4 < 2, 1, -1)
        p = np.clip(p + .08 * x, S.CLIP, 1 - S.CLIP)
    elif name == "fast":                                # a new value for every shot: a sensor would help, pairs do not show it
        x = np.where(rng.random(p.shape) < .5, 1., -1.) * np.minimum(p, 1 - p) * .8
        p = p + x
    elif name == "deterministic, pseudorandom":         # outcome fixed in advance by a generator
        return (rng.random(p.shape) < p).astype(np.int8), 0.
    elif name == "deterministic, chaotic":              # outcome fixed by a chaotic map running across the shots
        u = logistic_uniform(p.size, rng).reshape(p.shape)
        y = np.empty(p.shape, np.int8)
        y[:, S.ORDER] = u < p[:, S.ORDER]
        return y, 0.
    elif name == "avoids repeats":                      # detector memory: each circuit tends not to repeat its last outcome
        y = np.empty(p.shape, np.int8)
        y[0] = rng.random(66) < p[0]
        for t in range(1, N):
            y[t] = rng.random(66) < np.clip(p[t] - .1 * (y[t - 1] - p[t - 1]), 0, 1)
        return y, None
    return (rng.random(p.shape) < p).astype(np.int8), float(B.h2(p)[:].mean())


WORLDS = ["telegraph", "unmodelled slow", "fast", "deterministic, pseudorandom", "deterministic, chaotic", "avoids repeats"]


def evaluate(job):
    name, seed, N, th, cfg = job
    rng = np.random.default_rng(seed)
    y, H = world(name, N, np.array(th), rng)
    tr = S.Tracker(np.array(th), cfg["tracker"])
    w = slice(cfg["burn"], N - cfg["burn"])
    a, c = tr.causal(y).astype(float), S.crossfit(tr, y, cfg["folds"]).astype(float)
    C = [float(B.pair_excess(y, c, l)[w].mean()) for l in (1, 2, 3)]
    ca = np.clip(a, S.CLIP, 1 - S.CLIP)
    r = ((y - ca) / np.sqrt(ca * (1 - ca)))[w][:, S.ORDER].ravel()
    loss = float(S.bits(y, c)[w].mean())
    return {"world": name, "seed": seed, "causal": float(S.bits(y, a)[w].mean()), "cross": loss, "pair": C,
            "bound": loss - float(np.log2(1 + max(C[0], 0))), "truth": H,
            "next_shot": float((r[1:] * r[:-1]).mean()), "triple_shot": float((r[2:] * r[1:-1] * r[:-2]).mean()), "n": len(r)}
