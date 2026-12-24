"""Sudden disturbances: an electromagnetic hammer strikes the refrigerator while a transmon is read every 1 ms.

Data: EPFL runs 320/321 (hammer strikes), 418/419 ("air shot": hammer driven, nothing struck). The accelerometer trace
is ONE separate 35 s record that shares the trigger with the readout; it is not simultaneous with each qubit record.
"""
from __future__ import annotations

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier

from ..datasets.epfl import raw_dir
from ..statistics.information import log_loss_bits
from ..telemetry.phase import fit_profile, track_phase
from . import matched as M

PERIOD = 1000.0               # hammer period in shots (ms)
LAGS = (1, 2, 3, 5, 10, 20)


def reference_envelope():
    """1 ms RMS acceleration (V) starting at the first readout trigger, plus the vibration onset times (ms)."""
    t, v, g = np.load(raw_dir() / "FigS9/320.npy")
    i0 = int(np.flatnonzero(g > .1)[0])
    k = int(round(1e-3 / (t[1] - t[0])))
    x = v[i0:] - np.median(v)
    m = len(x) // k
    return np.sqrt((x[:m * k].reshape(m, k) ** 2).mean(1)), k


def onsets(env, factor=6.0, dead=500):
    """Threshold crossings of the envelope: `factor` times its median, at least `dead` ms apart."""
    hit = np.flatnonzero(env > factor * np.median(env))
    keep = [hit[0]]
    for h in hit[1:]:
        if h - keep[-1] > dead:
            keep.append(h)
    return np.array(keep)


def air_shot_sensor_is_a_copy() -> bool:
    """The archived vibration file for the air shot is byte-identical to the hammer file (authors' save-cell slip)."""
    a, b = (np.load(raw_dir() / f"FigS9/{k}.npy", mmap_mode="r")[1] for k in (320, 418))
    return bool(np.array_equal(a, b))


def load_states(run: int):
    """Binary outcome (1 = not G) from the stored in-phase quadrature; threshold from separate G/E preparations."""
    g, e = (np.load(raw_dir() / f"FigS9/{k}.npy")[0] for k in (318, 319))
    xy = np.stack([np.r_[g, e].real, np.r_[g, e].imag], 1)
    mu = xy.mean(0)
    u = np.linalg.svd((xy - mu)[::16], full_matrices=False)[2][0]
    pg, pe = ((np.stack([c.real, c.imag], 1) - mu) @ u for c in (g, e))
    if np.median(pg) > np.median(pe):
        pg, pe = -pg, -pe
    r = np.load(raw_dir() / f"FigS9/{run}_r.npy", mmap_mode="r")[0]
    # the stored axis has an unknown sign and scale: anchor it on the majority (ground) cloud and the G-E distance
    s = np.asarray(r[::50]).ravel()
    lo, hi = np.quantile(s, [.0005, .9995])
    c = np.median(s)
    sign = 1.0 if hi - c > c - lo else -1.0
    return r, sign, c, pg, pe


def binarise(run: int):
    r, sign, c, pg, pe = load_states(run)
    sd_ref = 1.4826 * np.median(np.abs(pg - np.median(pg)))
    s = np.asarray(r[::50]).ravel()
    sd = 1.4826 * np.median(np.abs(s - c))
    thr = .5 * (np.median(pe) - np.median(pg)) / sd_ref * sd      # half the G-E distance, in units of the G width
    y = np.empty(r.shape, np.uint8)
    for a in range(0, len(r), 100):
        y[a:a + 100] = sign * (np.asarray(r[a:a + 100]) - c) > thr
    info = {"separation_in_sigma": float((np.median(pe) - np.median(pg)) / sd_ref), "axis_sign": sign,
            "reference_error_G": float((pg - np.median(pg) > thr / sd * sd_ref).mean()),
            "reference_error_E": float((pg.size and (pe - np.median(pg) <= thr / sd * sd_ref)).mean()), "rate": float(y.mean())}
    return y, info


def history_block(y, trk, t):
    """Causal outcome features at shots t; `trk` is the qubit-only tracker that learns the hammer schedule."""
    cs = np.concatenate([np.zeros((len(y), 1), np.float32), np.cumsum(y, 1, dtype=np.float32)], 1)
    f = [y[:, t - k] for k in LAGS]
    f += [(cs[:, t] - cs[:, np.maximum(t - w, 0)]) / w for w in (5, 20, 80, 300)]
    f += [np.log(trk[0][:, t]), trk[1][:, t], trk[2][:, t]]
    return np.stack([np.asarray(v, np.float32).ravel() for v in f], 1)


def sensor_block(env, on, shift, t):
    """Causal accelerometer features at shots t (readings up to t-1); same number of columns as the history block.

    `shift` (one per record, ms) displaces the sensor stream: 0 for the real sensor, random for a sham."""
    n = len(env)
    le = np.log(env + 1e-4)
    cs = np.r_[0, np.cumsum(env)]
    since = np.arange(n) - np.r_[-10 ** 6, on][np.searchsorted(on, np.arange(n), side="right")]
    since = np.minimum(since, 2000).astype(np.float32)
    out = []
    for s in np.atleast_1d(shift):
        i = (t - 1 + int(s)) % n
        g = [le[(i - k + 1) % n] for k in LAGS]
        g += [np.log((cs[i + 1] - cs[np.maximum(i + 1 - w, 0)]) / w + 1e-4) for w in (5, 20, 80, 300)]
        g += [since[i], np.minimum(since[i], 100), (since[i] < 50).astype(np.float32)]
        out.append(np.stack(g, 1).astype(np.float32))
    return np.concatenate(out)


def _clf(seed):
    return HistGradientBoostingClassifier(learning_rate=.08, max_iter=120, max_leaf_nodes=15, min_samples_leaf=1000,
                                          l2_regularization=5., early_stopping=False, random_state=seed)


ARMS = {"history": (True, False), "sensor": (False, True), "both": (True, True), "neither": (False, False)}


class Features:
    """Builds the same 26 columns for every arm; a block that an arm may not see is replaced by its sham."""

    def __init__(self, y, trk, env, on, t0, seed):
        self.y, self.trk, self.env, self.on, self.t0 = y, trk, env, on, t0
        rng = np.random.default_rng(seed)
        self.span = y.shape[1] - t0
        self.h_shift = rng.integers(int(.2 * self.span), int(.8 * self.span), len(y))   # sham history: other time, same record
        self.s_shift = rng.integers(0, len(env), len(y))                               # sham sensor: random phase

    def __call__(self, j, t, arm):
        uh, us = ARMS[arm]
        th = t if uh else self.t0 + (t - self.t0 + self.h_shift[j]) % self.span
        return np.hstack([history_block(self.y[j:j + 1], self.trk[:, j:j + 1], th),
                          sensor_block(self.env, self.on, 0 if us else self.s_shift[j], t)])


def _track(y, prof, read, period):
    k = track_phase(y[None], prof, read, period)
    k[0] = np.clip(k[0], 1e-6, 1 - 1e-6)
    return k


def split(n, cfg):
    a = int(cfg["train_frac"] * n)
    return np.arange(0, a), np.arange(a + cfg["gap"], n)


def run_tasks(y, env, cfg, log=print, period=PERIOD, on=None):
    """Chronological record split; one learner, equal column counts. Scores log loss of every test shot."""
    n, nt = y.shape
    atr, ate = split(n, cfg)
    tr, te = atr[:: cfg["train_every"]], ate[:: cfg["test_every"]]
    nb = cfg["phase_bins"]
    # every record starts on a trigger, so shot index modulo the period is the hammer phase (used for training labels
    # and for the `schedule_known` reference; no arm receives the shot index)
    bins = np.minimum((np.mod(np.arange(nt), period) / period * nb).astype(int), nb - 1)
    prof = fit_profile(y[atr], np.broadcast_to(bins, (len(atr), nt)), nb, smooth=1)[None]
    ang = 2 * np.pi * (np.arange(nb) + .5) / nb
    read = np.stack([prof[0], np.sin(ang), np.cos(ang)])
    on = onsets(env) if on is None else on
    t = np.arange(cfg["first_shot"], nt)
    ftr = Features(y[tr], _track(y[tr], prof, read, period), env, on, cfg["first_shot"], [cfg["seed"], 1])
    fte = Features(y[te], _track(y[te], prof, read, period), env, on, cfg["first_shot"], [cfg["seed"], 2])
    log("shock tracker done")
    rng = np.random.default_rng(cfg["seed"])
    tt = [np.sort(rng.choice(t, len(t) // cfg["shot_stride"], replace=False)) for _ in tr]
    ytr = np.concatenate([y[i][k] for i, k in zip(tr, tt)])
    yte = y[te][:, t]
    base = float(y[atr].mean())
    loss = {"constant": log_loss_bits(yte, base), "schedule_known": log_loss_bits(yte, np.broadcast_to(prof[0][bins[t]], yte.shape))}
    pred = {}
    for arm in ARMS:
        m = _clf(cfg["seed"]).fit(np.concatenate([ftr(j, k, arm) for j, k in enumerate(tt)]), ytr)
        pred[arm] = np.stack([m.predict_proba(fte(j, t, arm))[:, 1] for j in range(len(te))])
        loss[arm] = log_loss_bits(yte, np.clip(pred[arm], 1e-7, 1 - 1e-7))
        log(f"shock arm {arm} done")
    return {"loss": loss, "pred": pred, "y": yte, "t": t, "profile": prof[0], "onsets": on, "bins": bins, "base": base}


def gain(res, worse, better, cfg, mask=None):
    """Relative log-loss gain; bootstrap unit = one 32.8 s record."""
    m = slice(None) if mask is None else mask
    f = lambda k: res["loss"][k][:, m].sum(1)  # noqa: E731
    return M.paired_gain(f(worse), f(better), f("constant"), np.arange(len(res["y"])), cfg["n_boot"], cfg["seed"], cfg["alpha"])


def by_shock_number(res, cfg):
    """Cold start: gain as a function of how many hammer strikes the qubit record has already contained."""
    out = []
    for lo, hi in ((0, 1), (1, 2), (2, 4), (4, 8), (8, 16), (16, 32)):
        s = np.searchsorted(res["onsets"], res["t"], side="right")
        m = (s >= lo + 1) & (s < hi + 1)
        if m.any():
            skill = {k: float(1 - v[:, m].sum() / res["loss"]["constant"][:, m].sum()) for k, v in res["loss"].items()}
            out.append({"previous_strikes": [lo, hi - 1], "skill": skill, "sensor_over_history": gain(res, "history", "both", cfg, m)})
    return out


def excess(y, on, lo=-400, hi=500):
    """Outcome rate around each sensor onset, one row per record: (records, tau)."""
    k = on[(on + lo >= 0) & (on + hi <= y.shape[1])]
    return np.mean([y[:, o + lo:o + hi] for o in k], 0), np.arange(lo, hi)


def early_warning(y, env, cfg, on=None):
    """How much of a strike's damage is still avoidable once an alarm has sounded, for a strike nobody announced?

    Sensor alarm: reading that crosses threshold (available 1 ms later). History alarm: CUSUM on qubit outcomes, its
    threshold set on training records for the same false-alarm budget as stated in the config.
    """
    on = onsets(env) if on is None else on
    atr, ate = split(len(y), cfg)
    prof, tau = excess(y[atr], on)
    quiet = (tau >= -400) & (tau < -50)
    l0 = float(prof[:, quiet].mean())
    act = (tau >= 0) & (tau < 50)
    l1 = max(float(prof[:, act].mean()), 1.05 * l0)
    s1, s0 = np.log(l1 / l0), np.log((1 - l1) / (1 - l0))

    def segments(ix):
        k = on[(on - 400 >= 0) & (on + 500 <= y.shape[1])]
        return np.concatenate([y[ix][:, o - 400:o + 500] for o in k]).astype(np.int8)

    def cusum(seg):
        c, out = np.zeros(len(seg)), np.empty(seg.shape, np.float32)
        for i in range(seg.shape[1]):
            c = np.maximum(0, c + np.where(seg[:, i] > 0, s1, s0))
            out[:, i] = c
        return out
    Ctr = cusum(segments(atr[::4]))[:, :350]
    # false alarms = up-crossings inside quiet windows, per second of quiet time
    best = None
    for h in np.linspace(.5, 14, 109):
        up = ((Ctr[:, 1:] >= h) & (Ctr[:, :-1] < h)).sum() / (Ctr.size / 1e3)
        if up <= cfg["false_alarms_per_s"]:
            best = (float(h), float(up))
            break
    h, _ = best if best else (14., 0.)
    seg = segments(ate)
    Cte = cusum(seg)
    fa = float(((Cte[:, 1:350] >= h) & (Cte[:, :349] < h)).sum() / (Cte[:, :350].size / 1e3))
    post = Cte[:, 400:] >= h
    hit = post.any(1)
    delay = np.where(hit, post.argmax(1) + 1, 10 ** 6)            # +1: outcome is known one shot later
    rate, tau = excess(y[ate], on)
    ex = rate - rate[:, quiet].mean(1, keepdims=True)
    after = ex[:, tau >= 0]
    total = after.sum(1)
    rng = np.random.default_rng(cfg["seed"])
    ix = rng.integers(0, len(after), (2000, len(after)))

    def frac(weight):
        """Share of the excess that falls after the alarm; weight(tau) = P(alarm already raised)."""
        v = (after * weight).sum(1)
        b = v[ix].sum(1) / total[ix].sum(1)
        return {"share": float(v.sum() / total.sum()), "ci99": np.quantile(b, [.005, .995]).tolist()}
    tt = np.arange(after.shape[1])
    grid = {str(d): frac(tt >= d) for d in (1, 2, 5, 10, 20, 50, 100)}
    m = after.mean(0)
    b = after[ix[:500]].mean(1)
    onset = lambda v: int(np.argmax(np.convolve(v, np.ones(3) / 3, "same") > .5 * np.convolve(v, np.ones(3) / 3, "same").max()))  # noqa: E731
    return {"rate_quiet": l0, "rate_first_50ms": l1, "excess_events_per_strike": float(total.mean() ),
            "excess_se": float(total.std(ddof=1) / np.sqrt(len(total))), "sensor_share_avoidable_by_latency_ms": grid,
            "qubit_half_rise_ms_after_sensor": {"median": onset(m), "ci99": np.quantile([onset(v) for v in b], [.005, .995]).tolist()},
            "history_alarm": {"threshold": h, "false_alarms_per_s": fa, "detected_within_500ms": float(hit.mean()),
                              "median_delay_ms": float(np.median(delay)) if hit.mean() > .5 else None,
                              "avoidable": frac(np.array([(delay <= d).mean() for d in tt]))},
            "profile_tau_ms": tau[::1].tolist(), "profile_rate": rate.mean(0).tolist()}


def air_shot(y_hit, y_air, on, cfg):
    """Negative control: identical trigger and drive current, but the hammer strikes nothing."""
    out = {}
    for k, y in (("strike", y_hit), ("air_shot", y_air)):
        r, tau = excess(y, on)
        q, a = r[:, (tau >= -400) & (tau < -50)].mean(1), r[:, (tau >= 0) & (tau < 200)].mean(1)
        d = a - q
        out[k] = {"quiet_rate": float(q.mean()), "rate_0_200ms": float(a.mean()), "excess": float(d.mean()),
                  "se": float(d.std(ddof=1) / np.sqrt(len(d))), "z": float(d.mean() / (d.std(ddof=1) / np.sqrt(len(d)))),
                  "profile": r.mean(0).tolist()}
    return out


def synthetic(n_rec, n_shots, env, on, seed, coupled=True, base=.01, peak=.06, tau=60.):
    """SYNTHETIC records: excitation probability jumps at each onset and decays; null world has a constant rate."""
    rng = np.random.default_rng(seed)
    p = np.full(n_shots, base)
    if coupled:
        for o in on:
            m = np.arange(n_shots) >= o
            p = p + np.where(m, (peak - base) * np.exp(-(np.arange(n_shots) - o) / tau), 0)
    return (rng.random((n_rec, n_shots)) < p).astype(np.uint8)
