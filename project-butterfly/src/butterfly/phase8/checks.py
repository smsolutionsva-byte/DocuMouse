"""Attempts to kill the joint-loss explanation, and to find what else could make it."""
from __future__ import annotations

import json

import numpy as np

from ..phase6.chip import ROOT, bits, clock
from . import cowitness as W
from . import idle as I
from . import mains as M


def energy(chip, run="zz"):
    """Do two qubits at distance 2 lose their ENERGY together? Both in a superposition, read at the end; joint decay at `rate` per ms gives cov = rate t e^(-2t/T1)."""
    r = json.loads((ROOT / f"job_{run}_ibm_{chip}.json").read_text())
    z = np.load(ROOT / f"raw_{run}_ibm_{chip}.npz")
    p = json.loads((ROOT / f"props_{run}_ibm_{chip}.json").read_text())["qubits"]
    T = r.get("info", r)["triples"]
    T1 = np.array([[{d["name"]: d["value"] for d in p[q[c]]}.get("T1", 150.) * 1e-3 for q in T] for c in (0, 2)])
    out = {}
    for partner in (0, 5):
        a = b = 0.
        for i, m in enumerate(r["meta"]):
            if m["arm"] != "P12":
                continue
            x, y = [1. - 2 * bits(z, f"{n}_{i}", len(T)) for n in ("b1", "b2")]
            y, t = np.roll(y, partner, 1), m["tau_us"] * 1e-3
            g = t * np.exp(-t / T1[0] - t / np.roll(T1[1], partner))
            x, y = x - x.mean(0), y - y.mean(0)
            v = np.maximum((x * x).mean(0) * (y * y).mean(0), .01) / len(x)
            a += (g * (x * y).mean(0) / v).sum()
            b += (g * g / v).sum()
        out["same triple" if partner == 0 else "wrong triple"] = [float(a / b), float(b ** -.5)]
    return out


def clock_coupling(chip, run="zz", tmax=.13):
    """ZZ coupling between a partner that was put in a superposition and every clock of the run, by distance (kHz). Distance 1 is the positive control."""
    r = json.loads((ROOT / f"job_{run}_ibm_{chip}.json").read_text())
    z = np.load(ROOT / f"raw_{run}_ibm_{chip}.npz")
    p = json.loads((ROOT / f"props_{run}_ibm_{chip}.json").read_text())
    d, T = I.graph(p), r.get("info", r)["triples"]
    T1 = [{q["name"]: q["value"] for q in x}.get("T1", 150.) * 1e-3 for x in p["qubits"]]
    n, A = len(T), [q[1] for q in T]
    cols = {"P1": [0], "P2": [2], "P12": [0, 2]}
    mean, raw = {}, []
    for i, m in enumerate(r["meta"]):
        if m["arm"] in cols:
            a, b1, b2 = [bits(z, f"{k}_{i}", n).astype(float) for k in ("a", "b1", "b2")]
            mean.setdefault((m["arm"], m["tau_us"], m["setting"]), []).append(1 - 2 * a.mean(0))
            raw.append((m["arm"], m["tau_us"], m["setting"], a - a.mean(0), {0: b1 - b1.mean(0), 2: b2 - b2.mean(0)}))
    acc = {}
    for arm, tau, s, a, b in raw:
        t = tau * 1e-3
        if t > tmax:
            continue
        u = np.mean(mean[arm, tau, "X"], 0) + 1j * np.mean(mean[arm, tau, "Y"], 0)
        g = -.5 * ((-1j * u).real if s == "X" else (-1j * u).imag)
        va = np.maximum(a.var(0), .02)
        for c in cols[arm]:
            h = b[c]
            vb, cov = np.maximum(h.var(0), .02), h.T @ a / len(a)
            for x in range(n):
                q = T[x][c]
                p1 = .5 * np.exp(-t / T1[q])
                t0 = .5 * (T1[q] - (T1[q] + t) * np.exp(-t / T1[q])) / (1 - p1)
                k = 2 * np.pi * (t - t0) * p1 * (1 - p1) * g
                w = len(a) / (va * vb[x])
                for y in range(n):
                    if d[q, A[y]] == 1 and t > .025:
                        continue                     # large angles: the linear estimate holds for short waits only
                    o = acc.setdefault((q, A[y]), [0., 0.])
                    o[0] += w[y] * k[y] * cov[x, y]
                    o[1] += w[y] * k[y] ** 2
    out = []
    for D in range(1, 7):
        v = np.array([(a / b, b ** -.5) for (q, y), (a, b) in acc.items() if d[q, y] == D and b > 4.])
        if len(v):
            m2, s2 = float((v[:, 0] ** 2 - v[:, 1] ** 2).mean()), float((v[:, 0] ** 2).std() / len(v) ** .5)
            out.append(dict(distance=D, pairs=len(v), median_se=float(np.median(v[:, 1])), mean_square=m2, mean_square_se=s2, rms=max(m2, 0) ** .5, chi2=float((v[:, 0] ** 2 / v[:, 1] ** 2).mean())))
    return out


def needed_coupling(rate, t=.05):
    """rms clock-clock coupling (kHz) that would give the same loss as `rate` per ms at wait t."""
    return float(np.sqrt(rate / t) / np.pi)


def hum_size(chip="phoenix", run="flat", dead=9.55, skip=()):
    """Amplitude of the 60 Hz frequency swing of every clock in kHz: slope of the swing's size with the wait, from the arm Z circuits."""
    meta, n = M.job(chip, run)
    z = np.load(ROOT / f"raw_{run}_ibm_{chip}.npz")
    L = [q["found"] for q in M.lines(chip, run)]
    mean = {}
    arm0 = "Z" if any(m["arm"] == "Z" for m in meta) else "0"
    Y = {}
    for i, m in enumerate(meta):
        if m["arm"] == arm0:
            Y[i] = 1. - 2 * bits(z, f"a_{i}", n)
            mean.setdefault((round(M.wait(m), 6), m["setting"]), []).append(Y[i].mean(0))
    ts = np.array(sorted({k[0] for k in mean}))
    u = np.array([clock(ts, np.array([np.mean(mean[t, "X"], 0)[j] + 1j * np.mean(mean[t, "Y"], 0)[j] for t in ts]))[0] for j in range(n)])
    a, b = np.zeros(n), np.zeros(n)
    for i, y in Y.items():
        m = meta[i]
        t = M.wait(m)
        if not .01 < t < .1:
            continue
        k = int(np.argmin(abs(ts - t)))
        g = np.array([(-1j * v).real if m["setting"] == "X" else (-1j * v).imag for v in u[:, k]]) * 2 * np.pi * t
        s = np.arange(len(y))
        f = 2 / len(y) * (np.exp(-2j * np.pi * L[i // M.CHUNK] * s) @ (y - y.mean(0)))
        var = 4 * np.maximum(1 - y.mean(0) ** 2, .02) / len(y)
        a += (abs(f) ** 2 - var) * g ** 2 / var ** 2
        b += g ** 4 / var ** 2
    r = json.loads((ROOT / f"job_{run}_ibm_{chip}.json").read_text())
    q = [x[1] for x in r["info"]["triples"]] if "triples" in r.get("info", r) else r["info"]["A"]
    e = b ** -.5
    return dict(clock=q, square=(a / b).tolist(), square_se=e.tolist(), kHz=np.sqrt(np.maximum(a / b, 0)).tolist())


def mains_fit(runs=("revival", "zz", "direct", "flat"), chip="phoenix"):
    """Frequency and dead time from the measured lines (least squares after unfolding), per run."""
    out = {}
    for run in runs:
        L = M.lines(chip, run)
        X = np.array([(q["waits_ms"], q["n"]) for q in L])
        x = .06 * (X[:, 0] + X[:, 1] * 9.55e-3)
        f = np.array([q["found"] for q in L])
        y = np.where(abs(np.rint(x) + f - x) < abs(np.rint(x) - f - x), np.rint(x) + f, np.rint(x) - f)
        s, *_ = np.linalg.lstsq(X, y, rcond=None)
        r = y - X @ s
        C = np.linalg.inv(X.T @ X) * (r @ r) / max(len(y) - 2, 1)
        out[run] = dict(f_hz=float(s[0] * 1e3), f_se=float(C[0, 0] ** .5 * 1e3), dead_us=float(s[1] / s[0] * 1e3), residual=float(r.std()), chunks=len(L), largest_miss=float(max(abs(q["found"] - q["predicted"]) for q in L)))
    return out


def previous_circuit(chip):
    """Does the unread qubit remember the circuit that ran just before (0, 1 or + prepared)? Phase 7's score of arm 0, split by the arm of the circuit before."""
    from ..phase6 import run as R6
    from ..phase7 import chip as K
    D, f = R6.edges(chip)
    S, R = K.Star(D, f), K.raw(chip)
    meta = json.loads((ROOT / f"job_revival_ibm_{chip}.json").read_text())["meta"]
    pos = {(m["arm"], round(m["tau"]), "XY".index(m["setting"]), m["copy"]): i for i, m in enumerate(meta)}
    out = {}
    for (k, q, c), Y in R.items():
        a = K.means(Y, S.a[q, :, k])
        v = sum(S.score(b, k, q, Y, a) for b in S.B if len(S.nb[b]) > 1)
        p = pos["0", round(D["t"][k] * 1e3), q, c]
        b = p - p % M.CHUNK
        n = min(M.CHUNK, len(meta) - b)
        o = out.setdefault(meta[b + (p - b - 1) % n]["arm"], [0., 0., 0.])
        o[0] += float(v.sum())
        o[1] += float(S.cross(k, q, a) * len(Y))
        o[2] += float(((v - v.mean()) ** 2).sum())
    return {k: [o[0] / o[1], o[2] ** .5 / o[1]] for k, o in out.items()}


def cost(dead_us=9.55):
    """Shots and processor time of every ingredient. Time = shots x (wait + dead time); queueing and set-up not included."""
    def job(run, chip, arms, tmax=1e9):
        r = json.loads((ROOT / f"job_{run}_ibm_{chip}.json").read_text())
        s = [M.wait(m) for m in r["meta"] if m["arm"] in arms and M.wait(m) <= tmax]
        return dict(shots=len(s) * r["shots"], seconds=float(sum(s) + len(s) * dead_us * 1e-3) * r["shots"] * 1e-3)
    out = {}
    for chip in ("phoenix", "fez"):
        out[chip] = dict(clocks=job("revival", chip, "0"), shift_map=job("revival", chip, "+"), prepared_1=job("revival", chip, "1"), cowitness_reading=job("zz", chip, ["Z"], .1), cowitness_shifts=job("zz", chip, ["P1", "P2"], .08), direct_reading=job("zz", chip, ["Z"], .01))
    out["phase7_evaluation_shots"] = 4000
    return out


def seconds_for(se, seconds, target=.001):
    """Processor time that brings a standard error down to `target`, at fixed mix of circuits."""
    return float(seconds * (se / target) ** 2)


def changing_qubits(chip="fez"):
    """Qubits that were read and watched in two runs, hours apart."""
    a = {r["hidden"]: r for r in W.witness(chip, "zz") if r["se"] < .004}
    b = {r["hidden"]: r for r in W.witness(chip, "direct", W.shifts(chip, "direct")) if r["se"] < .004}
    return [dict(qubit=q, start=[a[q]["start"], b[q]["start"]], se=[a[q]["se"], b[q]["se"]], read=[a[q]["read"], b[q]["read"]]) for q in a if q in b]


def growth(chip, tmax=.03):
    """EXPLORATORY, thought of after the preregistered tests: does the joint loss start at once or build up? L(t) = offset + slope t for 0 < t < tmax, errors by bootstrap over pairs.

    An offset that is absent at wait 0 but present after the shortest wait means: something is already there when the clocks start, and scrambles their phases within that wait.
    Coupled pairs: tan^2 of the stated ZZ is subtracted and only pairs with a small ZZ angle at every wait are used."""
    from . import confirm as F
    out = {}
    for d0 in (1, 2, 3):
        P = F.pairs_of(chip, d0)
        J = np.array(F.names(chip, "distance", list(P))) if d0 == 1 else np.zeros(len(P))
        ts = sorted({v[0] for x in P.values() for v in x if v[0] < tmax})
        A = np.zeros((len(P), len(ts), 5))
        keep = np.isfinite(J) & (np.pi * np.nan_to_num(J, nan=9e9) * max(ts) < .35)
        for n, (x, s) in enumerate(zip(P.values(), J)):
            for t, f, g, h, a, b in x:
                if t in ts and keep[n]:
                    z = np.tan(np.pi * s * t) ** 2
                    A[n, ts.index(t)] += (f, g, h, a - z * f, b - z * g)
        A, t = A[keep], np.array(ts)

        def solve(q):
            f, g, h, a, b = q.T
            y, w = (a - g * b / h) / (f - g * g / h), f - g * g / h
            m = t > 0
            X = np.stack([np.ones(m.sum()), t[m]], 1)
            return y, w, np.linalg.solve((X * w[m, None]).T @ X, (X * w[m, None]).T @ y[m])
        y, w, c = solve(A.sum(0))
        rng = np.random.default_rng(0)
        B = [solve(A[rng.integers(0, len(A), len(A))].sum(0)) for _ in range(2000)]
        yb, cb = np.array([b[0] for b in B]), np.array([b[2] for b in B])
        halves = [solve(A[k::2].sum(0))[2].tolist() for k in (0, 1)]
        k = int(np.argmax(t > 0))
        e = A[:, k]                                  # shortest wait, pair by pair
        per = (e[:, 3] - e[:, 1] * e[:, 4] / e[:, 2]) / (e[:, 0] - e[:, 1] ** 2 / e[:, 2])
        z = per * np.sqrt(e[:, 0] - e[:, 1] ** 2 / e[:, 2])
        top = np.argsort(-z)[:max(1, len(z) // 20)]
        rest = np.setdiff1d(np.arange(len(A)), top)
        names = [p for p, q in zip(P, keep) if q]
        out[d0] = dict(pairs=len(A), waits_us=[float(x) * 1e3 for x in t], L=y.tolist(), se=yb.std(0).tolist(), offset=float(c[0]), offset_ci=[float(x) for x in np.percentile(cb[:, 0], [2.5, 97.5])], slope=float(c[1]),
                       slope_ci=[float(x) for x in np.percentile(cb[:, 1], [2.5, 97.5])], halves=halves, share_below_zero=float((cb[:, 0] <= 0).mean()), without_top_5_percent=solve(A[rest].sum(0))[2].tolist(),
                       top=[[int(names[i][0]), int(names[i][1]), float(per[i]), float(z[i])] for i in top[:6]])
    return out


def real_zz(chip="fez"):
    """A counterexample on hardware: joint moments of coupled clocks at waits where the stated ZZ predicts a large effect, median over pairs in bins of the predicted size."""
    from . import confirm as F
    P = F.pairs_of(chip, 1)
    J = F.names(chip, "distance", list(P))
    r = []
    for (p, x), s in zip(P.items(), J):
        for t, f, g, h, a, b in x:
            z = np.tan(np.pi * s * t) ** 2 if np.isfinite(s) else 0
            if z >= .1 and np.pi * s * t < 1.2 and f > 0 and f ** -.5 < .3 * z:
                r.append((z, a / f, f ** -.5, int(p[0]), int(p[1]), t * 1e3))
    r.sort()
    A = np.array([x[:3] for x in r])
    bins = [(.1, .3), (.3, 1.), (1., 8.)]
    return dict(bins=[dict(predicted=float(np.median(A[m, 0])), measured=float(np.median(A[m, 1])), points=int(m.sum())) for lo, hi in bins if (m := (A[:, 0] >= lo) & (A[:, 0] < hi)).any()], largest=[list(x) for x in r[-6:]])
