"""Slow drift of an absolute atom gravimeter (AQG-B01) against its own housekeeping sensors (Cooke et al. 2020).

Outcome: gravity from the phase of atoms in superposition, averaged over 10 minutes. Telemetry: room, sensor-head,
vacuum-chamber, laser and tiltmeter temperature, pressure, tilt and laser-polarisation monitors.
"""
from __future__ import annotations

import fnmatch
import zipfile

import numpy as np
import pandas as pd

from ..runinfo import data_dir
from . import matched as M

SENSORS = ["atmospheric pressure", "external temperature", "sensor head temperature", "vacuum chamber temperature",
           "laser temperature", "tiltmeter temperature", "X tilt (mrad)", "Y tilt (mrad)", "AP.cooler.AP_phi (rad)",
           "AP.cooler.AP_eta (rad)", "AP.cooler_rep.AP_phi (rad)", "AP.cooler_rep.AP_eta (rad)"]
EMA_H = 6.0


def captures():
    """All AQG-B captures with at least 48 ten-minute rows, in time order."""
    out = []
    for arc in ("AQGB_data.zip", "AQG-B01_garage.zip"):
        with zipfile.ZipFile(data_dir() / "raw" / "cooke2020" / arc) as z:
            for n in sorted(z.namelist()):
                if not fnmatch.fnmatch(n, "*capture_*_0.csv") or "_raw_" in n or "AQG-A" in n or not z.getinfo(n).file_size:
                    continue
                d = pd.read_csv(z.open(n), encoding="latin1")
                if len(d) < 48:
                    continue
                pick = lambda k: d[[c for c in d.columns if c.startswith(k)][0]].to_numpy(float)  # noqa: E731
                out.append({"name": n.split("capture_")[1][:15], "site": "garage" if "garage" in arc else n.split("/")[1],
                            "t": pick("timestamp"), "g": pick("corrected vertical gravity (nm") - 9.804e9,
                            "sd": pick("corrected vertical gravity standard"), "tide": pick("delta_g_earth_tide"),
                            "ocean": pick("delta_g_ocean"), "tele": np.stack([pick(s) for s in SENSORS], 1)})
    return sorted(out, key=lambda c: c["t"][0])


def ema(x, k):
    """Causal exponential mean including the current row."""
    x = np.asarray(x, float)
    out, a, s = np.empty_like(x), 1 / k, x[0].copy() if x.ndim > 1 else x[0]
    for i in range(len(x)):
        s = s + a * (x[i] - s) if i else x[i]
        out[i] = s
    return out


def table(c, horizon):
    """One capture -> (known, history, telemetry, target). Row i is a forecast issued after reading row i.

    Target: mean gravity of rows i+1 .. i+horizon minus the causal running mean. Known = tide and ocean loading,
    computable in advance, offered to every arm.
    """
    g, n, k = c["g"], len(c["g"]), int(EMA_H * 6)
    if n < horizon + 24:
        return None
    m, te = ema(g, k), np.nan_to_num(c["tele"])
    mt = ema(te, k)
    i = np.arange(6, n - horizon)
    cs = np.r_[0, np.cumsum(g)]
    y = (cs[i + horizon + 1] - cs[i + 1]) / horizon - m[i]
    known = []
    for v in (c["tide"], c["ocean"]):
        cv = np.r_[0, np.cumsum(v)]
        known.append((cv[i + horizon + 1] - cv[i + 1]) / horizon - ema(v, k)[i])
    hist = [g[i - j] - m[i] for j in range(6)] + [m[i] - m[i - 6], c["sd"][i] / 1000]
    for w in (12, 36):
        lo = np.maximum(i + 1 - w, 0)
        hist.append((cs[i + 1] - cs[lo]) / (i + 1 - lo) - m[i])
    hist += [np.abs(np.stack([g[i - j] - m[i] for j in range(6)])).mean(0), np.log1p(i)]
    now, slope = te[i] - mt[i], te[i] - te[i - 6]
    return {"known": np.stack(known, 1), "hist": np.stack(hist, 1), "tele": np.hstack([now, slope]), "y": y, "row": i, "name": c["name"],
            "site": c["site"], "t": c["t"][i], "level": te[i]}


def pad(h, width, rng):
    """Bring the history block to the telemetry block's width with shifted copies, so arms differ only in content."""
    need, out = width - h.shape[1], [h]
    while need > 0:
        out.append(M.sham(h, rng)[:, :need])
        need -= out[-1].shape[1]
    return np.hstack(out)


def dataset(cfg, horizon, simulate=None):
    caps = captures()
    if simulate:
        caps = [simulate(c) for c in caps]
    tabs = [t for t in (table(c, horizon) for c in caps) if t]
    rng = np.random.default_rng(cfg["seed"])
    rec = [(t["known"], pad(t["hist"], t["tele"].shape[1], rng), t["tele"], t["y"]) for t in tabs]
    split = [("train" if t["name"] < cfg["train_until"] else "same_site" if t["site"] == "Larzac" else "new_site") for t in tabs]
    return tabs, rec, np.array(split)


def run_horizon(cfg, horizon, learner=None, simulate=None):
    tabs, rec, sp = dataset(cfg, horizon, simulate)
    tr = [r for r, s in zip(rec, sp) if s == "train"]
    out, te = {}, [i for i, s in enumerate(sp) if s != "train"]
    pred = M.fit_arms(tr, [rec[i] for i in te], learner or cfg["learner"], cfg["seed"], tuple(M.ARMS), cfg["n_sham"])
    y = [rec[i][3] for i in te]
    loss = {a: [(p - v) ** 2 for p, v in zip(pr, y)] for a, pr in pred.items()}
    loss["running_mean"] = [v ** 2 for v in y]
    grp = sp[te]
    f = lambda a, g: np.concatenate([l for l, s in zip(loss[a], grp) if g in (s, None)])  # noqa: E731
    for g in (None, "same_site", "new_site"):
        ids = M.blocks([len(v) for v, s in zip(y, grp) if g in (s, None)], cfg["block"])
        w = {k: M.paired_gain(f(a, g), f(b, g), f("running_mean", g), ids, cfg["n_boot"], cfg["seed"], cfg["alpha"])
             for k, (a, b) in {"telemetry_over_history": ("history", "both"), "history_over_running_mean": ("running_mean", "history"),
                               "telemetry_alone_over_running_mean": ("running_mean", "telemetry")}.items()}
        out[g or "all"] = {"skill": {a: float(1 - f(a, g).mean() / f("running_mean", g).mean()) for a in loss},
                           "rmse_running_mean_nm_s2": float(np.sqrt(f("running_mean", g).mean())), **w}
    # start of a measurement: little history yet
    first = [t["row"] < 36 for t in (tabs[i] for i in te)]
    h = lambda a: np.concatenate([l[m] for l, m in zip(loss[a], first)])  # noqa: E731
    ids = M.blocks([int(m.sum()) for m in first], cfg["block"])
    out["first_6h_of_capture"] = {"skill": {a: float(1 - h(a).mean() / h("running_mean").mean()) for a in loss},
                                  "telemetry_over_history": M.paired_gain(h("history"), h("both"), h("running_mean"), ids, cfg["n_boot"], cfg["seed"], cfg["alpha"])}
    lv = np.concatenate([tabs[i]["level"] for i in range(len(tabs)) if sp[i] == "train"])
    nl = np.concatenate([tabs[i]["level"] for i in te])
    out["outside_training_range"] = {s: float(((nl[:, j] < lv[:, j].min()) | (nl[:, j] > lv[:, j].max())).mean()) for j, s in enumerate(SENSORS)}
    out["captures"] = [{"name": t["name"], "site": t["site"], "rows": len(t["y"]), "split": str(s)} for t, s in zip(tabs, sp)]
    return out


def simulator(cfg, strength):
    """SEMI-SYNTHETIC: recorded sensors, gravity replaced by noise + slow random walk + `strength` nm/s2 per K of head temperature."""
    rng = np.random.default_rng([cfg["seed"], int(strength * 10)])

    def f(c):
        n = len(c["g"])
        white = 30 * rng.standard_normal(n)
        walk = np.cumsum(1.5 * rng.standard_normal(n))
        lagged = np.r_[np.repeat(c["tele"][0, 2], 6), c["tele"][:-6, 2]] if n > 6 else c["tele"][:, 2]
        return {**c, "g": white + walk + strength * (lagged - lagged.mean())}
    return f
