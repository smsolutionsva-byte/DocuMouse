"""Phase 7 parts. D1-D4 follow PREREGISTRATION_PHASE7.md; everything else is labelled development, semi-synthetic or projected."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from ..phase6 import chip as C
from ..phase6 import run as R6
from . import chip as K
from . import known as W
from . import sequential as Q
from . import theory as T

OUT = Path(__file__).resolve().parents[3] / "results" / "phase7"
FEZ4 = {(54, 0), (50, 0), (34, 1), (30, 0)}                          # named in the preregistration (µs, X = 0 / Y = 1)


def scramble(R, seed):
    rng = np.random.default_rng(seed)
    return {k: np.stack([np.roll(v[:, j], rng.integers(1, len(v))) for j in range(v.shape[1])], 1) for k, v in R.items()}


def _star(chip):
    D, f = R6.edges(chip)
    return D, f, K.Star(D, f), K.raw(chip)


def _top(S, n):
    I = np.array([[S.cross(k, q) for q in (0, 1)] for k in range(len(S.t))]).ravel()
    return {divmod(int(i), 2) for i in np.argsort(-I)[:n]}


def _old(D, f):
    num, den = C.rare(D, f)
    return float(num.sum() / den.sum())


def rescore(chip):
    """D1 on ibm_fez (circuits as preregistered); the same table for ibm_phoenix is development."""
    D, f, S, R = _star(chip)
    t = np.round(D["t"] * 1e3).astype(int)
    four = {(int(np.flatnonzero(t == u)[0]), q) for u, q in FEZ4} if chip == "fez" else _top(S, 4)
    out = {"chip": chip, "role": "preregistered (retrospective)" if chip == "fez" else "development", "phase6_estimate": _old(D, f),
           "circuits": sorted([int(t[k]), "XY"[q]] for k, q in four), "four": K.common(S, R, four), "all": K.common(S, R),
           "pairs_only_four": K.pairs_weighted(S, R, four), "pairs_only_all": K.pairs_weighted(S, R)}
    s = [K.common(S, scramble(R, i), four)["excited"] for i in range(5)]
    out["scrambled_four"] = {"values": s, "mean": float(np.mean(s))}
    for n in (1, 2, 8, 16, 38):
        out[f"best_{n}"] = K.common(S, R, _top(S, n))
    return out


def direct_run(chip, run="direct"):
    """D2 (and the same for the development run 'zz')."""
    t, E, _ = W.edges(run, chip)
    r = W.prediction_check(E)
    q = r["measured_strength"] / r["predicted_strength"]
    out = {"chip": chip, "run": run, "edges": len(E), "median_ratio": float(np.median(q)), "ratio_quartiles": np.quantile(q, [.25, .75]).tolist()}
    out |= {k: v.tolist() for k, v in r.items() if isinstance(v, np.ndarray)}
    return out | {"wait_us": [float(t[k[1]] * 1e3) for k in r["circuit"]], "shift": [e["shift"] for e in E]}


def groups(chip, d, run="direct", n=40):
    """D3 for d = 4 on ibm_phoenix."""
    t, E, _ = W.edges(run, chip)
    s = W.stars(t, E, d, n=n)
    save = {p: np.array([T.shots_gauss(p, x["info_phase6"]) / x[f"shots_{p}"] for x in s]) for p in (.01, .02)}
    m = lambda k: float(np.median([x[k] for x in s]))
    return {"chip": chip, "run": run, "readers": d, "groups": s, "saving_median": {str(p): float(np.median(v)) for p, v in save.items()},
            "saving_quartiles": {str(p): np.quantile(v, [.25, .75]).tolist() for p, v in save.items()},
            "shots_median": {str(p): m(f"shots_{p}") for p in (.01, .02)}, "bound_median": {str(p): m(f"bound_{p}") for p in (.01, .02)},
            "phase6_shots_median": {str(p): float(T.shots_gauss(p, m("info_phase6"))) for p in (.01, .02)}, "uniform_efficient_shots_median": {str(p): float(T.shots_gauss(p, m("info_uniform"))) for p in (.01, .02)}}


def stopping(chip):
    """D4 on ibm_fez."""
    D, _, S, R = _star(chip)
    t = np.round(D["t"] * 1e3).astype(int)
    four = {(int(np.flatnonzero(t == u)[0]), q) for u, q in FEZ4} if chip == "fez" else _top(S, 4)
    v, i = Q.stream(S, R, four)
    null = [Q.stream(S, R, four, scramble=s) for s in range(10)]
    return {"chip": chip, "shots_available": len(v)} | Q.compare(v, i, *(np.concatenate(x) for x in zip(*null)), low=Q.floor(S, R, four), limit=8000)


PARTS = {f"rescore_{c}": (lambda c=c: rescore(c)) for c in ("phoenix", "fez")}
PARTS |= {f"readers_{r}_{c}": (lambda c=c, r=r: direct_run(c, r)) for c in ("phoenix", "fez") for r in ("zz", "direct")}
PARTS |= {f"groups_{c}_{d}": (lambda c=c, d=d: groups(c, d)) for c in ("phoenix", "fez") for d in (2, 3, 4)}
PARTS |= {f"stopping_{c}": (lambda c=c: stopping(c)) for c in ("phoenix", "fez")}


def _attack(name, *a):
    from . import attack
    return getattr(attack, name)(*a)


PARTS |= {f"{n}_{c}": (lambda n=n, c=c: _attack(n, c)) for n in ("controls", "unread", "projected", "light") for c in ("phoenix", "fez")}
PARTS |= {"joint86": lambda: _attack("joint86"), "topology": lambda: _attack("topology"), "rounds_2": lambda: _attack("rounds"), "rounds_3": lambda: _attack("rounds", "phoenix-like", 3)}


def _adaptive(d):
    from . import adaptive
    return adaptive.table(d)


PARTS |= {f"adaptive_{d}": (lambda d=d: _adaptive(d)) for d in (3, 4)}


def verdicts():
    """The preregistered rules applied to the saved numbers."""
    g = lambda n: json.loads((OUT / f"{n}.json").read_text())
    p6 = json.loads((R6.OUT / "chip_fez/metrics.json").read_text())["excitation_arm0"]["unread"]
    r, s, a, d, o = g("rescore_fez"), g("stopping_fez"), g("readers_direct_phoenix"), g("readers_direct_fez"), g("groups_phoenix_4")
    f, q = r["four"], (p6["se"] / r["four"]["se"]) ** 2 * 76000 / r["four"]["shots"]
    D1 = {"saving": q, "of_which_better_analysis": (p6["se"] / r["all"]["se"]) ** 2, "of_which_choice_of_circuits": (r["all"]["se"] / f["se"]) ** 2 * 76000 / f["shots"], "above_zero": f["excited"] / f["se"],
          "distance_from_phase6": abs(f["excited"] - p6["excited"]) / float(np.hypot(f["se"], p6["se"])), "scrambled_mean_in_se": abs(r["scrambled_four"]["mean"]) / f["se"]}
    D1["confirmed"] = bool(q >= 10 and D1["above_zero"] > 3 and D1["distance_from_phase6"] < 3 and D1["scrambled_mean_in_se"] < 3)
    D2 = {"phoenix": a["median_ratio"], "fez": d["median_ratio"]}
    D2["confirmed"] = bool(all(.67 < v < 1.5 for v in list(D2.values())))
    D3 = {"median_saving": o["saving_median"]["0.01"], "confirmed": bool(o["saving_median"]["0.01"] >= 5)}
    return {"D1": D1, "D2": D2, "D3": D3, "D4": {"saving": s["saving"], "confirmed": bool(s["saving"] >= 1.3)}}


PARTS["verdicts"] = verdicts


def main(parts):
    for p in parts:
        run(p)
        print(p, "done", flush=True)


def run(part):
    r = PARTS[part]()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{part}.json").write_text(json.dumps(r, indent=1, default=float))
    return r
