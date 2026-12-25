"""Phase 5 runner: results/phase5/<part>/{run,metrics}.json. Order: synthetic, calibrate, develop, (freeze), test, common, leftover."""
from __future__ import annotations

import json
import os
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import yaml

from ..datasets.registry import REGISTRY
from ..runinfo import ROOT, run
from . import common as C
from . import leftover as L
from . import measure as M
from . import shots as S
from . import synthetic as Y

RAMSEY = "npl_ramsey2026"
OUT = ROOT / "results/phase5"
WORKERS = int(os.environ.get("BUTTERFLY_WORKERS", 4))


def config():
    return yaml.safe_load((ROOT / "configs/phase5.yaml").read_text())


def pool(f, jobs):
    with ProcessPoolExecutor(WORKERS) as p:
        return list(p.map(f, jobs))


def theta():
    return {int(k): v for k, v in json.loads((OUT / "calibrate/metrics.json").read_text())["theta"].items()}


def _fit(job):
    q, c = job
    ys = [S.load(q, s, c["calibration_sweeps"]) for s in c["calibration_sessions"]]
    t0 = M.old_theta(q)
    th = S.fit(ys, np.r_[t0, 1.], c["tracker"], c["em_iterations"])
    t1 = C.relaxation(q, c)
    return q, list(map(float, th)), list(map(float, t0)), t1, C.pure(th, t1)


def calibrate(c):
    r = pool(_fit, [(q, c) for q in (0, 2, 4)])
    return {"theta": {q: a for q, a, *_ in r}, "theta_phase3": {q: b for q, _, b, *_ in r},
            "T2_us": {q: float(np.exp(a[0])) for q, a, *_ in r}, "T1_us": {x[0]: x[3] for x in r}, "Tphi_us": {x[0]: x[4] for x in r}}


def boot(x, c, f=lambda m: m, block=5):
    """Mean over sessions with a bootstrap over blocks of five consecutive sessions. x: sessions (, columns)."""
    x = np.asarray(x, float)
    b = [x[i:i + block] for i in range(0, len(x), block)]
    rng = np.random.default_rng(c["seed"])
    s = np.array([f(np.concatenate([b[j] for j in rng.integers(len(b), size=len(b))]).mean(0)) for _ in range(c["bootstrap"])])
    return {"estimate": float(f(x.mean(0))), "low95": float(np.quantile(s, .025)), "high95": float(np.quantile(s, .975)), "se": float(s.std(ddof=1))}


def sessions(c):
    return [s for s in range(100) if s not in c["calibration_sessions"]]


def single(qubit, c, ses):
    cal = json.loads((OUT / "calibrate/metrics.json").read_text())
    th, t0, tphi = (cal[k][str(qubit)] for k in ("theta", "theta_phase3", "Tphi_us"))
    pool(M.forecasts, [(qubit, s, c, th, t0) for s in ses])
    r = pool(M.statistics, [(qubit, s, c, th) for s in ses])
    g = lambda k: np.array([x[k] for x in r])
    lags = c["lags"]
    P = g("pair")
    ls = {k: boot(g(f"loss_{k}"), c) for k in ("phase3", "oldcal", "causal", "cross")}
    rel = lambda a, b: boot(np.column_stack([g(f"loss_{a}"), g(f"loss_{b}")]), c, lambda m: 1 - m[1] / m[0])
    room = lambda m: (m[0] - m[1] + np.log2(1 + max(m[2], 0))) / m[0]
    out = {"qubit": qubit, "sessions": len(ses), "loss": ls,
           "gain_over_phase3": rel("phase3", "causal"), "gain_from_calibration": rel("phase3", "oldcal"),
           "sessions_better": int((g("loss_causal") < g("loss_phase3")).sum()),
           "pair_excess": {l: boot(P[:, i], c) for i, l in enumerate(lags)},
           "slow_sensor_ceiling": boot(np.column_stack([g("loss_causal"), g("loss_cross"), P[:, 0]]), c, room),
           "coherence_floor": boot(g("coherence_floor"), c),
           "near": {k: {"kHz2": sum(x["near"][k][0] for x in r) / sum(x["near"][k][1] for x in r),
                        "se": sum(x["near"][k][1] for x in r) ** -.5} for k in ("95us", "285us")},
           "information": float(g("information").mean()),
           **{k: boot(g(k), c) for k in ("next_shot", "triple_shot", "triple_sweep")}}
    out["known_kicks"] = float(np.mean(pool(_kicks, [(qubit, s, c, th, tphi) for s in ses[::10]])))
    out["per_session"] = {k: g(f"loss_{k}").round(6).tolist() for k in ("phase3", "causal", "cross")} | {"pair1": P[:, 0].round(6).tolist()}
    return out


def _kicks(job):
    q, s, c, th, tphi = job
    return C.known_kicks(M.read(q, s, c)[1]["cross"], th, tphi)


def develop(c):
    return single(c["qubits"]["development"], c, sessions(c))


def test(c):
    return {str(q): single(q, c, sessions(c)) for q in c["qubits"]["test"]}


def _share(job):
    s, c, cal = job
    w = slice(c["burn"], -c["burn"])
    D = {q: M.read(q, s, c) for q in (0, 2, 4)}
    a = {q: (D[q][0][w], D[q][1]["cross"][w], cal["theta"][str(q)], cal["Tphi_us"][str(q)]) for q in D}
    z = {q: (a[q][0] - a[q][1]) / np.sqrt(a[q][1] * (1 - a[q][1])) for q in a}
    return {f"{i}-{j}": [*C.share(*a[i], *a[j]), *C.share(*a[i], *a[j], shift=1), float((z[i] * z[j]).mean())] for i, j in ((0, 2), (0, 4), (2, 4))}


def common(c):
    cal = json.loads((OUT / "calibrate/metrics.json").read_text())
    r = pool(_share, [(s, c, cal) for s in sessions(c)])
    out = {}
    for k in r[0]:
        x = np.array([d[k] for d in r])
        out[k] = {"share": boot(x[:, :2], c, lambda m: m[0] / m[1]), "share_control_next_sweep": boot(x[:, 2:4], c, lambda m: m[0] / m[1]),
                  "plain_residual_correlation": boot(x[:, 4], c), "expected_se": float(x[:, 1].sum() ** -.5)}
    return out


def _left(job):
    q, c, ses = job
    trees, info = L.train(q, c, (0, 2, 4))
    s = np.array([L.score(trees, q, i, c, (0, 2, 4)) for i in ses])
    return info | {"gain": boot(s, c, lambda m: 1 - m[1] / m[0])}


def _cal_forecasts(c):
    cal = json.loads((OUT / "calibrate/metrics.json").read_text())
    pool(M.forecasts, [(q, s, c, cal["theta"][str(q)], cal["theta_phase3"][str(q)]) for q in (0, 2, 4) for s in c["calibration_sessions"]])


def leftover(c):
    """Every tenth session is scored (10 of 95): the learner is slow, and one session already has 303600 outcomes."""
    _cal_forecasts(c)
    return dict(zip(map(str, (0, 2, 4)), pool(_left, [(q, c, sessions(c)[::10]) for q in (0, 2, 4)])))


def synthetic(c):
    th = theta()[0]
    r = pool(Y.evaluate, [(w, s, 3000, th, c) for w in Y.WORLDS for s in range(6)])
    out = {}
    for w in Y.WORLDS:
        x = [a for a in r if a["world"] == w]
        out[w] = {k: float(np.mean([a[k] for a in x])) for k in ("causal", "cross", "bound", "next_shot", "triple_shot")}
        out[w] |= {"truth": None if x[0]["truth"] is None else float(np.mean([a["truth"] for a in x])),
                   "pair_excess": np.mean([a["pair"] for a in x], 0).tolist(), "pair_excess_se": float(np.std([a["pair"][0] for a in x], ddof=1) / len(x) ** .5),
                   "runs": len(x)}
    cal = json.loads((OUT / "calibrate/metrics.json").read_text())
    a = [cal[k] for k in ("theta", "Tphi_us")]
    share = {}
    for g in (0., .02, .1, -.1, .5, 1.):
        e = np.array([C.synthetic(g, 20000, a[0]["0"], a[0]["2"], a[1]["0"], a[1]["2"], np.random.default_rng([c["seed"], i])) for i in range(4)])
        share[str(g)] = {"estimate": float(e[:, 0].mean()), "se": float(e[:, 1].mean() / 2)}
    return {"label": "SYNTHETIC", "worlds": out, "injected_common_share": share}


def posthoc(c):
    from . import posthoc as H
    return H.main(c)


def replicate(c):
    from . import posthoc as H
    return H.replicate(c)


def _cal():
    return json.loads((OUT / "calibrate/metrics.json").read_text())


def pairs_explore(c):
    from . import pairs as P
    return P.explore(c, _cal(), pool, sessions(c), boot)


def pairs_frozen(c):
    from . import pairs as P
    return P.frozen(c, _cal(), pool, sessions(c))


def neighbour_explore(c):
    from . import neighbour as N
    return {w: N.analyse(c, _cal(), w, pool, sessions(c)) for w in ("1", "2")}


def neighbour_frozen(c):
    from . import neighbour as N
    return N.analyse(c, _cal(), "3", pool, sessions(c))


def neighbour_pooled(c):
    from . import neighbour as N
    return N.analyse(c, _cal(), "123", pool, sessions(c))


def neighbour_synthetic(c):
    from . import neighbour as N
    return N.validate(c, _cal(), pool)


def neighbour_checks(c):
    from . import neighbour as N
    return N.checks(c, _cal(), pool, sessions(c))


def neighbour_sign(c):
    from . import neighbour as N
    return N.sign_check(c, _cal(), pool, sessions(c))


PARTS = {"calibrate": (calibrate, RAMSEY), "synthetic": (synthetic, None), "develop": (develop, RAMSEY), "test": (test, RAMSEY),
         "common": (common, RAMSEY), "leftover": (leftover, RAMSEY), "posthoc": (posthoc, RAMSEY), "replicate": (replicate, RAMSEY),
         "pairs_explore": (pairs_explore, RAMSEY), "pairs_frozen": (pairs_frozen, RAMSEY),
         "neighbour_synthetic": (neighbour_synthetic, None), "neighbour_explore": (neighbour_explore, RAMSEY), "neighbour_frozen": (neighbour_frozen, RAMSEY),
         "neighbour_pooled": (neighbour_pooled, RAMSEY), "neighbour_checks": (neighbour_checks, RAMSEY), "neighbour_sign": (neighbour_sign, RAMSEY)}
NOTE = {"synthetic": "SYNTHETIC worlds with known hidden variables", "develop": "development qubit; every choice was made here",
        "test": "run once after PREREGISTRATION_PHASE5.md was committed", "common": "run once after PREREGISTRATION_PHASE5.md was committed",
        "leftover": "run once after PREREGISTRATION_PHASE5.md was committed", "calibrate": "calibration sessions 0-4 only",
        "neighbour_synthetic": "SYNTHETIC hidden neighbour", "neighbour_explore": "exploratory, windows 1 and 2", "neighbour_frozen": "F3: prediction and rule frozen before the run",
        "neighbour_sign": "after F3: the sign of the shifts", "neighbour_checks": "checks after F3; the recovery test is SYNTHETIC", "neighbour_pooled": "estimate from all three windows, after F3",
        "pairs_explore": "exploratory: models chosen after seeing windows 1 and 2", "pairs_frozen": "F2: parameters and rule frozen before the run",
        "replicate": "F1: rule frozen in the deviations log of PREREGISTRATION_PHASE5.md before the run", "posthoc": "added after the confirmatory run; not confirmatory; learner_power is SYNTHETIC"}


def main(parts):
    for p in parts:
        f, d = PARTS[p]
        ds = {} if d is None else {d: {k: REGISTRY[d].get(k) for k in ("doi", "license", "md5", "authentic")}}
        with run(f"phase5/{p}", config(), ds, NOTE[p]) as r:
            r.metrics.update(f(config()))
        print(p, "done", flush=True)
