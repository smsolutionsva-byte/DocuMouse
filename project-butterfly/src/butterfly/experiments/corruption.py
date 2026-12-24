"""Experiment B (synthetic): prediction (B1), classical recovery (B2), quantum information (B3)."""
from __future__ import annotations

from math import comb

import numpy as np
from sklearn.linear_model import LogisticRegression

from ..noise.processes import (CONTRAST, DWELL, PROCESSES, STREAK_RHO, _delta, entropy_rate, optimal_prediction, spatial)
from ..statistics.information import h2, log_loss_bits

GRID = [0, .0001, .001, .01, .05, .1, .2, .35, .5, .65, .8, .9, .95, .99, .999, 1.0]


# ---------------------------------------------------------------- B1
def _features(e, lags=20):
    n = len(e)
    cs = np.r_[0, np.cumsum(e, dtype=float)]
    t = np.arange(400, n)
    X = [e[t - k] for k in range(1, lags + 1)] + [(cs[t] - cs[t - w]) / w for w in (50, 100, 400)]
    return np.stack(X, 1).astype(np.float32), e[t], t


def b1_predict(p, kind, n, seeds, block=500):
    """Learned history predictor versus the Bayes-optimal filter for the known generating model."""
    ss = np.random.SeedSequence(seeds)
    r_train, r_test = (np.random.default_rng(s) for s in ss.spawn(2))  # independent realisations
    e0, _ = PROCESSES[kind](p, n, r_train)
    e1, truth = PROCESSES[kind](p, n, r_test)
    X0, y0, _ = _features(e0)
    X1, y1, t = _features(e1)
    base = np.clip(y0.mean(), 1 / n, 1 - 1 / n)
    const = log_loss_bits(y1, base)
    if 0 < y0.sum() < len(y0):
        mu, sd = X0.mean(0), X0.std(0) + 1e-6
        m = LogisticRegression(max_iter=300).fit((X0 - mu) / sd, y0)
        learned = log_loss_bits(y1, m.predict_proba((X1 - mu) / sd)[:, 1])
    else:
        learned = const
    oracle = log_loss_bits(y1, optimal_prediction(kind, e1, truth, p)[t], eps=1e-12)
    d = oracle - learned  # > 0 would mean the learned model beats the exact model
    b = d[: len(d) // block * block].reshape(-1, block).mean(1)
    return {"p": p, "process": kind, "observed_rate": float(y1.mean()), "constant": float(const.mean()),
            "learned": float(learned.mean()), "oracle": float(oracle.mean()), "entropy_rate": entropy_rate(kind, p),
            "marginal_entropy": h2(p), "learned_minus_oracle_advantage": float(d.mean()),
            "advantage_se": float(b.std(ddof=1) / np.sqrt(len(b)))}


# ---------------------------------------------------------------- B2
def block_distribution(kind, p, n, rho=0.5):
    """Exact P(error pattern) over n uses; patterns indexed as bit strings, first use = lowest bit."""
    pats = (np.arange(2 ** n)[:, None] >> np.arange(n)) & 1
    pr = lambda r: np.where(pats, r, 1 - r)  # noqa: E731
    if kind == "iid":
        return pats, pr(p).prod(1)
    if kind == "spatial":
        same = np.where(pats.all(1), p, 0) + np.where(~pats.any(1), 1 - p, 0)
        return pats, (1 - rho) * pr(p).prod(1) + rho * same
    if kind == "streaky":
        out = pr(p)[:, 0].astype(float)
        for i in range(1, n):
            q1 = p + STREAK_RHO * (pats[:, i - 1] - p)
            out = out * np.where(pats[:, i], q1, 1 - q1)
        return pats, out
    if kind == "gilbert_elliott":
        r, a = np.array([p - _delta(p), p + _delta(p)]), 1 / DWELL
        w = np.full((len(pats), 2), .5)
        for i in range(n):
            w = w * np.where(pats[:, i:i + 1], r, 1 - r)
            w = w * (1 - a) + w[:, ::-1] * a
        return pats, w.sum(1)
    raise ValueError(kind)


CODES = {"uncoded": (1, 0b1), "repetition5": (5, 0b11111), "spread5": (5, 0b01010)}


def b2_exact(p, kind, code):
    """Two-codeword code {0, c}: exact accuracy and information for naive, bias-aware and memory-aware decoders."""
    n, c = CODES[code]
    pats, pe = block_distribution(kind, p, n)
    idx = np.arange(2 ** n)
    p0, p1 = pe[idx], pe[idx ^ c]  # P(y | x=0), P(y | x=1)
    tot = p0 + p1
    with np.errstate(divide="ignore", invalid="ignore"):
        post = np.where(tot > 0, p1 / tot, .5)
    mi = float(1 - (0.5 * tot * h2(post)).sum())
    ham0 = pats.sum(1)
    ham1 = ((idx[:, None] ^ c) >> np.arange(n) & 1).sum(1)
    def acc(score):  # score > 0 -> decide 1; ties -> coin flip
        return float((0.5 * np.where(score > 0, p1, np.where(score < 0, p0, tot / 2))).sum())
    naive = acc(ham0 - ham1)
    aware = acc((ham0 - ham1) * (1 if p < .5 else -1 if p > .5 else 0))
    nz = pe > 0
    return {"p": p, "process": kind, "code": code, "acc_naive": naive, "acc_bias_aware": aware,
            "acc_memory_aware": acc(np.sign(np.round(p1 - p0, 15))), "mi_bits": mi,
            "block_noise_capacity_bits": float(n + (pe[nz] * np.log2(pe[nz])).sum()), "iid_capacity_bits": n * (1 - h2(p))}


def b2_monte_carlo(p, kind, code, blocks, seed):
    """Independent simulation of the same quantity, as a check on the exact enumeration."""
    n, c = CODES[code]
    s_sig, s_noise = np.random.SeedSequence(seed).spawn(2)
    x = np.random.default_rng(s_sig).integers(0, 2, blocks)
    rng = np.random.default_rng(s_noise)
    if kind == "spatial":
        e = spatial(p, blocks, n, .5, rng)
    else:
        gap = 0 if kind == "iid" else 400  # separate blocks so they are effectively independent
        L = n + gap
        chunks, left = [], blocks
        while left > 0:
            m = min(left, 4000)
            chunks.append(PROCESSES[kind](p, m * L, rng)[0].reshape(m, L)[:, :n])
            left -= m
        e = np.concatenate(chunks)
    ye = (e << np.arange(n)).sum(1) ^ (x * c)
    _, pe = block_distribution(kind, p, n)
    post = pe[ye ^ c] - pe[ye]
    dec = np.where(np.abs(post) < 1e-15, rng.integers(0, 2, blocks), post > 0)
    return float((dec == x).mean()), float(e.mean())


def binomial_failure(d, p):
    return float(sum(comb(d, k) * p ** k * (1 - p) ** (d - k) for k in range((d + 1) // 2, d + 1)))


__all__ = ["GRID", "b1_predict", "b2_exact", "b2_monte_carlo", "binomial_failure", "CONTRAST"]
