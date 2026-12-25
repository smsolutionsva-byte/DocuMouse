"""SYNTHETIC. Processes with NO excited hidden qubit (or a different one) that the Phase 6/7 estimator reports as excitation; exact correlators, no sampling.

Two clocks i, j see a hidden qubit with shifts f_i, f_j (kHz). Measured: means u and the relative joint moments
    q_-(t) = E[s_i s_j*]/(u_i u_j*) - 1,     q_+(t) = E[s_i s_j]/(u_i u_j) - 1.
An estimator that looks at clocks only can depend on the process through nothing but u, q_-, q_+ (and higher joint moments of more clocks)."""
from __future__ import annotations

import numpy as np

T = np.arange(.002, .1501, .004)          # ms


def turned(t, w, k, p):
    """E exp(-i w x time excited), excited at the start with probability p, decay rate k."""
    g = k + 1j * w
    e = np.exp(-g * t)
    return 1 - p + p * (e + k * (1 - e) / g)


def excited(t, fi, fj, p=.01, T1=.2):
    a, b, k = 2 * np.pi * fi, 2 * np.pi * fj, 1 / T1
    A, B = turned(t, a, k, p), turned(t, b, k, p)
    return turned(t, a - b, k, p) / (A * B.conj()) - 1, turned(t, a + b, k, p) / (A * B) - 1


def jumps(t, fi, fj, rate=.1, T1=.2, n=200):
    """Hidden qubit starts in 0, jumps up at `rate` per ms, decays with T1 (first order in the rate)."""
    k = 1 / T1

    def g(w):
        s = k + 1j * w
        x = t[:, None] * (np.arange(n) + .5) / n
        return 1 + rate * t * (np.exp(-s * x) + k * (1 - np.exp(-s * x)) / s - 1).mean(1)
    a, b = 2 * np.pi * fi, 2 * np.pi * fj
    return g(a - b) / (g(a) * g(b).conj()) - 1, g(a + b) / (g(a) * g(b)) - 1


def joint_loss(t, rate=.7):
    """Events that scramble the phase of both clocks at once."""
    q = np.exp(rate * t) - 1
    return q + 0j, q + 0j


def clock_clock(t, J=1.):
    """ZZ coupling J (kHz) between the two clocks themselves: each mean is multiplied by cos(pi J t), the joint moments are not."""
    q = 1 / np.cos(np.pi * J * t) ** 2 - 1
    return q + 0j, q + 0j


def common_noise(t, sigma=1.):
    """Both clocks run fast or slow together by a random amount (rms sigma, kHz), constant within a shot."""
    v = (2 * np.pi * sigma * t) ** 2
    return np.exp(v) - 1 + 0j, np.exp(-v) - 1 + 0j


def template(t, fi, fj, T1=.2, p=1e-6):
    m, q = excited(t, fi, fj, p, T1)
    return m / p, q / p


CASES = {
    "hidden qubit excited, 1 %": lambda t, a, b: excited(t, a, b, .01),
    "hidden qubit in a pure superposition with 1 % weight in 1": lambda t, a, b: excited(t, a, b, .01),
    "two hidden qubits, 0.5 % each": lambda t, a, b: tuple(x + y for x, y in zip(excited(t, a, b, .005), excited(t, b, a, .005))),
    "leakage: 1 % in state 2 (shift 2f, half the lifetime)": lambda t, a, b: excited(t, 2 * a, 2 * b, .01, .1),
    "excited 1 %, but T1 is 50 us, not 200 us": lambda t, a, b: excited(t, a, b, .01, .05),
    "excited 1 %, but both shifts are 10 % larger": lambda t, a, b: excited(t, 1.1 * a, 1.1 * b, .01),
    "jumps up during the wait, 0.1 per ms": lambda t, a, b: jumps(t, a, b, .1),
    "NO excitation: joint loss 0.7 per ms": lambda t, a, b: joint_loss(t, .7),
    "NO excitation: ZZ of 1 kHz between the clocks": lambda t, a, b: clock_clock(t, 1.),
    "NO excitation: common frequency noise, 1 kHz rms": lambda t, a, b: common_noise(t, 1.)}


def decay(t, T2=.08):
    return np.exp(-t / T2)


def weights(t, noise=1.):
    """Inverse variance of the two channels for clocks of modulus decay(t), averaged over their phases."""
    return decay(t) ** 4 / noise


def apparent(q, t, fi, fj, w=None, nuisance=()):
    """Excitation reported by least squares when only `excited` (plus the given nuisance templates) is allowed. Phases of the clocks averaged out."""
    w = weights(t) if w is None else w
    X = [np.concatenate(template(t, fi, fj))] + [np.concatenate(n) for n in nuisance]
    y, W = np.concatenate(q), np.tile(w, 2)
    F = np.array([[(W * (a.conj() * b).real).sum() for b in X] for a in X])
    h = np.array([(W * (a.conj() * y).real).sum() for a in X])
    z = np.linalg.solve(F, h)
    r = y - sum(c * a for c, a in zip(z, X))
    return float(z[0]), float((W * abs(r) ** 2).sum()), float((W * abs(y) ** 2).sum())


NUISANCE = lambda t: [(t + 0j, t + 0j), (t ** 2 * 1e2 + 0j, -t ** 2 * 1e2 + 0j)]


def table(fi=16., fj=14., t=T):
    """Reported excitation with all waits, with the single most informative wait, and with the repaired fit; share of the signal the excitation model cannot explain."""
    a, b = template(t, fi, fj)
    best = int((weights(t) * (abs(a) ** 2 + abs(b) ** 2)).argmax())
    one = t[best:best + 1]
    out = []
    for name, f in CASES.items():
        q = f(t, fi, fj)
        p, left, tot = apparent(q, t, fi, fj)
        p1, l1, t1 = apparent(f(one, fi, fj), one, fi, fj)
        fixed, _, _ = apparent(q, t, fi, fj, nuisance=NUISANCE(t))
        out.append(dict(process=name, all_waits=p, one_wait=p1, repaired=fixed, unexplained=left / tot, unexplained_one=l1 / t1))
    return dict(shifts=[fi, fj], best_wait_us=float(one[0] * 1e3), rows=out)


def dark_fringe(f, p, T1=np.inf):
    """At t = 1/(2f) with equal shifts and no decay, excitation p gives q_- = q_+ = 4p(1-p)/(1-2p)^2: exactly a joint loss or a clock-clock coupling."""
    t = np.array([1 / (2 * f)])
    m, q = excited(t, f, f, p, 1e9 if np.isinf(T1) else T1)
    x = 4 * p * (1 - p) / (1 - 2 * p) ** 2
    return complex(m[0]), complex(q[0]), x, float(np.log1p(x) / t[0]), float(np.arccos(1 / np.sqrt(1 + x)) / (np.pi * t[0]))


def sample(process, fi, fj, t, shots, rng, T2=.08, seed_phase=(.3, 1.1)):
    """Shots of two clocks, bases X and Y, for the pair processes above (joint law of two +-1 outcomes from means and joint moments)."""
    qm, qp = process(t, fi, fj)
    ui, uj = (decay(t, T2) * np.exp(1j * (s + 2 * np.pi * d * t)) for s, d in zip(seed_phase, (3., -5.)))
    D, S = (ui * uj.conj() * (1 + qm)).real, (ui * uj * (1 + qp)).real
    out = []
    for c, x, y in (((D + S) / 2, ui.real, uj.real), ((D - S) / 2, ui.imag, uj.imag)):
        P = np.stack([(1 + a * x + b * y + a * b * c) / 4 for a in (1, -1) for b in (1, -1)], 1)
        out.append(np.array([rng.multinomial(shots, np.clip(v, 0, None) / np.clip(v, 0, None).sum()) for v in P]))
    return ui, uj, out
