"""Slow periodic noise shared by the clocks of one chip, and what it says about when the shots were really taken.

The processor runs a job in chunks of 100 circuits and goes round the chunk once per shot index, so two consecutive shots of ONE circuit are a whole
round apart: round = sum of the waits + n x dead time. A line at frequency f then appears at |f x round mod 1| cycles per shot, different in every chunk."""
from __future__ import annotations

import json

import numpy as np

from ..phase6.chip import ROOT, bits

CHUNK, NFFT = 100, 8192


def job(chip, run):
    r = json.loads((ROOT / f"job_{run}_ibm_{chip}.json").read_text())
    I = r.get("info", r)
    return r["meta"], (len(I["triples"]) if "triples" in I else len(I["A"]))


def wait(m):
    return m.get("tau_us", m.get("tau")) * 1e-3          # ms


def rounds(meta):
    """(sum of waits in ms, number of circuits) of every chunk. Needs the circuit list only, not the data."""
    return [(sum(wait(m) for m in meta[k:k + CHUNK]), len(meta[k:k + CHUNK])) for k in range(0, len(meta), CHUNK)]


def alias(f, dead_us, S, n):
    x = (f * 1e-3 * (S + n * dead_us * 1e-3)) % 1
    return min(x, 1 - x)


def spectra(chip, run, lo=.014, hi=.13, skip=("EZ", "EP1")):
    """Power per chunk, summed over clocks and circuits, in units of its own scatter under white noise."""
    meta, n = job(chip, run)
    z = np.load(ROOT / f"raw_{run}_ibm_{chip}.npz")
    P, k = {}, {}
    for i, m in enumerate(meta):
        if not lo <= wait(m) <= hi or m["arm"] in skip:
            continue
        y = bits(z, f"a_{i}", n).astype(float)
        s = np.arange(len(y)) - (len(y) - 1) / 2
        y = y - y.mean(0)
        y -= np.outer(s, s @ y / (s @ s))
        y /= np.maximum(y.std(0), .1)
        c = i // CHUNK
        P[c] = P.get(c, 0) + (abs(np.fft.rfft(y, NFFT, axis=0)) ** 2 / len(y)).sum(1)
        k[c] = k.get(c, 0) + n
    return [(P[c] / k[c] - 1) * k[c] ** .5 for c in sorted(P)]


def strongest(p, slow=.0125):
    """Strongest line above `slow` cycles per shot (slower drifts always dominate there)."""
    a = int(slow * NFFT)
    i = int(p[a:].argmax()) + a
    return i / NFFT, float(p[i])


def lines(chip, run, f=60., dead_us=9.55):
    meta, _ = job(chip, run)
    return [dict(n=n, waits_ms=S, predicted=alias(f, dead_us, S, n), found=strongest(p)[0], z=strongest(p)[1]) for (S, n), p in zip(rounds(meta), spectra(chip, run))]


def scan(chip, run, fs=None, dead=None, cap=30., tol=1):
    """Best frequency and dead time for all chunks of a run together (power capped so that one chunk cannot decide)."""
    meta, _ = job(chip, run)
    R, P = rounds(meta), spectra(chip, run)
    fs = np.arange(1, 130.01, .1) if fs is None else fs
    dead = np.arange(2, 60, .1) if dead is None else dead
    tot = np.zeros((len(fs), len(dead)))
    for (S, n), p in zip(R, P):
        x = (np.asarray(fs)[:, None] * 1e-3 * (S + n * np.asarray(dead)[None] * 1e-3)) % 1
        i = np.rint(np.minimum(x, 1 - x) * NFFT).astype(int)
        w = np.array([p[np.clip(i + d, 0, len(p) - 1)] for d in range(-tol, tol + 1)]).max(0)
        tot += np.minimum(w, cap)
    a, b = np.unravel_index(tot.argmax(), tot.shape)
    return dict(score=float(tot[a, b]), f=float(fs[a]), dead_us=float(dead[b]), by_f=tot.max(1))


def hum(chip, run="revival", f=60., dead_us=9.55, tol=.013, zmin=12.):
    """Measured line of every chunk if it lies within tol of the prediction and is strong, else None."""
    return [q["found"] if abs(q["found"] - q["predicted"]) < tol and q["z"] > zmin else None for q in lines(chip, run, f, dead_us)]
