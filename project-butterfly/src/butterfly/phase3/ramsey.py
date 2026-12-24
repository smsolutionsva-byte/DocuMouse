"""Adaptive prediction of individual qubit outcomes while the qubit frequency changes (NPL Ramsey record, Zenodo 24310750).

100 experiments in about 14 h; each repeats 20 000 times a sweep of 33 idle times x 3 bases (99 outcomes, about 9.4 ms).
Task: predict every X and Y outcome of the next block of sweeps from outcomes of earlier blocks only. No environmental
telemetry was recorded, so this measures *temporal* predictability caused by classical frequency changes.

All predictors are causal.
"""
from __future__ import annotations

import time

import numpy as np
from scipy.optimize import minimize

from ..runinfo import data_dir

RAW = "npl_ramsey2026/raw_measurements.h5"
QUBITS = {0: 0, 2: 1, 4: 2}
IDLE = np.arange(33) * 64 / 30.0          # us


def blocks(qubit, w):
    """(100, 20000/w, 66) counts out of w sweeps: X at 33 idle times, then Y."""
    p = data_dir() / "processed" / "npl_ramsey2026" / f"q{qubit}_w{w}.npy"
    if not p.exists():
        import h5py
        p.parent.mkdir(parents=True, exist_ok=True)
        with h5py.File(data_dir() / "raw" / RAW) as f:
            d = f["measurements/outcomes"]
            y = [np.asarray(d[e, :, :2, QUBITS[qubit], :]).reshape(33, 2, -1, w).sum(-1) for e in range(d.shape[0])]
        np.save(p, np.stack(y).transpose(0, 3, 2, 1).reshape(len(y), -1, 66).astype(np.uint8))
    return np.load(p)


# ---------------------------------------------------------------- physics
def grid(cfg):
    m = cfg["fmax_khz"]
    return np.arange(-m, m + cfg["df_khz"] / 2, cfg["df_khz"])


def table(theta, f):
    """P(outcome 1) for each frequency (kHz): (len(f), 66)."""
    lt2, v, ox, oy, phi = theta
    e = .5 * v * np.exp(-IDLE / np.exp(lt2))
    a = 2e-3 * np.pi * np.asarray(f)[:, None] * IDLE + phi
    return np.clip(np.hstack([ox + e * np.sin(a), oy + e * np.cos(a)]), .01, .99)


def loglik(P, c, w):
    return c @ np.log(P).T + (w - c) @ np.log1p(-P).T


def fit_static(c, w, f):
    """Coherence time, visibility and offsets from the calibration sessions; the frequency of each block is free."""
    c = c.reshape(-1, c.shape[-1])
    c = c[:: max(1, len(c) // 1500)].astype(float)
    q = np.clip(c / w, 1e-9, 1 - 1e-9)
    sat = (c * np.log(q) + (w - c) * np.log1p(-q)).sum(1)

    def dev(th):
        if not (.2 < th[1] < 1.05 and 1 < th[0] < 7 and .3 < th[2] < .7 and .3 < th[3] < .7):
            return 1e6
        return float(np.mean(sat - loglik(table(th, f), c, w).max(1)))
    r = min((minimize(dev, [np.log(t), .85, .49, .49, 0.], method="Nelder-Mead", options={"maxiter": 220}) for t in (40, 110)),
            key=lambda r: r.fun)
    return r.x


# ---------------------------------------------------------------- scoring
def bits(c, p, w):
    """Mean log loss per outcome, in bits, for every (session, block)."""
    p = np.clip(p, 1e-3, 1 - 1e-3)
    return -(c * np.log2(p) + (w - c) * np.log2(1 - p)).mean(-1) / w


# ---------------------------------------------------------------- predictors; c is (S, B, 66), output (S, B, 66)
def fixed(c, w, cal):
    return np.broadcast_to(cal.mean((0, 1)) / w, c.shape)


def shrink(p, cal, w, n, k=2.):
    m = cal.mean((0, 1)) / w
    return (p * w * n + k * m) / (w * n + k)


def online(c, w, cal, half):
    """Exponentially forgotten counts for each of the 66 settings (model-free online learning)."""
    g = .5 ** (1 / half)
    m = cal.mean((0, 1)) / w
    a, n = np.tile(2 * m, (len(c), 1)), 2.
    out = np.empty(c.shape)
    for b in range(c.shape[1]):
        out[:, b] = a / n
        a = g * a + c[:, b] + (1 - g) * 2 * m
        n = g * n + w + (1 - g) * 2
    return out


def changepoint(c, w, cal, hazard, rmax):
    """Bayesian online change-point detection (Adams & MacKay) with 66 conjugate Beta-binomial settings."""
    from scipy.special import betaln
    S, B, K = c.shape
    m = np.clip(cal.mean((0, 1)) / w, .05, .95)
    a0, b0 = 2 * m, 2 * (1 - m)
    a = np.tile(a0, (S, rmax, 1))
    b = np.tile(b0, (S, rmax, 1))
    lr = np.full((S, rmax), -np.inf)
    lr[:, 0] = 0
    out = np.empty(c.shape)
    runlen = np.empty((S, B))
    for i in range(B):
        r = np.exp(lr - lr.max(1, keepdims=True))
        r /= r.sum(1, keepdims=True)
        out[:, i] = np.einsum("sr,srk->sk", r, a / (a + b))
        runlen[:, i] = r @ np.arange(rmax)
        x = c[:, i][:, None]
        live = lr > lr.max(1, keepdims=True) - 25
        l = np.where(live, (betaln(a + x, b + w - x) - betaln(a, b)).sum(-1), -np.inf)
        j = np.log(r + 1e-300) + l
        tot = np.logaddexp.reduce(j, 1)
        new = np.empty_like(lr)
        new[:, 1:] = j[:, :-1] + np.log1p(-hazard)
        new[:, -1] = np.logaddexp(new[:, -1], j[:, -1] + np.log1p(-hazard))
        new[:, 0] = tot + np.log(hazard)
        lr = new - tot[:, None]
        a = np.concatenate([np.broadcast_to(a0, (S, 1, K)), a[:, :-1] + x], 1)
        b = np.concatenate([np.broadcast_to(b0, (S, 1, K)), b[:, :-1] + w - x], 1)
    return out, runlen


def bayes(c, w, f, P, drift, jump, memory=0., half=200.):
    """Grid filter on the qubit frequency; returns predictions, most likely frequency and per-block surprise (nats).

    Between blocks the frequency stays (with a small random walk), or jumps with probability `jump`. A jump lands
    anywhere on the grid or, with weight `memory`, on frequencies that this session has already visited (recurrent
    changes such as charge parity or a two-level defect). memory=0 is the plain Bayesian estimator.
    """
    S, B, _ = c.shape
    G = len(f)
    k = np.exp(-.5 * ((f[:, None] - f[None]) / max(drift, 1e-6)) ** 2)
    k /= k.sum(1, keepdims=True)
    lp, lq = np.log(P).T, np.log1p(-P).T
    q = np.full((S, G), 1 / G)
    occ, tot, g = np.zeros((S, G)), 0., .5 ** (1 / half)
    out, mode, surprise = np.empty(c.shape), np.empty((S, B)), np.empty((S, B))
    for i in range(B):
        out[:, i] = q @ P
        L = c[:, i] @ lp + (w - c[:, i]) @ lq
        top = L.max(1, keepdims=True)
        p = q * np.exp(L - top)
        z = p.sum(1, keepdims=True)
        surprise[:, i] = -(np.log(z) + top)[:, 0]
        p /= z
        mode[:, i] = f[p.argmax(1)]
        occ, tot = g * occ + p, g * tot + 1
        target = 1 / G if memory == 0 else (1 - memory) / G + memory * (occ @ k) / tot
        q = (1 - jump) * (p @ k) + jump * target
    return out, mode, surprise


def experts(c, w, preds, share):
    """Causal mixture of predictors with fixed-share weights (Herbster & Warmuth): it can return to any member later."""
    S, B, _ = c.shape
    K = len(preds)
    ll = np.stack([-bits(c, p, w) * w * c.shape[2] * np.log(2) for p in preds], -1)      # nats per block
    q = np.full((S, K), 1 / K)
    W = np.empty((S, B, K))
    for i in range(B):
        W[:, i] = q
        p = q * np.exp(ll[:, i] - ll[:, i].max(1, keepdims=True))
        p /= p.sum(1, keepdims=True)
        q = (1 - share) * p + share / K
    return sum(W[..., k][..., None] * preds[k] for k in range(K)), W


# ---------------------------------------------------------------- experiment
def session_losses(job):
    """All predictors on a few sessions of one qubit; returns {name: (sessions, blocks) bits per outcome}."""
    qubit, sess, cfg = job
    w = cfg["sweeps_per_block"]
    raw = blocks(qubit, w)
    cal = raw[:cfg["calibration_sessions"]].astype(float)
    c = raw[sess].astype(float)
    prev = raw[[s - 1 for s in sess]].astype(float)
    f = grid(cfg)
    th = np.array(cfg["theta"][str(qubit)])
    P = table(th, f)
    out, sec = {}, {}

    def add(name, fun):
        t = time.perf_counter()
        p = fun()
        sec[name] = (time.perf_counter() - t) / (c.shape[0] * c.shape[1])
        out[name] = bits(c, p, w)
        return p
    add("fixed", lambda: fixed(c, w, cal))
    add("periodic", lambda: periodic_prev(c, prev, w, cal, cfg["periodic"]["every"], cfg["periodic"]["use"]))
    fast = add("online", lambda: online(c, w, cal, cfg["online_half"]))
    slow = online(c, w, cal, cfg["online_half_slow"])
    add("change_point", lambda: changepoint(c, w, cal, cfg["change_point"]["hazard"], cfg["change_point"]["rmax"])[0])
    b0 = cfg["bayes"]
    add("bayes", lambda: bayes(c, w, f, P, b0["drift"], b0["jump"])[0])
    b1 = cfg["bayes_memory"]
    bm, mode, surprise = bayes(c, w, f, P, b1["drift"], b1["jump"], b1["memory"], b1["half"])
    add("bayes_memory", lambda: bm)
    add("bayes_memory_guarded", lambda: experts(c, w, [bm, fast, slow], cfg["share"])[0])
    return sess, out, sec, mode[:, ::10], surprise.mean(1)


def periodic_prev(c, prev, w, cal, every, use):
    out = np.empty(c.shape)
    x = np.concatenate([prev[:, -use:], c], 1)
    cs = np.concatenate([np.zeros((len(c), 1, c.shape[2])), x.cumsum(1)], 1)
    for b in range(0, c.shape[1], every):
        out[:, b:b + every] = ((cs[:, b + use] - cs[:, b]) / (w * use))[:, None]
    return shrink(out, cal, w, use)


def calibrate(qubit, cfg):
    """Coherence time, visibility, offsets and quadrature angle from the first sessions of this qubit, then frozen."""
    return fit_static(blocks(qubit, 20)[:cfg["calibration_sessions"]], 20, grid(cfg))
