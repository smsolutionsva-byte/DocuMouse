"""Experiment A on EPFL run 751 (or a synthetic stand-in with the same shape)."""
from __future__ import annotations

import numpy as np

from ..evaluation.metrics import reliability, summary
from ..predictors.features import history, readout_profiles, stack, telemetry
from ..predictors.models import fit_predict
from ..statistics.inference import block_bootstrap_mean, holm
from ..statistics.information import conditional_mi, h2, log_loss_bits, mutual_information
from ..telemetry.phase import PERIOD_MS, fit_profile, phase_bins, track_phase


def synthetic(n_seq=300, n_shots=4096, seed=0, mean=0.0125, low=0.002, amp_sd=0.0, coupled=True):
    """SYNTHETIC stand-in: phase-locked excitation bursts using only numbers quoted in the paper's text.

    amp_sd > 0 adds cycle-to-cycle amplitude noise shared by both qubits; coupled=False removes all phase
    dependence (null world).
    """
    rng = np.random.default_rng(seed)
    off = rng.integers(-500, 501, n_seq)
    t = off[:, None] + np.arange(n_shots)[None]
    ph = np.mod(t, PERIOD_MS) / PERIOD_MS
    cyc = np.floor(t / PERIOD_MS).astype(int)
    shape = np.exp(-0.5 * ((ph - 0.3) / 0.02) ** 2)
    amp = np.exp(amp_sd * rng.standard_normal((n_seq, cyc.max() - cyc.min() + 1)))
    shape = shape * np.take_along_axis(amp, cyc - cyc.min(), 1)
    lam = low + (mean - low) * shape / shape.mean() if coupled else np.full_like(ph, mean)
    y = np.stack([rng.random(lam.shape) < np.clip(lam * s, 0, .5) for s in (1.0, 0.95)])
    return y.astype(np.uint8), off


def split(n_seq, cfg):
    """Chronological sequence split with gaps: train | gap | validation | gap | test."""
    g = cfg["gap"]
    a, b = int(cfg["train_frac"] * n_seq), int((cfg["train_frac"] + cfg["val_frac"]) * n_seq)
    return {"train": np.arange(0, a - g), "val": np.arange(a, b - g), "test": np.arange(b, n_seq)}


def _dataset(y, tracked, read, bins, t, target):
    H = history(y, tracked, t)
    P = telemetry(read, bins, t)
    Xh, nh = stack(H)
    Xp, np_ = stack(P)
    return Xh, Xp, nh, np_, target.reshape(-1)


def outcome_targets(y, t):
    """A1: is qubit q found outside G at shot t? One target per qubit."""
    return [y[q][:, t] for q in (0, 1)]


def window_target(y, t, w):
    """A2: at least one *joint* excitation (both qubits, same shot) in shots t .. t+w-1."""
    j = (y[0] & y[1])
    cs = np.concatenate([np.zeros((j.shape[0], 1), int), np.cumsum(j, 1, dtype=int)], 1)
    return ((cs[:, t + w] - cs[:, t]) > 0).astype(np.uint8)


def run_tasks(y, off, cfg, seed=0, log=print):
    """Fit on train, choose models on validation, score once on test. Returns metrics and per-sequence losses.

    cfg["period"] changes the assumed period of *both* sides (preregistered NC3). cfg["telemetry_period"] and
    cfg["telemetry_offset"] replace only what the telemetry side sees and leave the qubit history model intact.
    """
    ns, nt = y.shape[1:]
    sp = split(ns, cfg)
    nb, period = cfg["phase_bins"], cfg.get("period", PERIOD_MS)
    bins = phase_bins(off, nt, nb, period)
    tr, va, te = sp["train"], sp["val"], sp["test"]
    fit_tr = tr[:: cfg["train_stride"]]
    prof = np.stack([fit_profile(y[q][tr], bins[tr], nb) for q in (0, 1)])
    t0 = cfg["first_shot"]
    grid1 = np.arange(t0, nt)
    w = cfg["window"]
    grid2 = np.arange(t0, nt - w + 1, w)
    joint = y[0] & y[1]
    jprof = fit_profile(joint[tr], bins[tr], nb)
    read = readout_profiles(prof, jprof, w, period)
    # telemetry side: identical to the above unless a control swaps the sensor
    t_bins, t_read = bins, read
    if "telemetry_period" in cfg or "telemetry_offset" in cfg:
        t_per = cfg.get("telemetry_period", period)
        t_bins = phase_bins(cfg.get("telemetry_offset", off), nt, nb, t_per)
        t_read = readout_profiles(np.stack([fit_profile(y[q][tr], t_bins[tr], nb) for q in (0, 1)]),
                                  fit_profile(joint[tr], t_bins[tr], nb), w, t_per)
    trk = {k: track_phase(y[:, ix], prof, read, period) for k, ix in (("train", fit_tr), ("val", va), ("test", te))}
    idx = {"train": fit_tr, "val": va, "test": te}
    log("phase tracker done")

    results, losses, keep = {}, {}, {}
    tasks = [("A1_q0", grid1, lambda ix: y[0][ix][:, grid1]), ("A1_q1", grid1, lambda ix: y[1][ix][:, grid1]),
             ("A2_joint", grid2, lambda ix: window_target(y[:, ix], grid2, w))]
    for name, grid, target in tasks:
        d = {k: _dataset(y[:, ix], trk[k], t_read, t_bins[ix], grid, target(ix)) for k, ix in idx.items()}
        base = float(target(tr).mean())
        yv, yt = d["val"][4], d["test"][4]
        q = {"A1_q0": 0, "A1_q1": 1}.get(name)
        ro = q if q is not None else 3  # which phase function is the physical prediction for this target

        def physical(ix):
            """Known model: independent shots whose rate depends on vibration phase only."""
            return t_read[ro][t_bins[ix][:, grid]].ravel()
        preds = {"constant": {"val": np.full(len(yv), base), "test": np.full(len(yt), base)},
                 "physical_phase_model": {"val": physical(va), "test": physical(te)}}
        preds["qubit_only_tracker"] = {k: np.clip(trk[k][ro][:, grid].ravel(), 1e-6, 1 - 1e-6) for k in ("val", "test")}
        fitted = {}
        for fam, cols in (("history", (0,)), ("telemetry", (1,)), ("combined", (0, 1))):
            Xs = {k: np.hstack([d[k][c] for c in cols]) for k in d}
            for m in cfg["models"]:
                pv, pt = fit_predict(m, seed, Xs["train"], d["train"][4], Xs["val"], Xs["test"])
                preds[f"{fam}:{m}"] = {"val": pv, "test": pt}
                fitted[f"{fam}:{m}"] = cols
            log(f"{name} {fam} fitted")
        val = {k: float(log_loss_bits(yv, v["val"]).mean()) for k, v in preds.items()}
        pick = lambda fams: min((k for k in val if k.split(":")[0] in fams), key=val.get)  # noqa: E731
        best = {"history": pick({"history", "qubit_only_tracker"}), "telemetry": pick({"telemetry", "physical_phase_model"}),
                "combined": pick({"combined"})}
        per = {k: log_loss_bits(yt, v["test"]).reshape(len(te), -1).sum(1) for k, v in preds.items()}
        results[name] = {"train_base_rate": base, "selected_on_validation": best, "validation_log_loss": val,
                         "test": {k: summary(yt, v["test"], base) for k, v in preds.items()},
                         "reliability": {f: reliability(yt, preds[b]["test"]) for f, b in best.items()}}
        losses[name] = {"per_seq": per, "best": best, "n": np.full(len(te), len(grid))}
        keep[name] = {f: preds[b]["test"].astype(np.float32) for f, b in best.items()} | {"y": yt}
    return {"results": results, "losses": losses, "split": {k: [int(v[0]), int(v[-1])] for k, v in sp.items()},
            "profiles": prof, "readouts": read, "pred": keep, "tracked_test": trk["test"][:2], "idx": sp}


def contrast(losses, tasks, worse, better, cfg, seed=0):
    """Mean log-loss reduction (bits/sample) from `worse` to `better`, with sequence-block bootstrap."""
    d = sum(losses[t]["per_seq"][losses[t]["best"].get(worse, worse)] -
            losses[t]["per_seq"][losses[t]["best"].get(better, better)] for t in tasks)
    n = sum(losses[t]["n"] for t in tasks)
    r = block_bootstrap_mean(d, n, cfg["block"], cfg["n_boot"], seed, cfg["alpha"])
    c = sum(losses[t]["per_seq"]["constant"] for t in tasks)
    r["relative_to_constant"] = float(d.sum() / c.sum())
    r["relative_ci_low"] = float(r["ci_low"] * n.sum() / c.sum())
    r["relative_ci_high"] = float(r["ci_high"] * n.sum() / c.sum())
    return r


def primary(losses, cfg):
    p = {"P1_outcome": contrast(losses, ["A1_q0", "A1_q1"], "history", "combined", cfg),
         "P2_error_events": contrast(losses, ["A2_joint"], "history", "combined", cfg)}
    rej, adj = holm([v["p_one_sided"] for v in p.values()], cfg["alpha"])
    for (k, v), a in zip(p.items(), adj):
        v["p_holm"] = float(a)
        sig = a <= cfg["alpha"] and v["ci_low"] > 0
        v["verdict"] = ("reject H0 (meaningful)" if sig and v["relative_ci_low"] >= cfg["mme"] else
                        "reject H0 (below meaningful effect)" if sig and v["relative_ci_high"] < cfg["mme"] else
                        "reject H0 (size inconclusive)" if sig else "do not reject H0")
    return p


def cross_qubit(y, off, ix, nb, first, seed, n_perm):
    """Common-cause test: MI between qubits, and MI left after conditioning on vibration phase."""
    b = phase_bins(off[ix], y.shape[2], nb)[:, first:].ravel().astype(np.int64)
    a, c = (y[q][ix][:, first:].ravel().astype(np.int64) for q in (0, 1))
    mi = mutual_information(np.bincount(2 * a + c, minlength=4).reshape(2, 2))
    obs, null = conditional_mi(a, c, b, nb, np.random.default_rng(seed), n_perm)
    return {"mi_bits": mi, "conditional_mi_bits": obs, "null_mean": float(null.mean()), "null_sd": float(null.std(ddof=1)),
            "excess_bits": float(obs - null.mean()), "p_one_sided": float((1 + (null >= obs).sum()) / (n_perm + 1)),
            "fraction_explained_by_phase": float(1 - (obs - null.mean()) / mi) if mi > 0 else None}


def autocorrelation(y, max_lag=2000, step=1):
    """Mean within-sequence autocorrelation via FFT, in time order."""
    x = y.astype(float) - y.mean()
    n = x.shape[1]
    f = np.fft.rfft(x, 2 * n, axis=1)
    ac = np.fft.irfft(np.abs(f) ** 2, axis=1)[:, :max_lag].sum(0) / (len(x) * (n - np.arange(max_lag)))
    return (ac / ac[0])[::step]


def config(profile="standard"):
    import yaml

    from ..runinfo import ROOT
    c = yaml.safe_load((ROOT / "configs/environmental.yaml").read_text())
    return {**{k: v for k, v in c.items() if k not in ("profiles", "split")}, **c["split"], **c["profiles"][profile],
            "profile": profile}


__all__ = ["synthetic", "run_tasks", "primary", "contrast", "cross_qubit", "autocorrelation", "h2"]
