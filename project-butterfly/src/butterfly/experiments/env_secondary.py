"""Controls (NC1-NC4) and secondary analyses (S1-S6) of the preregistration."""
from __future__ import annotations

import numpy as np
from scipy import signal
from scipy.special import expit

from ..datasets import epfl
from ..predictors.features import history, readout_profiles, stack, telemetry
from ..predictors.models import make
from ..statistics.inference import block_bootstrap_mean
from ..statistics.information import log_loss_bits, mutual_information
from ..telemetry.phase import PERIOD_MS, causal_offset, fit_profile, phase_bins, track_phase
from . import env


def _phase_losses(y, off, prof, base, first, period=PERIOD_MS):
    """Per-sequence constant-rate and phase-model losses summed over qubits, plus sample counts."""
    b = phase_bins(off, y.shape[2], prof.shape[1], period)[:, first:]
    c = sum(log_loss_bits(y[q][:, first:], base[q]).sum(1) for q in (0, 1))
    m = sum(log_loss_bits(y[q][:, first:], prof[q][b]).sum(1) for q in (0, 1))
    return c, m, np.full(len(off), 2 * b.shape[1])


def nc1_permuted(y, off, cfg, log=print):
    return _control(y, np.random.default_rng([cfg["seed"], 1]).permutation(off), cfg, log)


def _control(y, off, cfg, log, **info):
    r = env.run_tasks(y, off, cfg, cfg["seed"], log)
    return info | {"primary": env.primary(r["losses"], cfg),
                   "telemetry_skill": {t: v["test"][v["selected_on_validation"]["telemetry"]]["skill"] for t, v in r["results"].items()}}


def nc3_wrong_period(y, off, cfg, log=print):
    """Preregistered NC3. FAILS by design flaw: see clock_coherence and the deviations log."""
    return _control(y, off, cfg | {"period": 1.1 * PERIOD_MS}, log, period_ms=1.1 * PERIOD_MS)


def nc3b_unrelated_sensor(y, off, cfg, log=print):
    """Post hoc replacement: a periodic sensor whose phase is independent of the pulse tube; history side intact."""
    o = np.random.default_rng([cfg["seed"], 3]).uniform(0, 1.1 * PERIOD_MS, len(off))
    return _control(y, off, cfg | {"telemetry_period": 1.1 * PERIOD_MS, "telemetry_offset": o}, log, period_ms=1.1 * PERIOD_MS)


def nc3c_wrong_period_telemetry_only(y, off, cfg, log=print):
    """Post hoc diagnostic: true offsets read with a 10 % wrong clock, history side intact."""
    return _control(y, off, cfg | {"telemetry_period": 1.1 * PERIOD_MS}, log, period_ms=1.1 * PERIOD_MS)


def clock_coherence(y, off, cfg):
    """Why NC3 fails: a wrong period still orders shots by true phase when a record spans few cycles.

    coherence: mean resultant length of the true phase inside each wrong-phase bin (0 none, 1 perfect).
    Skill with permuted offsets must vanish at every period if nothing else leaks.
    """
    sp, nb, first, nt = env.split(len(off), cfg), cfg["phase_bins"], cfg["first_shot"], y.shape[2]
    tr, te = sp["train"], sp["test"]
    perm = np.random.default_rng([cfg["seed"], 5]).permutation(off)
    z = np.exp(2j * np.pi * (off[te][:, None] + np.arange(first, nt)) / PERIOD_MS).ravel()

    def skill(o, per):
        c = m = 0.
        for q in (0, 1):
            Y = y[q][:, first:]
            p = fit_profile(Y[tr], phase_bins(o[tr] + first, nt - first, nb, per), nb)
            m += log_loss_bits(Y[te], p[phase_bins(o[te] + first, nt - first, nb, per)]).sum()
            c += log_loss_bits(Y[te], float(Y[tr].mean())).sum()
        return float(1 - m / c)
    rows = []
    for k in (1, 1.05, 1.1, 1.25, 1.618, .7, .2, .1237, .0617):
        w = phase_bins(off[te] + first, nt - first, nb, k * PERIOD_MS).ravel()
        n = np.bincount(w, minlength=nb)
        r = np.abs(np.bincount(w, z.real, nb) + 1j * np.bincount(w, z.imag, nb)) / np.maximum(n, 1)
        rows.append({"period_ratio": k, "coherence": float((r * n).sum() / n.sum()), "skill": skill(off, k * PERIOD_MS),
                     "skill_offsets_permuted": skill(perm, k * PERIOD_MS)})
    return {"cycles_per_scored_record": (nt - first) / PERIOD_MS, "rows": rows}


def light(y, off, cfg, n_perm):
    """Everything that needs only the fitted phase profile."""
    sp = env.split(len(off), cfg)
    tr, te = sp["train"], sp["test"]
    nb, first, nt = cfg["phase_bins"], cfg["first_shot"], y.shape[2]
    prof = np.stack([fit_profile(y[q][tr], phase_bins(off[tr], nt, nb), nb) for q in (0, 1)])
    base = [float(y[q][tr].mean()) for q in (0, 1)]
    rng = np.random.default_rng([cfg["seed"], 2])
    boot = lambda c, m, n: block_bootstrap_mean(c - m, n, cfg["block"], cfg["n_boot"], cfg["seed"], cfg["alpha"]) | {  # noqa: E731
        "skill": float(1 - m.sum() / c.sum())}
    yt, ot = y[:, te], off[te]
    out = {"PC_telemetry_vs_constant": boot(*_phase_losses(yt, ot, prof, base, first))}
    out["NC2_random_shift"] = boot(*_phase_losses(yt, ot + rng.uniform(0, PERIOD_MS, len(te)), prof, base, first))

    # S5: timing error added to telemetry at test time
    out["S5_jitter"] = [{"sigma_ms": s, "skill": boot(*_phase_losses(
        yt, ot + rng.normal(0, s, len(te)) if s else ot, prof, base, first))["skill"]}
        for s in (0, 1, 3, 5, 10, 20, 40, 80, 200)]

    # S4: held-out qubit: Q0's profile, rescaled only by Q1's training mean rate
    b = phase_bins(ot, nt, nb)[:, first:]
    for a, c in ((0, 1), (1, 0)):
        p = np.clip(prof[a][b] * base[c] / base[a], 1e-6, .999)
        out[f"S4_profile_q{a}_on_q{c}_skill"] = float(1 - log_loss_bits(yt[c][:, first:], p).sum() /
                                                      log_loss_bits(yt[c][:, first:], base[c]).sum())

    # S6: skill against number of shots observed in the sequence
    trk = track_phase(yt, prof)
    edges = np.r_[0, 50, 100, 200, 300, 400, 600, 800, 1000, 1400, 2000, 3000, nt]
    bb = phase_bins(ot, nt, nb)
    rows = []
    for a, e in zip(edges[:-1], edges[1:]):
        L = {k: sum(log_loss_bits(yt[q][:, a:e], v[q]).sum() for q in (0, 1)) for k, v in {
            "constant": base, "telemetry": [prof[q][bb[:, a:e]] for q in (0, 1)], "tracker": trk[:, :, a:e]}.items()}
        rows.append({"from": int(a), "to": int(e), "telemetry_skill": float(1 - L["telemetry"] / L["constant"]),
                     "tracker_skill": float(1 - L["tracker"] / L["constant"])})
    out["S6_cold_start"] = rows
    out["S3_cross_qubit"] = env.cross_qubit(y, off, te, nb, 0, cfg["seed"], n_perm)
    out["autocorrelation"] = env.autocorrelation(y[0][tr[::4]]).tolist()
    out["profiles"] = prof.tolist()
    return out


def nc4_pulse_tube_off(cfg, n_perm=2000):
    """Tube-on and tube-off recordings (Fig. 2) processed identically; 1-D midpoint threshold on I."""
    raw = epfl.raw_dir() / "Fig2"
    out = {}
    for name, pat in (("off", "*774, 797*_r.npy"), ("on", "*582*_r.npy")):
        r = np.load(next(raw.glob(pat)))
        # both qubits: G at negative I, as stored; midpoint between G and E peaks is ~0 in stored units
        y = np.stack([(r[q] / epfl.NORMS[q] > 0) for q in (0, 1)]).astype(np.uint8)
        ac = env.autocorrelation(y[0], 1500)
        noise = float(np.std(ac[100:600]))
        k = int(round(PERIOD_MS))
        c = np.bincount((2 * y[0] + y[1]).ravel(), minlength=4).reshape(2, 2)
        rng = np.random.default_rng([cfg["seed"], 4])
        # null: circular shifts of one qubit's record against the other keep each autocorrelation
        null = [mutual_information(np.bincount((2 * np.roll(y[0], s, 1) + y[1]).ravel(), minlength=4).reshape(2, 2))
                for s in rng.integers(1000, y.shape[2] - 1000, n_perm // 10)]
        mi = mutual_information(c)
        out[name] = {"event_rate": y.mean((1, 2)).tolist(), "autocorr_at_period": float(ac[k - 5:k + 6].mean()),
                     "autocorr_background_sd": noise, "z": float(ac[k - 5:k + 6].mean() / (noise / np.sqrt(11))),
                     "mi_bits": mi, "mi_null_95": float(np.quantile(null, .95)), "counts": c.tolist(),
                     "mi_p": float((1 + sum(n >= mi for n in null)) / (len(null) + 1))}
    return out


def s1_waveform(y, off, cfg):
    """Does the raw acceleration waveform help beyond phase + tracker? Ten sequences, leave-one-out."""
    nb, first, nt = cfg["phase_bins"], cfg["first_shot"], y.shape[2]
    tr = env.split(len(off), cfg)["train"]
    tr = tr[tr >= 30]  # nothing near the ten sequences used here
    bins = phase_bins(off, nt, nb)
    prof = np.stack([fit_profile(y[q][tr], bins[tr], nb) for q in (0, 1)])
    read = readout_profiles(prof, fit_profile(y[0][tr] & y[1][tr], bins[tr], nb), cfg["window"])
    ten, sub = np.arange(10), tr[::8]
    t = np.arange(first, nt)
    X = {}
    for k, ix in (("sub", sub), ("ten", ten)):
        X[k] = stack(history(y[:, ix], track_phase(y[:, ix], prof, read), t), telemetry(read, bins[ix], t))[0]
    base_logit = np.stack([make("logistic", 0).fit(X["sub"], y[q][sub][:, t].ravel()).decision_function(X["ten"])
                           .reshape(10, -1) for q in (0, 1)], 1)  # (10, 2, T)
    v, fs = epfl.load_vibration()
    feats = []
    for lo, hi in ((None, 200), (200, 1000), (1000, 4900)):
        sos = signal.butter(4, hi if lo is None else [lo, hi], "low" if lo is None else "band", fs=fs, output="sos")
        cs = np.concatenate([np.zeros((10, 1)), np.cumsum(signal.sosfilt(sos, v, axis=1) ** 2, 1)], 1)  # causal filter
        end = np.floor((0.499995 + t * 1e-3) * fs).astype(int)  # samples strictly before the readout pulse
        for w in (5, 20, 50):
            n = int(w * 1e-3 * fs)
            feats.append(.5 * np.log((cs[:, end] - cs[:, end - n]) / n + 1e-9))
    F = np.stack(feats, -1)  # (10, T, 9)
    pb = (bins[:10][:, t] * 60 // nb)
    Y = np.stack([y[q][:10][:, t] for q in (0, 1)], 1)
    gain, coefs = np.empty(10), []
    for h in range(10):
        k = np.arange(10) != h
        Z = np.empty_like(F)
        for j in range(F.shape[2]):
            cnt = np.bincount(pb[k].ravel(), minlength=60)
            mu = np.bincount(pb[k].ravel(), F[k][..., j].ravel(), 60) / np.maximum(cnt, 1)
            Z[..., j] = F[..., j] - mu[pb]
        Z /= Z[k].std((0, 1))
        A = np.concatenate([np.ones(Z.shape[:2] + (1,)), Z], -1)
        D = np.repeat(A[:, None], 2, 1)  # same features for both qubits
        w_ = _offset_logistic(D[k].reshape(-1, D.shape[-1]), Y[k].ravel(), base_logit[k].ravel())
        # comparator gets the same intercept freedom so that only waveform features are credited
        i_ = _offset_logistic(D[k][..., :1].reshape(-1, 1), Y[k].ravel(), base_logit[k].ravel())
        p1 = expit(base_logit[h] + D[h] @ w_)
        p0 = expit(base_logit[h] + i_[0])
        gain[h] = (log_loss_bits(Y[h], p0) - log_loss_bits(Y[h], p1)).sum()
        coefs.append(w_[1:].tolist())
    r = block_bootstrap_mean(gain, np.full(10, 2 * len(t)), 1, cfg["n_boot"], cfg["seed"], cfg["alpha"])
    c = log_loss_bits(Y, Y.mean()).sum()
    signs = 1 - 2 * ((np.arange(1024)[:, None] >> np.arange(10)) & 1)
    return r | {"per_sequence_gain_bits": gain.tolist(), "relative_to_constant": float(gain.sum() / c),
                "events": int(Y.sum()), "sign_flip_p": float(np.mean(signs @ gain >= gain.sum() - 1e-12)),
                "mean_coefficients": np.mean(coefs, 0).tolist(),
                "feature_order": "bands (0-200, 200-1000, 1000-4900 Hz) x windows (5, 20, 50 ms)",
                "mde_relative_90pct": float(3.6 * r["se"] * 20 * len(t) / c)}


def _offset_logistic(X, y, off, lam=1.0, it=25):
    w = np.zeros(X.shape[1])
    R = lam * np.eye(X.shape[1])
    R[0, 0] = 1e-6
    for _ in range(it):
        p = expit(off + X @ w)
        g = X.T @ (y - p) - R @ w
        H = (X * (p * (1 - p))[:, None]).T @ X + R
        d = np.linalg.solve(H, g)
        w += d
        if np.abs(d).max() < 1e-8:
            break
    return w


def s4_other_session(y, off, cfg):
    """Apply run-751 profiles to recording 562 (other day), phase from its first 1.0 s of vibration only."""
    raw = epfl.raw_dir() / "Fig2"
    nb = cfg["phase_bins"]
    tr = env.split(len(off), cfg)["train"]
    prof = np.stack([fit_profile(y[q][tr], phase_bins(off[tr], y.shape[2], nb), nb) for q in (0, 1)])
    ref, fs = epfl.load_vibration()
    out = {}
    for name, f in (("562_tube_on", 562), ("567_tube_off", 567)):
        t_v, v, trig = np.load(raw / f"{f}_v.npy")
        r = np.load(raw / f"{f}_r.npy")
        obs = np.stack([r[q][0] / epfl.NORMS[q] > 0 for q in (0, 1)]).astype(np.uint8)
        a = v * epfl.V_TO_MS2
        a = a - np.median(a)
        o, c = causal_offset(ref[0], a, fs, 1.0)
        # both records start 0.5 s before the first shot, so run-751 offsets are comparable
        b = phase_bins([o], obs.shape[1], nb)[0]
        first = 500
        rate = obs[:, first:].mean(1)
        skill = [float(1 - log_loss_bits(obs[q, first:], prof[q][b[first:]]).sum() /
                       log_loss_bits(obs[q, first:], float(y[q][tr].mean())).sum()) for q in (0, 1)]
        scan = [float(np.mean([1 - log_loss_bits(obs[q, first:], prof[q][phase_bins([s], obs.shape[1], nb)[0][first:]]).sum() /
                               log_loss_bits(obs[q, first:], float(y[q][tr].mean())).sum() for q in (0, 1)]))
                for s in np.arange(0, PERIOD_MS, 10)]
        out[name] = {"trigger_s": float(t_v[np.argmax(trig > 1)]), "offset_ms": o, "match_correlation": c,
                     "event_rate": rate.tolist(), "skill": skill, "mean_skill": float(np.mean(skill)),
                     "rank_among_all_phases": float(np.mean(np.array(scan) >= np.mean(skill))), "scan": scan}
    return out
