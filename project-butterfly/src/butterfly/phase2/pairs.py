"""The two-qubit correlation that vibration phase does not explain: size, timing and measurement artefacts."""
from __future__ import annotations

import numpy as np

from ..datasets import epfl
from ..statistics.information import conditional_mi
from ..telemetry.phase import phase_bins

NEAR = (2, 3, 4, 5)


def lagged_joint(y, lags):
    """Per-record means of y0(t) * y1(t+k) for each lag k: array (n_lags, n_records)."""
    nt = y.shape[2]
    out = []
    for k in lags:
        a, b = y[0][:, max(0, -k): nt - max(0, k)], y[1][:, max(0, k): nt - max(0, -k)]
        out.append((a & b).mean(1))
    return np.array(out)


def _phase_counts(y, bins, nb):
    """Per-record event counts and exposure by phase bin: (2, n_rec, nb), (n_rec, nb)."""
    n = y.shape[1]
    key = (np.arange(n)[:, None] * nb + bins).ravel()
    c = np.stack([np.bincount(key, y[q].ravel(), n * nb).reshape(n, nb) for q in (0, 1)])
    return c, np.bincount(key, minlength=n * nb).reshape(n, nb).astype(float)


def same_shot_ratio(y, bins, nb, cfg, block=1):
    """Joint rate in the same shot over the mean joint rate at offsets of 2-5 ms, corrected for the shared profile.

    A steep rise of a shared rate also makes the raw ratio exceed 1. The correction is the same ratio computed from
    phase profiles (1 ms bins) of *different* records for the two qubits, so it cannot contain same-shot
    coupling. 0 excess = everything is explained by a rate that depends on phase. Bootstrap: blocks of records.
    """
    off = tuple(s * k for k in NEAR for s in (1, -1))
    J = lagged_joint(y, (0,) + off)
    C, E = _phase_counts(y, bins, nb)
    half = np.arange(y.shape[1]) % 2
    g = np.arange(y.shape[1]) // block
    n = g.max() + 1
    W = np.stack([np.bincount(np.random.default_rng([cfg["seed"], i]).integers(0, n, n), minlength=n)[g]
                  for i in range(cfg["n_boot"])]).astype(np.float32)
    W = np.vstack([np.ones(len(g), np.float32), W])            # row 0 = the data themselves
    raw = (W @ J[0]) / np.maximum(W @ J[1:].mean(0), 1e-30)
    prof = lambda q, h: (W[:, half == h] @ C[q][half == h].astype(np.float32)) / np.maximum(W[:, half == h] @ E[half == h].astype(np.float32), 1e-9)  # noqa: E731
    num = den = 0
    for h in (0, 1):
        a, b = prof(0, h), prof(1, 1 - h)
        num = num + (a * b).mean(1)
        den = den + np.mean([(a * np.roll(b, -k, 1)).mean(1) for k in off], 0)
    exp = num / np.maximum(den, 1e-30)
    lr = np.log(np.maximum(raw, 1e-12) / exp)
    est, bt = float(lr[0]), lr[1:]
    lo, hi = np.quantile(np.exp(bt), [cfg["alpha"] / 2, 1 - cfg["alpha"] / 2])
    return {"gain": float(np.exp(est) - 1), "ci_low": float(lo - 1), "ci_high": float(hi - 1),
            "p_one_sided": float((1 + np.sum(bt - est >= est)) / (len(bt) + 1)), "se": float(np.exp(bt).std(ddof=1)),
            "raw_ratio": float(raw[0]), "ratio_expected_from_shared_profile": float(exp[0]),
            "joint_events_same_shot": int((y[0] & y[1]).sum()), "blocks": int(n), "rates": [float(y[0].mean()), float(y[1].mean())]}


def lag_curves(y, m=40, n_boot=300, seed=0):
    """Cross- and auto-correlation of outcomes, as rates of coincidence normalised by the product of mean rates."""
    lags = np.arange(-m, m + 1)
    J = lagged_joint(y, lags)
    p = y[0].mean() * y[1].mean()
    rng = np.random.default_rng(seed)
    ix = rng.integers(0, J.shape[1], (n_boot, J.shape[1]))
    ci = np.quantile(np.stack([J[:, i].mean(1) for i in ix]), [.005, .995], 0) / p
    out = {"lags": lags.tolist(), "cross": (J.mean(1) / p).tolist(), "cross_ci99": ci.tolist()}
    for q in (0, 1):
        A = lagged_joint(np.stack([y[q], y[q]]), range(1, m + 1)).mean(1)
        out[f"auto_q{q}"] = (A / y[q].mean() ** 2).tolist()
    return out


def simultaneous_component(c):
    """Excess at lag 0 above a smooth curve through lags 2-8 ms (quadratic in |lag|), symmetrised."""
    lags, v = np.array(c["lags"]), np.array(c["cross"])
    f = lambda k: v[np.abs(lags) == k].mean()  # noqa: E731
    k = np.arange(2, 9)
    co = np.polyfit(k, [f(i) for i in k], 2)
    return {"observed_at_0": float(f(0)), "smooth_extrapolation_to_0": float(np.polyval(co, 0)), "observed_at_1ms": float(f(1)),
            "extrapolation_at_1ms": float(np.polyval(co, 1))}


def conditional_excess(y, bins, nb, cfg, n_perm):
    a, c = (y[q].ravel().astype(np.int64) for q in (0, 1))
    o, null = conditional_mi(a, c, bins.ravel().astype(np.int64), nb, np.random.default_rng(cfg["seed"]), n_perm)
    return {"excess_bits": float(o - null.mean()), "null_sd": float(null.std(ddof=1)), "z": float((o - null.mean()) / null.std(ddof=1)),
            "p": float((1 + (null >= o).sum()) / (n_perm + 1))}


# ---------------------------------------------------------------- data
def load_hammer():
    """Run 833: two transmons, 50 records of 32,768 shots, pulse tube off, hammer struck. G/E/F from files 617-619."""
    raw = epfl.raw_dir()
    clf = epfl.classifiers(raw / "Fig6")
    re, im = (np.load(raw / f"Fig6/833_{k}.npy") for k in "ri")
    s = np.stack([clf[q][1].predict(np.stack([re[q].ravel(), im[q].ravel()], 1)).reshape(re.shape[1:]) for q in (0, 1)])
    return (s > 0).astype(np.uint8), re, im, clf


def hammer_period_ms():
    """Strike period in run 832/833 from the accelerometer alone (autocorrelation of the 1 ms envelope)."""
    t, v, _ = np.load(epfl.raw_dir() / "Fig6/832.npy")
    k = int(round(1e-3 / (t[1] - t[0])))
    x = (v - np.median(v))[: len(v) // k * k].reshape(-1, k)
    e = np.sqrt((x ** 2).mean(1))
    e = np.minimum(e, np.quantile(e, .99)) - e.mean()
    n = len(e)
    ac = np.fft.irfft(np.abs(np.fft.rfft(e, 2 * n)) ** 2)[:n]
    return int(np.argmax(ac[600:4000]) + 600)


def crosstalk_from_preparations(cfg):
    """Separate files in which both qubits were prepared in G, E or F: are readout errors or noise correlated?"""
    raw = epfl.raw_dir() / "Fig6"
    clf = epfl.classifiers(raw)
    from sklearn.decomposition import PCA
    refs = [np.load(raw / f"{k}.npy") for k in (617, 618, 619)]
    out = {}
    xy = lambda c: np.stack([c.real, c.imag], 1)  # noqa: E731
    pca = [PCA(2).fit(np.vstack([xy(refs[0][q]), xy(refs[1][q])])) for q in (0, 1)]
    for s, nm in enumerate("GEF"):
        z = [pca[q].transform(xy(refs[s][q])) / epfl.NORMS[q] * clf[q][0] for q in (0, 1)]
        lab = [clf[q][1].predict(z[q]) for q in (0, 1)]
        wrong = [(l != s) for l in lab]
        n = len(lab[0])
        ok = ~wrong[0] & ~wrong[1]
        rho = np.corrcoef(np.hstack([z[0][ok], z[1][ok]]).T)[:2, 2:]
        out[nm] = {"n": n, "error": [float(w.mean()) for w in wrong], "joint_error": float((wrong[0] & wrong[1]).mean()),
                   "joint_error_if_independent": float(wrong[0].mean() * wrong[1].mean()),
                   "largest_iq_noise_correlation": float(rho.flat[np.abs(rho).argmax()]), "noise_correlation_se": float(1 / np.sqrt(ok.sum()))}
    return out


def state_dependent_shift(re, im, clf, s0):
    """Does the readout cloud of one qubit move when the *other* qubit is excited? Shifts in units of the G width."""
    out = {}
    y = s0
    for q in (0, 1):
        o = 1 - q
        g = y[q] == 0
        a, b = g & (y[o] == 0), g & (y[o] > 0)
        sd = re[q][a].std()
        d = (re[q][b].mean() - re[q][a].mean()) / sd
        out[f"q{q}_ground_cloud_when_other_excited"] = {
            "shift_sigma": float(d), "se": float(1 / np.sqrt(b.sum())), "n": int(b.sum()),
            "shift_q_sigma": float((im[q][b].mean() - im[q][a].mean()) / im[q][a].std())}
    return out


def strict_labels(re, im, clf, margin=.999):
    """Excited only if the mixture model is at least `margin` sure; ambiguous shots count as ground."""
    out = []
    for q in (0, 1):
        p = clf[q][1].predict_proba(np.stack([re[q].ravel(), im[q].ravel()], 1))
        out.append((p[:, 1:].sum(1) >= margin).reshape(re[q].shape))
    return np.stack(out).astype(np.uint8)


def load_751_iq(seqs):
    """Quadratures for selected sequences of the Phase 1 run (already used in Phase 1: exploratory only)."""
    raw = epfl.raw_dir()
    rc = np.load(raw / "Fig3d/751r_c.npy", mmap_mode="r")
    im = np.load(raw / "Fig3d/751i.npy", mmap_mode="r")
    off = epfl.recover_offsets(rc)
    nt = im.shape[2]
    re = np.stack([np.stack([rc[q, j, off[j] + epfl.MAX_SHIFT_MS: off[j] + epfl.MAX_SHIFT_MS + nt] for j in seqs]) for q in (0, 1)])
    return re.astype(np.float32), np.stack([np.asarray(im[q][seqs]) for q in (0, 1)]).astype(np.float32), off[seqs]


# ---------------------------------------------------------------- theoretical baseline
def shared_rate_world(profile, bins, amp_sd, period_ids, simultaneous, seed):
    """SYNTHETIC null/alternative: outcomes independent given a common smooth rate; strikes may differ in strength.

    simultaneous = probability per shot that one event excites both qubits at once (0 = null world).
    """
    rng = np.random.default_rng(seed)
    amp = np.exp(amp_sd * rng.standard_normal(period_ids.max() + 1) - amp_sd ** 2 / 2)[period_ids]
    base = profile.min(1, keepdims=True)
    y = [rng.random(bins.shape) < np.clip(base[q] + (profile[q] - base[q])[bins] * amp, 0, .9) for q in (0, 1)]
    both = rng.random(bins.shape) < simultaneous
    return np.stack([(v | both) for v in y]).astype(np.uint8)


def cycle_strength_sd(y, ids, bins, prof):
    """Log-normal spread of burst strength from the over-dispersion of per-cycle event counts, per qubit."""
    out = []
    for q in (0, 1):
        k = np.bincount(ids.ravel(), y[q].ravel())
        m = np.bincount(ids.ravel(), prof[q][bins].ravel())
        ok = m > .5 * m.max()
        v = (((k[ok] - m[ok]) ** 2 - m[ok]) / m[ok] ** 2).mean()
        out.append(float(np.sqrt(np.log1p(max(v, 0)))))
    return out


def phase_view(off, nt, nb, period):
    b = phase_bins(np.asarray(off, float) + .5, nt, nb, period)     # bin centres: integer times must not sit on bin edges
    cyc = np.floor((np.asarray(off, float)[:, None] + np.arange(nt)[None]) / period).astype(int)
    cyc -= cyc.min()
    ids = np.arange(len(b))[:, None] * (cyc.max() + 1) + cyc
    return b, ids
