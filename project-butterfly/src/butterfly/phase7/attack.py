"""Attempts to break the Phase 7 savings, and the questions the preregistered tests leave open. EXPLORATORY unless a docstring says otherwise."""
from __future__ import annotations

from itertools import product

import numpy as np
from scipy.stats import binom, spearmanr

from ..phase6 import chip as C
from ..phase6 import phoenix as X
from ..phase6 import run as R6
from . import chip as K
from . import theory as T
from .run import FEZ4, _star, _top, scramble


def _four(chip, D, S):
    t = np.round(D["t"] * 1e3).astype(int)
    return {(int(np.flatnonzero(t == u)[0]), q) for u, q in FEZ4} if chip == "fez" else _top(S, 4)


def wrong_partners(D, f, seed):
    """Every star keeps its shifts but gets readers that share no unread qubit with each other: same clocks, same shots, wrong geometry."""
    rng, near = np.random.default_rng(seed), {}
    for i, b in f:
        near.setdefault(b, []).append(i)
    share = {frozenset((i, j)) for v in near.values() for i in v for j in v if i != j}
    out = {}
    for b, v in near.items():
        while True:
            q = rng.choice(len(D["A"]), len(v), replace=False)
            if not any(frozenset((int(i), int(j))) in share for i in q for j in q if i != j) and not set(q.tolist()) & set(v):
                break
        out |= {(int(j), b): f[i, b] for i, j in zip(v, q)}
    return out


def controls(chip):
    D, f, S, R = _star(chip)
    four, all_ = _four(chip, D, S), K.common(S, R)
    out = {"chip": chip}
    w = [K.Star(D, wrong_partners(D, f, s)) for s in range(12)]
    out["wrong_partners_four"] = [K.common(s, R, four)["excited"] for s in w]
    out["wrong_partners_all"] = [K.common(s, R)["excited"] for s in w[:6]]
    out["by_copy_four"] = [K.common(S, {k: v for k, v in R.items() if k[2] == c}, four) for c in sorted({k[2] for k in R})]
    halves = [{k: np.array_split(v, 2)[h] for k, v in R.items()} for h in (0, 1)]
    out["by_half_four"] = [K.common(S, h, four) for h in halves]
    rng, n = np.random.default_rng(0), len(S.t)
    out["random_four_se"] = [K.common(S, R, {divmod(int(i), 2) for i in rng.choice(2 * n, 4, replace=False)})["se_theory"] for _ in range(40)]
    out["map_errors"] = []
    for e in (.1, .2, .4, .8):
        z = [K.common(K.Star(D, {k: v * np.exp(e * rng.normal()) for k, v in f.items()}), R, four) for _ in range(8)]
        out["map_errors"].append({"relative_error": e, "excited": [r["excited"] for r in z], "z": [r["excited"] / r["se"] for r in z]})
    m = float(np.median(np.abs(list(f.values()))))
    out["one_shift_for_all"] = K.common(K.Star(D, {k: m * np.sign(v) for k, v in f.items()}), R, four)
    out["all"], out["four"] = all_, K.common(S, R, four)
    return out


def unread(chip):
    """Every never-read qubit on its own: its four best circuits (chosen from the calibration) against Phase 6 with all 76,000 shots."""
    D, f, S, R = _star(chip)
    old = C.per_unread(D, f)
    rows = []
    P, used, joint, seen = scramble(R, 0), set(), _four(chip, D, S), C.direct(chip)
    for b in S.B:
        if len(S.nb[b]) < 2 or b not in old:
            continue
        I = np.array([[S.info(b, k, q) for q in (0, 1)] for k in range(len(S.t))])
        four = [divmod(int(i), 2) for i in np.argsort(-I.ravel())[:4]]

        used |= set(four)

        def est(Q, keep=four, b=b):
            num = den = 0.
            for (k, q, c), Y in Q.items():
                if keep is None or (k, q) in keep:
                    a = K.means(Y, S.a[q, :, k])
                    num, den = num + S.score(b, k, q, Y, a).sum(), den + S.info(b, k, q, a=a) * len(Y)
            return num / den, den ** -.5
        (p, s), (p0, s0), (pa, sa), (pr, sr) = est(R), est(P), est(R, None), est(R, set(product(range(len(S.t)), (0, 1))) - set(four))
        rows.append({"unread": int(b), "readers": len(S.nb[b]), "new": p, "new_se": s, "null_z": p0 / s0, "other_circuits": pr, "other_circuits_se": sr, "all_shots": pa, "all_shots_se": sa, "direct": seen.get(b, (0, None))[1], "phase6": float(old[b][0]), "phase6_se": float(old[b][1]),
                     "ratio": float((old[b][1] / s) ** 2 * 76000 / 4000), "info_uniform": float(I.mean()), "info_common4": float(np.mean([I[k, q] for k, q in joint])), "info_best4": float(np.sort(I.ravel())[-4:].mean())})
    r = np.array([x["ratio"] for x in rows])
    z = [x for x in rows if x["direct"] is not None]
    rank = {k: [float(v) for v in spearmanr([x[k] for x in z], [x["direct"] for x in z])] for k in ("new", "all_shots", "phase6")}
    hit = [x for x in rows if x["new"] > 3 * x["new_se"]]
    miss = [x for x in rows if x["new"] <= 3 * x["new_se"]]
    pool = lambda v: [float(sum(x["other_circuits"] / x["other_circuits_se"] ** 2 for x in v) / sum(x["other_circuits_se"] ** -2 for x in v)), float(sum(x["other_circuits_se"] ** -2 for x in v) ** -.5)]
    again = {"detected": len(hit), "of_these_over_2_se_in_other_circuits": sum(x["other_circuits"] > 2 * x["other_circuits_se"] for x in hit), "rest_over_2_se": sum(x["other_circuits"] > 2 * x["other_circuits_se"] for x in miss), "rest": len(miss),
             "mean_detected": pool(hit), "mean_not_detected": pool(miss), "rank_correlation": [float(v) for v in spearmanr([x["new"] for x in rows], [x["other_circuits"] for x in rows])]}
    return {"repeat_in_other_circuits": again, "rank_correlation_with_direct_readout": rank, "qubits_compared": len(z), "chip": chip, "rows": rows, "median_saving": float(np.median(r)), "different_circuits_used": len(used), "median_saving_one_common_schedule": float(np.median([x["ratio"] * x["info_common4"] / x["info_best4"] for x in rows])), "median_saving_same_estimator": float(np.median([x["info_best4"] / x["info_uniform"] for x in rows])), "saving_quartiles": np.quantile(r, [.25, .75]).tolist(),
            "null_z_sd": float(np.std([x["null_z"] for x in rows])), "over_3_se_new": int(sum(x["new"] > 3 * x["new_se"] for x in rows)), "over_3_se_phase6": int(sum(x["phase6"] > 3 * x["phase6_se"] for x in rows)),
            "over_3_se_null": int(sum(x["null_z"] > 3 for x in rows)), "median_new_se": float(np.median([x["new_se"] for x in rows])), "median_phase6_se": float(np.median([x["phase6_se"] for x in rows]))}


Y4 = np.array(list(product((0, 1), repeat=4)))


def _need(stat, P, Q, runs=2000, alpha=.00135, power=.9, seed=0, start=50.):
    """Smallest number of shots at which stat separates pattern law P from the null law Q."""
    rng = np.random.default_rng(seed)

    def ok(n):
        c = np.quantile(stat(rng.multinomial(int(n), Q, size=20 * runs)), 1 - alpha)
        return (stat(rng.multinomial(int(n), P, size=runs)) > c).mean() >= power
    lo = hi = start
    while not ok(hi) and hi < 1e8:
        lo, hi = hi, hi * 1.6
    for _ in range(6):
        m = (lo * hi) ** .5
        lo, hi = (lo, m) if ok(m) else (m, hi)
    return float(hi)


def pair_stat(w):
    def f(N):
        n = N.sum(1, keepdims=True)
        m = N @ Y4 / n
        return sum(v * (N @ (Y4[:, i] * Y4[:, j]) / n[:, 0] - m[:, i] * m[:, j]) for (i, j), v in w.items())
    return f


def score_stat(d, order=4):
    def f(N):
        n = N.sum(1, keepdims=True)
        h = np.clip(N @ Y4 / n, .5 / n, 1 - .5 / n)
        u = d * (Y4[None] - h[:, None]) / (h * (1 - h))[:, None]
        s = np.prod(1 + u, 2) - 1 - u.sum(2) if order == 4 else ((u.sum(2)) ** 2 - (u ** 2).sum(2)) / 2
        return (N * s).sum(1)
    return f


def saturating_stat(d, p):
    """Likelihood ratio at excitation p instead of its slope at zero: one spectacular shot can no longer dominate."""
    def f(N):
        n = N.sum(1, keepdims=True)
        h = np.clip(N @ Y4 / n, .5 / n, 1 - .5 / n)
        u = d * (Y4[None] - h[:, None]) / (h * (1 - h))[:, None]
        return (N * np.log(np.maximum(1 + p * (np.prod(1 + u, 2) - 1 - u.sum(2)), 1e-3))).sum(1)
    return f


def joint86():
    """SEMI-SYNTHETIC, but with REAL JOINT shots of four readers around qubit 86 (10 µs wait chosen by the experimenters). The first half of
    the shots gives the responses, the second half is mixed. Null: the prepared-0 shots as they are, with whatever real links they contain."""
    Z = X.load("calibration")
    P = [np.vstack([y[:, 0] for y, _, m in Z if m.get("role") == "instrument" and m["prepared"] == s]) for s in (0, 1)]
    h = [len(p) // 2 for p in P]
    a, b = (p[:n].mean(0) for p, n in zip(P, h))
    law = [np.bincount(p[n:] @ np.array([8, 4, 2, 1]), minlength=16) / (len(p) - n) for p, n in zip(P, h)]
    d = b - a
    w = {(i, j): d[i] * d[j] for i in range(4) for j in range(i)}
    out = {"a": a.tolist(), "b": b.tolist(), "strength": T.strength(a, b).tolist(), "information": float(T.information(T.strength(a, b))), "rows": []}
    for e in (.01, .02, .05, .1):
        mix = (1 - e) * law[0] + e * law[1]
        r = {"excited": e, "phase6_filter": _need(pair_stat(w), mix, law[0]), "weighted_pairs": _need(score_stat(d, 2), mix, law[0]), "full_score": _need(score_stat(d), mix, law[0]), "likelihood_ratio": _need(saturating_stat(d, e), mix, law[0]), "bound": T.shots_bound(a, b, e)}
        out["rows"].append(r)
    return out


def direct_shots(e, p, alpha=.00135, power=.9):
    """Fixed number of shots of a direct readout with KNOWN symmetric error e (exact binomial)."""
    q = p * (1 - e) + (1 - p) * e
    n = np.unique(np.round(np.geomspace(1, 1e6, 4000)).astype(int))
    c = binom.isf(alpha, n, e)
    return int(n[np.flatnonzero(binom.sf(c, n, q) >= power)[0]])


def projected(chip, n=48):
    """PROJECTED from measured clocks and shifts: nobody has run these circuits. Every reader chooses its own axis, all neighbours of one unread qubit wait equally long."""
    D, f = R6.edges(chip)
    S, old, rows = K.Star(D, f), C.per_unread(D, f), []
    e = float(np.median([v[1] for v in C.direct(chip).values()]))
    B = [b for b in S.B if len(S.nb[b]) > 1 and b in old]
    for b in np.random.default_rng(0).permutation(B)[:n]:
        t = K.tuned(S, int(b))
        r = {"unread": int(b), "readers": len(S.nb[b]), "wait_us": t["t"] * 1e3, "information": t["I"]}
        for p in (.01, .05):
            r |= {f"phase6_{p}": float(T.shots_gauss(p, 1 / old[b][1] ** 2 / 76000)), f"tuned_{p}": T.exact_shots(t["a"], t["b"], p, runs=500, cap=3e7), f"bound_{p}": T.shots_bound(t["a"], t["b"], p)}
        rows.append(r)
    med = lambda k: float(np.median([r[k] for r in rows]))
    out = {"chip": chip, "rows": rows, "direct_error": e}
    for p in (.01, .05):
        q = np.array([r[f"phase6_{p}"] / r[f"tuned_{p}"] for r in rows])
        out[str(p)] = {"phase6": med(f"phase6_{p}"), "tuned": med(f"tuned_{p}"), "bound": med(f"bound_{p}"), "direct": direct_shots(e, p), "counting": float(np.log(10) / p),
                       "saving_median": float(np.median(q)), "saving_quartiles": np.quantile(q, [.25, .75]).tolist()}
    return out


def light(chip):
    """How little calibration is enough? Two waits, X and Y, 1,000 shots each. The readers' clocks come from the averages of the SAME 4,000 shots
    and one typical shift (median of the chip, one sign) replaces the whole map. The waits are the two best of the full calibration."""
    D, f, S, R = _star(chip)
    I = np.array([[S.cross(k, q) for q in (0, 1)] for k in range(len(S.t))]).sum(1)
    ks = [int(i) for i in np.argsort(-I)[:2]]
    m = float(np.median(list(f.values())))
    L = K.Star(D, {e: m for e in f})
    for k in ks:
        p = np.stack([np.mean([v.mean(0) for (j, q, c), v in R.items() if j == k and q == s], 0) for s in (0, 1)])
        L.a[:, :, k] = np.clip(p, .01, .99)
        u = 1 - 2 * p[0] + 1j * (1 - 2 * p[1])
        for b in L.B:
            e, _ = K.decay(L.t[k], D["T1"][b])
            g = np.array([u[i] * (np.exp(-2j * np.pi * m * e) - 1) for i in L.nb[b]])
            L.d[b, k] = -.5 * np.stack([g.real, g.imag])
    c = {(k, q) for k in ks for q in (0, 1)}
    z = [K.common(L, scramble(R, s), c)["excited"] for s in range(5)]
    return {"chip": chip, "waits_us": [float(S.t[k] * 1e3) for k in ks], "typical_shift": m, "same_sign_share": float(np.mean(np.sign(list(f.values())) == np.sign(m))),
            "light": K.common(L, R, c), "full_map_same_circuits": K.common(S, R, c), "scrambled": z}


KINDS = {"lima-like": (45., .07, .083), "phoenix-like": (13., .12, .2), "fez-like": (5., .09, .15)}      # shift kHz, T2 ms, T1 ms


def topology():
    """THEORY: best settings for 2, 3, 4 readers and p, for entangled readers, and for repeated rounds."""
    out = {}
    for k, (f, T2, T1) in KINDS.items():
        r = T.best_reader(f, T2, T1=T1)
        o = {"reader": r, "degree": {}, "entangled": {}, "clocks_known_4": float((1 + r["x"]) ** 4 - 1), "clocks_unknown_4": float(T.information(np.full(4, r["x"])))}
        th = 2 * np.pi * f * r["t"]
        o["phase_error_share_left_4"] = {str(e): float(np.mean([T.information(np.full(4, T.axis_strength(r["C"], th, -r["phi"] + s * e))) for s in (-1, 1)]) / T.information(np.full(4, T.axis_strength(r["C"], th, -r["phi"])))) for e in (.1, .3, .6)}
        for d in (2, 3, 4):
            a, b = [r["a"]] * d, [r["b"]] * d
            o["degree"][d] = {str(p): {"shots": T.exact_shots(a, b, p, runs=800), "bound": T.shots_bound(a, b, p), "any_reader_bound": T.entropy_bound(d, p)} for p in (.001, .01, .05)}
        for g in (1, 2, 4):
            q = T.best_reader(f * g, T2 / g, C0=.95 ** g * .99 ** (g - 1), T1=T1)
            o["entangled"][g] = {"groups": 4 // g, "wait_us": q["t"] * 1e3, "strength": q["x"], "information": float(T.information(np.full(4 // g, q["x"])))}
        out[k] = o
    return out


def rounds(kind="phoenix-like", d=2, p=.01, dead=.002):
    """THEORY: the same readers ask m times in a row (dead time for readout and reset); the hidden qubit jumps between its states with lifetime T1."""
    f, T2, T1 = KINDS[kind]
    r = T.best_reader(f, T2, T1=T1)
    a, b, out = r["a"], r["b"], []
    k = np.exp(-(r["t"] + dead) / T1)
    M = np.array([[1 - p * (1 - k), p * (1 - k)], [(1 - p) * (1 - k), k + p * (1 - k)]])
    for m in range(1, 5 if d == 2 else 4):
        Y = np.array(list(product((0, 1), repeat=d * m))).reshape(-1, m, d)
        L = np.stack([np.prod(np.where(Y, q, 1 - q), 2) for q in (a, b)], -1)          # pattern, round, state
        v = L[:, 0] * np.array([1 - p, p])
        for i in range(1, m):
            v = (v @ M) * L[:, i]
        P, F = v.sum(1), Y.reshape(len(Y), -1)
        mu = P @ F
        Q = np.prod(np.where(F, mu, 1 - mu), 1)
        one = np.stack([Y[:, :, j] for j in range(d)], 1)
        code = one @ (1 << np.arange(m))                                                # each reader's own history
        H = np.ones(len(Y))
        for j in range(d):
            H = H * np.bincount(code[:, j], P)[code[:, j]]
        kl = lambda A, P=P: float((P * np.log(P / A)).sum())
        out.append({"rounds": m, "nats_all_links": kl(Q), "nats_between_readers_only": kl(H), "nats_per_round": kl(Q) / m, "nats_per_round_between_readers": kl(H) / m})
    return {"kind": kind, "readers": d, "excited": p, "rows": out}
