"""Checks added after the confirmatory run, to attack its conclusions. Nothing here is confirmatory."""
from __future__ import annotations

import json

import numpy as np

from . import common as C
from . import leftover as L
from . import measure as M
from . import run as R
from . import shots as S


def learner_power(job):
    """SYNTHETIC positive control for T5: outcomes are redrawn from the tracker's own forecasts, plus a small planted dependence on the
    previous outcome (shift of the logit by a). Can the learner find it, and how much could be found at best?"""
    qubit, a, c = job
    rng = np.random.default_rng([c["seed"], int(1000 * a)])
    real = M.read

    def fake(q, s, cfg):
        y, z = real(q, s, cfg)
        p = z["causal"][:, S.ORDER].ravel()
        u, out, prev = rng.random(p.size), np.empty(p.size, np.int8), 0.
        t = np.log(p / (1 - p))
        P = np.empty(p.size)
        for i in range(p.size):
            P[i] = 1 / (1 + np.exp(-t[i] - a * prev))
            out[i] = u[i] < P[i]
            prev = 1. if out[i] else -1.
        y2 = np.empty_like(y)
        y2[:, S.ORDER] = out.reshape(-1, 66)
        fake.best[s] = float(S.bits(out, p).mean() - S.bits(out, P).mean())
        return y2, z
    fake.best = {}
    M.read = fake
    try:
        trees, info = L.train(qubit, c | {"calibration_sessions": [0, 1, 2]}, (qubit,))
        s = L.score(trees, qubit, 5, c, (qubit,))
    finally:
        M.read = real
    return {"planted_logit": a, "gain_found": 1 - s[1] / s[0], "gain_available": fake.best[5] / s[0], **info}


def persistence(c):
    """If the slow influence decays between sweeps, the excess within a shot is larger than one sweep later. Geometric extrapolation
    from lags 1-3 back to lag 0, on session means."""
    out = {}
    d = {0: R_metrics("develop"), **{int(k): v for k, v in R_metrics("test").items()}}
    for q, v in d.items():
        e = np.array([v["pair_excess"][str(l)]["estimate"] for l in (1, 2, 3)])
        up = v["pair_excess"]["1"]["high95"]
        k = np.polyfit([1, 2, 3], np.log(np.maximum(e, 1e-6)), 1)
        z = float(np.exp(k[1]))
        a, b = v["loss"]["causal"]["estimate"], v["loss"]["cross"]["estimate"]
        ratio = max(z / max(e[0], 1e-6), 1.)
        out[str(q)] = {"excess_lag0": z, "decay_per_sweep": float(np.exp(k[0])), "ceiling_with_lag0": float((a - b + np.log2(1 + ratio * up)) / a)}
    return out


def R_metrics(n):
    return json.loads((R.OUT / n / "metrics.json").read_text())


# ------------------------------------------------ F1: replication of the shared phase noise on untouched sweeps
def _window(job):
    """Cross-fitted forecasts for later sweeps of the same sessions, which T4 never used."""
    q, s, c, th, a, b = job
    p = M.store(q, s).with_name(f"rep_q{q}_s{s:02d}.npz")
    if not p.exists():
        y = S.load(q, s, b)[a:]
        np.savez_compressed(p, y=y, cross=np.round(S.crossfit(S.Tracker(np.array(th), c["tracker"]), y, c["folds"]) * 65535).astype(np.uint16))


def neighbour_share(a, b):
    """Shared phase noise between a shot of one qubit and the shot of the other qubit one idle time (285 us) later, same basis."""
    (ya, qa, tha, ta), (yb, qb, thb, tb) = a, b
    i = np.r_[np.arange(32), np.arange(33, 65)]
    j = i + 1
    k = 2 * np.sqrt(S.IDLE[i % 33] * S.IDLE[j % 33]) / np.sqrt(ta * tb)
    va, vb = (qa * (1 - qa))[:, i], (qb * (1 - qb))[:, j]
    m = C.phase_slope(qa, tha)[:, i] * C.phase_slope(qb, thb)[:, j] * k
    return float((m * (ya - qa)[:, i] * (yb - qb)[:, j] / va / vb).sum()), float((m * m / (va * vb)).sum())


def _rep(job):
    s, c, cal = job
    w = slice(c["burn"], -c["burn"])
    a = {}
    for q in (0, 2, 4):
        z = np.load(M.store(q, s).with_name(f"rep_q{q}_s{s:02d}.npz"))
        a[q] = (z["y"][w].astype(float), np.clip(z["cross"][w] / 65535., S.CLIP, 1 - S.CLIP), cal["theta"][str(q)], cal["Tphi_us"][str(q)])
    out = {}
    for i, j in ((0, 2), (0, 4), (2, 4)):
        n1, n2 = neighbour_share(a[i], a[j]), neighbour_share(a[j], a[i])
        out[f"{i}-{j}"] = [*C.share(*a[i], *a[j]), *C.share(*a[i], *a[j], shift=1), n1[0] + n2[0], n1[1] + n2[1]]
    return out


def replicate(c, window=(10000, 15000)):
    cal = R_metrics("calibrate")
    ses = R.sessions(c)
    R.pool(_window, [(q, s, c, cal["theta"][str(q)], *window) for q in (0, 2, 4) for s in ses])
    r = R.pool(_rep, [(s, c, cal) for s in ses])
    f = lambda m: m[0] / m[1]
    return {"window": list(window)} | {k: {n: R.boot(np.array([d[k][i:i + 2] for d in r]), c, f) for n, i in (("same_shot", 0), ("next_sweep", 2), ("next_idle_time_285us", 4))}
                                       for k in r[0]}


# ------------------------------------------------ what kind of link is it?
def _mechanism(job):
    """Normal equations of the residual product of two qubits on three patterns:
      phase     slope_a * slope_b * 2t/sqrt(Ta Tb)        shared phase noise
      coupling  signal_a * signal_b * (t / 30 us)^2       constant ZZ coupling: covariance sin^2(theta) <A><B> with theta = coupling * t
      readout   sqrt(v_a v_b)                             read-out cross-talk or a shared detector disturbance"""
    s, c, cal, rep = job
    w = slice(c["burn"], -c["burn"])
    a = {}
    for q in (0, 2, 4):
        if rep:
            z = np.load(M.store(q, s).with_name(f"rep_q{q}_s{s:02d}.npz"))
            y, p = z["y"][w].astype(float), np.clip(z["cross"][w] / 65535., S.CLIP, 1 - S.CLIP)
        else:
            y, z = M.read(q, s, c)
            y, p = y[w].astype(float), z["cross"][w]
        th = cal["theta"][str(q)]
        a[q] = (y - p, p * (1 - p), C.phase_slope(p, th), p - np.repeat([th[2], th[3]], 33), cal["Tphi_us"][str(q)])
    t, out = np.tile(S.IDLE, 2), {}
    for i, j in ((0, 2), (0, 4), (2, 4)):
        A, B = a[i], a[j]
        v = A[1] * B[1]
        x = [A[2] * B[2] * 2 * t / np.sqrt(A[4] * B[4]), A[3] * B[3] * (t / 30) ** 2, np.sqrt(v)]
        r = A[0] * B[0]
        out[f"{i}-{j}"] = np.r_[[(u * z / v).sum() for u in x for z in x], [(u * r / v).sum() for u in x]].tolist()
    return out


def mechanism(c):
    cal, out = R_metrics("calibrate"), {}
    r = {rep: R.pool(_mechanism, [(s, c, cal, rep) for s in R.sessions(c)]) for rep in (False, True)}
    for k in r[False][0]:
        for n, X in (("first_window", [d[k] for d in r[False]]), ("replication_window", [d[k] for d in r[True]]), ("both", np.add([d[k] for d in r[False]], [d[k] for d in r[True]]))):
            out.setdefault(k, {})[n] = {m: R.boot(np.array(X), c, lambda z, e=e: np.linalg.solve(z[:9].reshape(3, 3), z[9:])[e]) for e, m in enumerate(("phase", "coupling", "readout"))}
    return out


def calibration_slope(job):
    """Slope of outcomes on forecasts: below 1 the smoother is overconfident, above 1 too cautious."""
    q, s, c = job
    y, z = M.read(q, s, c)
    p = z["cross"][c["burn"]:-c["burn"]]
    d = p - p.mean(0)
    return float((d * y[c["burn"]:-c["burn"]]).sum() / (d * d).sum())


def partial(job):
    """Model-based value of a fast sensor that sees a share of the dephasing: share of the smoother's own entropy removed."""
    q, s, c, th, tphi, g = job
    p = M.read(q, s, c)[1]["cross"]
    return 1 - C.known_kicks(p, th, tphi, g) / C.known_kicks(p, th, tphi, 0.)


def fast_sensor_value(c):
    cal = R_metrics("calibrate")
    return {str(q): {str(g): float(np.mean(R.pool(partial, [(q, s, c, cal["theta"][str(q)], cal["Tphi_us"][str(q)], g) for s in R.sessions(c)[::10]])))
                     for g in (.0175, .03, .3, 1.)} for q in (0, 2, 4)}


def main(c):
    return {"mechanism": mechanism(c), "label": "post hoc", "learner_power_SYNTHETIC": R.pool(learner_power, [(0, a, c) for a in (0., .02, .05)]), "persistence": persistence(c), "fast_sensor_value_model": fast_sensor_value(c),
            "calibration_slope": {str(q): R.boot(np.array(R.pool(calibration_slope, [(q, s, c) for s in R.sessions(c)]))[:, None], c, lambda m: m[0]) for q in (0, 2, 4)}}
