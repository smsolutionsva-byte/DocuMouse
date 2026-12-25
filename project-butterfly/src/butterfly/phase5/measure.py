"""One session of one qubit: every loss and every two-shot statistic. Forecasts are cached; statistics are recomputed from them."""
from __future__ import annotations

import numpy as np
import yaml

from ..phase3 import ramsey as old
from ..runinfo import ROOT, data_dir
from . import bounds as B
from . import shots as S

PAIR = 5                    # near-neighbour folds: idle times 2m and 2m+1 held out together


def pair_folds():
    return [np.array([i % 33 // 2 % PAIR == r for i in range(66)]) for r in range(PAIR)]


def store(qubit, session):
    return data_dir() / f"processed/phase5/q{qubit}_s{session:02d}.npz"


def old_theta(qubit):
    return old.calibrate(qubit, yaml.safe_load((ROOT / "configs/phase4.yaml").read_text())["ramsey"])


def forecasts(job):
    """Runs the filters. th: shot-level calibration of this qubit; th0: the Phase 3 calibration."""
    qubit, session, cfg, th, th0 = job
    p = store(qubit, session)
    if p.exists():
        return
    y = S.load(qubit, session, cfg["sweeps"])
    c3 = yaml.safe_load((ROOT / "configs/phase4.yaml").read_text())["ramsey"]
    f3, b = old.grid(c3), c3["bayes_memory"]
    blk = y.reshape(-1, 2, 66).sum(1)[None].astype(float)
    phase3 = old.bayes(blk, 2, f3, old.table(th0, f3), b["drift"], b["jump"], b["memory"], b["half"])[0][0]
    tr = S.Tracker(np.array(th), cfg["tracker"])
    near = np.empty((len(y), 66), np.float32)
    for h in pair_folds():
        near[:, h] = tr.smooth(y, ~h, np.flatnonzero(h))[:, h]
    out = dict(phase3=np.repeat(phase3, 2, 0), oldcal=S.Tracker(np.r_[th0, 1.], cfg["tracker"]).causal(y),
               causal=tr.causal(y), cross=S.crossfit(tr, y, cfg["folds"]), near=near)
    p.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(p, **{k: np.round(np.clip(v, 0, 1) * 65535).astype(np.uint16) for k, v in out.items()})


def read(qubit, session, cfg):
    y = S.load(qubit, session, cfg["sweeps"])
    z = np.load(store(qubit, session))
    return y, {k: np.clip(z[k] / 65535., S.CLIP, 1 - S.CLIP) for k in z.files}


def near_covariance(y, q, th):
    """Covariance (kHz^2) of the frequency error between outcomes 95 us apart (X, Y of one idle time) and 285 us apart
    (same basis, neighbouring idle times). q used neither outcome. Returns sums, so that sessions can be pooled."""
    s, v = B.sensitivity(q, th), q * (1 - q)
    u, i = s * (y - q) / v, s * s / v
    X, Y = slice(0, 33), slice(33, 66)
    a = [np.arange(0, 32, 2), np.arange(1, 33, 2)]
    d = {"95us": (u[:, X] * u[:, Y], i[:, X] * i[:, Y]),
         "285us": (u[:, a[0]] * u[:, a[1]] + u[:, a[0] + 33] * u[:, a[1] + 33], i[:, a[0]] * i[:, a[1]] + i[:, a[0] + 33] * i[:, a[1] + 33])}
    return {k: (float(n.sum()), float(m.sum())) for k, (n, m) in d.items()}, float(i.mean())


def statistics(job):
    qubit, session, cfg, th = job
    y, q = read(qubit, session, cfg)
    w = slice(cfg["burn"], len(y) - cfg["burn"])
    out = {f"loss_{k}": float(S.bits(y, v)[w].mean()) for k, v in q.items()}
    out["pair"] = [float(B.pair_excess(y, q["cross"], l)[w].mean()) for l in cfg["lags"]]
    c = q["cross"]
    co = np.hstack([2 * (c[:, 33:] - th[3]), 2 * (c[:, :33] - th[2])])
    out["coherence_floor"] = float(B.coherence_floor(np.clip(co, -1, 1))[w].mean())
    out["near"], out["information"] = near_covariance(y[w], q["near"][w], th)
    # products of three residuals of the causal filter: consecutive shots, and one circuit in three consecutive sweeps
    r = ((y - q["causal"]) / np.sqrt(q["causal"] * (1 - q["causal"])))[w]
    s = r[:, S.ORDER].ravel()
    out["next_shot"] = float((s[1:] * s[:-1]).mean())
    out["triple_shot"] = float((s[2:] * s[1:-1] * s[:-2]).mean())
    out["triple_sweep"] = float((r[2:] * r[1:-1] * r[:-2]).mean())
    return out


def offsets(qubit, session, cfg, th):
    y, q = read(qubit, session, cfg)
    return [x[cfg["burn"]:-cfg["burn"]] for x in B.sweep_frequency_error(y, q["cross"], th)]
