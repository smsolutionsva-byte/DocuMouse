"""How much could a sensor add, and how many shots would show it? Formulas for EXPERIMENTAL_PROPOSAL.md, checked on synthetic data.

Model: one qubit, Ramsey at mid-fringe, P(1) = 1/2 + V/2 sin(phi). The phase phi is a stationary process with standard deviation
`sd` (rad) and correlation time `tau` in shots. A sensor explains a share r2 of whatever phase the qubit's own past leaves open.
"""
from __future__ import annotations

import numpy as np
from scipy.stats import nct, norm
from scipy.stats import t as student

LN2 = np.log(2)


def left_by_history(sd, tau, V=.9):
    """Phase variance still unknown before the next shot, for the best use of all earlier outcomes (Kalman steady state).
    One mid-fringe shot carries Fisher information V^2 about the phase."""
    a2 = np.exp(-2 / tau)
    q, i = (1 - a2) * sd ** 2, V ** 2
    # P = a2 P / (1 + i P) + q   ->   i P^2 + (1 - a2 - i q) P - q = 0
    b = 1 - a2 - i * q
    return (-b + np.sqrt(b * b + 4 * i * q)) / (2 * i)


def gain_bits(sd, tau, V=.9, r2=1.):
    """Log loss per shot that the sensor removes beyond history (small-phase formula)."""
    return V ** 2 * r2 * left_by_history(sd, tau, V) / (2 * LN2)


def shots(bits, alpha=.01 / 6, power=.9):
    """Independent shots for a one-sided test. Log-likelihood ratio per shot: mean D, variance 2 D, D in nats."""
    return float((norm.isf(alpha) + norm.ppf(power)) ** 2 * 2 / (bits * LN2))


def blocks(effect_over_sd, alpha=.01 / 6, power=.9):
    """Independent blocks for a one-sided t test when the gain varies between blocks."""
    n = 3
    while nct.sf(student.isf(alpha, n - 1), n - 1, effect_over_sd * np.sqrt(n)) < power:
        n += 1
    return n


def event_bits(dp, step=1., decay=2., p0=.5, n=50):
    """Bits per tagged radiation event if P(1) jumps by dp and recovers exponentially; n shots, `step` apart, `decay` in the same unit."""
    p = p0 + dp * np.exp(-step * np.arange(n) / decay)
    k = lambda a, b: a * np.log2(a / b)
    return float((k(p, p0) + k(1 - p, 1 - p0)).sum())


def guess_limit(S, quantum=True):
    """Highest probability with which anyone holding information from before the measurement (a sensor reading included) could guess one party's
    outcome, for an average CHSH value S, freely chosen settings and no signalling. `quantum`: quantum theory is also assumed
    (Pironio et al. 2010); otherwise only no signalling is, which is the relevant case for a theory beyond quantum mechanics."""
    return .5 + .5 * np.sqrt(max(2 - S ** 2 / 4, 0)) if quantum else 1.5 - S / 4


def simulate(sd, tau, V, n, chains, seed):
    """SYNTHETIC. Log loss of the exact history filter minus log loss when the phase is known, per shot."""
    rng = np.random.default_rng(seed)
    g = np.linspace(-5 * sd, 5 * sd, 81)
    a, s = np.exp(-1 / tau), sd * np.sqrt(1 - np.exp(-2 / tau))
    K = np.exp(-.5 * ((g[None] - a * g[:, None]) / s) ** 2)
    K /= K.sum(1, keepdims=True)
    f = np.clip(.5 + .5 * V * np.sin(g), 1e-9, 1)
    w = np.exp(-.5 * (g / sd) ** 2)
    w = np.tile(w / w.sum(), (chains, 1))
    x, d = rng.normal(0, sd, chains), np.zeros((n, chains))
    burn = min(n // 4, int(20 * tau))
    for t in range(n):
        q = .5 + .5 * V * np.sin(x)
        p = w @ f
        y = rng.random(chains) < q
        d[t] = np.log2(np.where(y, q / p, (1 - q) / (1 - p)))
        w = (w * np.where(y[:, None], f, 1 - f)) @ K
        w /= w.sum(1, keepdims=True)
        x = a * x + s * rng.normal(size=chains)
    m = d[burn:].mean(0)
    return {"bits": float(m.mean()), "se": float(m.std(ddof=1) / np.sqrt(chains))}


def table(c):
    sds, taus, V = (.03, .1, .3), (.3, 1, 10, 100, 1000, 10_000), .9
    out = {"visibility": V, "alpha_one_sided": .01 / 6, "power": .9, "grid": []}
    for sd in sds:
        for tau in taus:
            b = gain_bits(sd, tau, V)
            out["grid"].append({"phase_sd_rad": sd, "correlation_shots": tau, "share_of_phase_variance_left_by_history": left_by_history(sd, tau, V) / sd ** 2,
                                "gain_bits_perfect_sensor": b, "independent_shots": shots(b), "gain_bits_sensor_r2_0.3": .3 * b, "independent_shots_r2_0.3": shots(.3 * b)})
    out["simulation_check_synthetic"] = [{"phase_sd_rad": sd, "correlation_shots": tau, "formula": gain_bits(sd, tau, V), **simulate(sd, tau, V, n, 800, c["seed"])}
                                         for sd, tau, n in ((.3, .3, 1000), (.3, 10, 1500), (.3, 100, 3000), (.1, 10, 1500))]
    out["smallest_effect"] = {"bits": 1e-3, "phase_sd_rad_fast_noise": float(np.sqrt(2 * LN2 * 1e-3) / V), "independent_shots": shots(1e-3)}
    out["blocks_needed"] = {str(e): blocks(e) for e in (.5, .75, 1., 1.5, 2.)}
    # radiation events: shots 12.5 us apart and a 25 us recovery, the figures given by Castelli et al. for the phase measurement
    out["radiation"] = [{"jump_in_p": d, "bits_per_event": event_bits(d, 12.5, 25.), "events_needed": shots(event_bits(d, 12.5, 25.)),
                         "bits_per_shot_averaged_over_all_shots": event_bits(d, 12.5, 25.) * 12.5e-6 / 60} for d in (.02, .05, .1, .2)]
    out["bell_guess_limit"] = [{"S": s, "quantum": float(guess_limit(s)), "no_signalling_only": float(guess_limit(s, False)), "min_entropy_bits_quantum": float(-np.log2(guess_limit(s)))}
                               for s in (2., 2.0747, 2.22, 2.42, 2 * np.sqrt(2))]
    return out
