"""EXPLORATORY analyses, specified after the primary result was seen. They cannot change a verdict."""
from __future__ import annotations

import numpy as np
from scipy import signal

from ..datasets import epfl
from ..predictors.features import history, readout_profiles, stack, telemetry
from ..predictors.models import fit_predict
from ..statistics.inference import block_bootstrap_mean
from ..statistics.information import conditional_mi, log_loss_bits, mutual_information
from ..telemetry.phase import PERIOD_MS, fit_profile, phase_bins, track_phase
from . import env


def ablation(y, off, cfg):
    """Which kind of history carries the information that phase does not? Logistic models, Q0 target."""
    sp = env.split(len(off), cfg)
    nb, nt = cfg["phase_bins"], y.shape[2]
    b = phase_bins(off, nt, nb)
    tr, te = sp["train"], sp["test"]
    prof = np.stack([fit_profile(y[q][tr], b[tr], nb) for q in (0, 1)])
    read = readout_profiles(prof, fit_profile(y[0][tr] & y[1][tr], b[tr], nb), cfg["window"])
    t = np.arange(cfg["first_shot"], nt)
    sets = {k: (stack(history(y[:, ix], track_phase(y[:, ix], prof, read), t), telemetry(read, b[ix], t)), y[0][ix][:, t].ravel())
            for k, ix in (("train", tr[::8]), ("test", te))}
    names = sets["train"][0][1]
    groups = {"phase only": [], "own last 5 shots": ["q0_lag"], "other qubit's last 5 shots": ["q1_lag"],
              "rolling 5-80 ms": ["q0_roll", "q1_roll"], "one and two periods ago": ["q0_per", "q1_per"],
              "sequence average": ["q0_sofar", "q1_sofar"], "all history": ["q0_", "q1_", "track"]}
    out = {}
    for g, pre in groups.items():
        cols = [i for i, n in enumerate(names) if n.startswith("phase") or any(n.startswith(p) for p in pre)]
        (Xa, _), ya = sets["train"]
        (Xt, _), yt = sets["test"]
        p = fit_predict("logistic", 0, Xa[:, cols], ya, Xt[:, cols])[0]
        out[g] = log_loss_bits(yt, p).reshape(len(te), -1).sum(1)
    c = log_loss_bits(sets["test"][1], y[0][tr].mean()).sum()
    n = np.full(len(te), len(t))
    ref = out["phase only"]
    return {g: {"skill": float(1 - v.sum() / c), "gain_over_phase_relative": float((ref - v).sum() / c),
                **{k: block_bootstrap_mean(ref - v, n, cfg["block"], 2000, 0, .01)[k] for k in ("ci_low", "ci_high", "se")}}
            for g, v in out.items()}


def residual_correlation(y, off, cfg, n_perm=100):
    """Is the S3 residual due to coarse phase, slow drift, cycle-to-cycle strength, or same-shot coupling?

    Conditioning on finer information should shrink it. The last row permutes shots only among the same phase
    bin *within +-20 ms of the same burst*, so any residual there is not explained by a common burst amplitude.
    """
    te = env.split(len(off), cfg)["test"]
    rng = np.random.default_rng(0)
    out = {}
    for name, nb in (("3 ms phase bins", 238), ("1 ms phase bins", 714)):
        z = phase_bins(off[te], y.shape[2], nb).ravel().astype(np.int64)
        a, c = (y[q][te].ravel().astype(np.int64) for q in (0, 1))
        o, null = conditional_mi(a, c, z, nb, rng, n_perm)
        out[name] = {"excess_bits": float(o - null.mean()), "z": float((o - null.mean()) / null.std(ddof=1))}
    # local permutation: joint counts against counts with Q1 shifted by a few ms inside the same burst
    joint = float((y[0][te] & y[1][te]).mean())
    curve = {}
    for k in range(-30, 31):
        a = y[0][te][:, max(0, -k): y.shape[2] - max(0, k)]
        b = y[1][te][:, max(0, k): y.shape[2] - max(0, -k)]
        curve[k] = float((a & b).mean())
    near = np.mean([curve[k] for k in (-5, -4, -3, -2, 2, 3, 4, 5)])
    n = y[0][te].size
    out["same_shot_vs_2_to_5ms_offsets"] = {"joint_rate_same_shot": joint, "joint_rate_nearby": float(near),
                                            "ratio": joint / near, "z_poisson": float((joint - near) * np.sqrt(n / (near * 1.125)))}
    out["lagged_joint_rate"] = {str(k): v for k, v in curve.items()}
    b = phase_bins(off[te], y.shape[2], 238)
    prof = np.stack([fit_profile(y[q][te], b, 238, smooth=1, prior=0) for q in (0, 1)])
    out["joint_rate_expected_from_phase_only"] = float((prof[0][b] * prof[1][b]).mean())
    return out


def drift(y, cfg, block=100):
    r = [y[:, a:a + block].mean((1, 2)).tolist() for a in range(0, y.shape[1], block)]
    e = np.array(r)
    per = y.sum(2).astype(float)  # events per sequence
    return {"block": block, "event_rate": r, "relative_sd_between_blocks": (e.std(0, ddof=1) / e.mean(0)).tolist(),
            "fano_factor_per_sequence": (per.var(1, ddof=1) / per.mean(1)).tolist(),
            "corr_block_rates_q0_q1": float(np.corrcoef(e.T)[0, 1])}


def coherence(y, off):
    """Magnitude-squared coherence between |acceleration| and excitation in the ten raw sequences."""
    v, fs = epfl.load_vibration()
    k = int(fs // 1000)
    out = {}
    start = int(round(.499995 * fs))
    acc = np.abs(v)[:, start: start + 4096 * k].reshape(10, 4096, k).mean(2)
    ev = y.sum(0)[:10].astype(float)
    for name, e in (("aligned", ev), ("sequence-shuffled", ev[np.roll(np.arange(10), 3)])):
        f, _ = signal.welch(acc[0], 1000, nperseg=2048)
        pxy = np.mean([signal.csd(acc[j], e[j], 1000, nperseg=2048)[1] for j in range(10)], 0)
        pxx = np.mean([signal.welch(acc[j], 1000, nperseg=2048)[1] for j in range(10)], 0)
        pyy = np.mean([signal.welch(e[j], 1000, nperseg=2048)[1] for j in range(10)], 0)
        out[name] = (np.abs(pxy) ** 2 / (pxx * pyy)).tolist()
    return {"frequency_hz": f.tolist(), "coherence": out, "pulse_tube_hz": 1000 / PERIOD_MS,
            "note": "about 30 effective averages; expected coherence bias under independence is about 0.03-0.1"}


def analyse(y, off, cfg):
    te = env.split(len(off), cfg)["test"]
    c = np.bincount((2 * y[0][te] + y[1][te]).ravel(), minlength=4).reshape(2, 2)
    return {"ablation_q0": ablation(y, off, cfg), "residual_correlation": residual_correlation(y, off, cfg),
            "drift": drift(y, cfg), "coherence": coherence(y, off), "unconditional_mi": mutual_information(c)}
