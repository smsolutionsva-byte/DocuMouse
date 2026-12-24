"""Phase 2 checks. All data here are synthetic."""
import numpy as np
import pytest

from butterfly.phase2 import atoms as A
from butterfly.phase2 import drift as D
from butterfly.phase2 import matched as M
from butterfly.phase2 import mismatch as X
from butterfly.phase2 import pairs as P
from butterfly.phase2 import regimes as R
from butterfly.phase2 import shock as K


def fake_run(n=60, seed=0, t_int=.01):
    r = np.random.default_rng(seed)
    pre = r.normal(size=(n, A.PRE, 4)).astype(np.float32)
    win = r.normal(size=(n, 20, 4)).astype(np.float32)
    return {"R": r.random(n), "phase": r.uniform(-6, 6, n), "kdir": np.where(np.arange(n) % 2, 1, -1), "pre": pre, "win": win, "T": t_int}


@pytest.mark.parametrize("lead", [0, 50, 100, 400, 800])
def test_early_telemetry_never_reads_past_its_lead(lead):
    r = fake_run()
    a = A.telemetry_features(r, lead, "pointing", 1.)
    e = A.PRE - int(round(lead / 1e3 * A.FS / A.BLOCK))
    r["pre"][:, e:] = 1e6
    r["win"][:] = 1e6
    r["R"][:] = 7
    assert np.array_equal(a, A.telemetry_features(r, lead, "pointing", 1.))


def test_atom_history_is_causal():
    r = fake_run()
    a = A.history_features(r)
    r["R"][30:] = 9
    b = A.history_features(r)
    assert np.array_equal(a[:31], b[:31]) and not np.array_equal(a[31:], b[31:])


def test_all_blocks_have_equal_width():
    r = fake_run()
    assert A.history_features(r).shape[1] == A.telemetry_features(r, 0, "rigid", 1.).shape[1] == 12
    y, s, _ = R.world("stationary", 3000, np.random.default_rng(0))
    h, q, _ = R.features(y, s)
    assert h.shape == q.shape


def test_rotation_phase_limits():
    assert A.phase_rigid(0., .3, .006) == 0
    # pure centrifugal term at zero tilt
    assert np.isclose(A.phase_rigid(.1, 0., .006), A.K_EFF * .006 ** 2 * A.Z_CA * .01)
    # perfect mirror compensation removes the Coriolis residual: odd part in omega comes only from the wavevector term
    odd = (A.phase_pointing(.1, .3, .01) - A.phase_pointing(-.1, .3, .01)) / 2
    assert np.isclose(odd, -A.K_EFF * .01 ** 2 * A.G * .3 * .1 * .01)
    assert A.contrast_factor(0., .01) == 1 and A.contrast_factor(.2, .01) < A.contrast_factor(.1, .01)


def test_atom_bits_floor():
    r = np.array([.2, .5, .7])
    assert np.allclose(M.atom_bits(r, r), M.irreducible_atom_bits(r))
    assert (M.atom_bits(r, np.full(3, .4)) >= M.irreducible_atom_bits(r)).all()


def test_sham_keeps_marginals_but_moves_rows():
    x = np.arange(200.).reshape(100, 2)
    s = M.sham(x, np.random.default_rng(1))
    assert np.array_equal(np.sort(s, 0), x) and not (s == x).all(1).any()


def test_blocks_do_not_straddle_records():
    b = M.blocks([5, 7], 3)
    assert set(b[:5]).isdisjoint(b[5:]) and b.max() + 1 == 5


def test_matched_arms_find_signal_only_where_it_is():
    rng = np.random.default_rng(3)
    rec = []
    for _ in range(4):
        h, t = rng.normal(size=(300, 3)), rng.normal(size=(300, 3))
        rec.append((np.zeros((300, 1)), h, t, t[:, 0] + .3 * rng.normal(size=300)))
    p = M.fit_arms(rec[:3], rec[3:], "ridge")
    mse = {a: ((v[0] - rec[3][3]) ** 2).mean() for a, v in p.items()}
    assert mse["telemetry"] < .15 and mse["both"] < .15 and mse["history"] > .8 and mse["neither"] > .8


def test_holm_verdict_words():
    t = {"a": dict(p_one_sided=.0001, ci_low=.2, ci_high=.3, mme=.05), "b": dict(p_one_sided=.0001, ci_low=.001, ci_high=.01, mme=.05),
         "c": dict(p_one_sided=.5, ci_low=-.1, ci_high=.1, mme=.05)}
    v = M.verdicts(t)
    assert [v[k]["verdict"] for k in "abc"] == ["supported (meaningful)", "supported but below meaningful effect", "not supported"]


def _env(n=6000):
    e = np.full(n, .1)
    for o in range(500, n - 100, 1000):
        e[o:o + 60] = 3.
    return e


def test_shock_features_are_causal():
    env = _env()
    on = K.onsets(env)
    assert on.tolist() == [500, 1500, 2500, 3500, 4500, 5500]
    t = np.array([400, 499, 500])                  # last reading used is t-1, so the first strike is not visible yet
    f = K.sensor_block(env, on, 0, t)
    assert np.allclose(f[0], f[1]) and np.allclose(f[1], f[2])
    assert not np.allclose(f[2], K.sensor_block(env, on, 0, np.array([501]))[0])
    y = np.random.default_rng(0).integers(0, 2, (2, 3000)).astype(np.uint8)
    trk = np.full((3, 2, 3000), .1, np.float32)
    a = K.history_block(y, trk, np.array([1000]))
    y[:, 1000:] = 1 - y[:, 1000:]
    assert np.array_equal(a, K.history_block(y, trk, np.array([1000])))


def test_drift_table_is_causal_and_targets_future():
    n = 200
    r = np.random.default_rng(0)
    c = {"g": r.normal(size=n), "sd": np.ones(n), "tide": np.zeros(n), "ocean": np.zeros(n), "tele": r.normal(size=(n, 12)), "t": np.arange(n), "name": "x", "site": "s"}
    a = D.table(c, 6)
    i = 50
    row = int(np.flatnonzero(a["row"] == i)[0])
    c2 = {**c, "g": c["g"].copy(), "tele": c["tele"].copy()}
    c2["g"][i + 1:] += 5
    c2["tele"][i + 1:] += 5
    b = D.table(c2, 6)
    for k in ("hist", "tele"):
        assert np.array_equal(a[k][row], b[k][row])
    assert np.isclose(b["y"][row] - a["y"][row], 5)


def test_same_shot_ratio_null_and_alternative():
    nt, n = 9000, 40
    b, ids = P.phase_view(np.zeros(n), nt, 150, 1500.)
    b1, _ = P.phase_view(np.zeros(n), nt, 1500, 1500.)
    assert np.bincount(b1[0], minlength=1500).min() == 6          # every 1 ms phase bin is exposed equally
    prof = np.stack([.01 + .15 * (np.arange(150) >= 40) * np.exp(-np.maximum(np.arange(150) - 40, 0) / 8.)] * 2)
    cfg = {"seed": 0, "n_boot": 200, "alpha": .01}
    g0 = np.mean([P.same_shot_ratio(P.shared_rate_world(prof, b, .4, ids, 0., s), b1, 1500, cfg)["gain"] for s in range(8)])
    g1 = P.same_shot_ratio(P.shared_rate_world(prof, b, .4, ids, 3e-3, 1), b1, 1500, cfg)
    assert abs(g0) < .08 and g1["ci_low"] > .1


def test_estimated_edge_probabilities_match_truth():
    dec = X.Decoder(3)
    det, _ = X.sample(X.circuit(3, "baseline"), 400_000, 5)
    p = dec.estimate(det, prior_shots=0)
    big = dec.inner[dec.prior[dec.inner] > .003]
    assert np.median(np.abs(p[big] / dec.prior[big] - 1)) < .1


def test_uniform_scaling_costs_nothing_but_hot_spot_does():
    dec = X.Decoder(3)
    fail = {}
    for m in ("scaled_x2", "hot_spot"):
        c = X.circuit(3, m)
        det, obs = X.sample(c, 100_000, 7)
        import pymatching
        best = pymatching.Matching.from_detector_error_model(c.detector_error_model(decompose_errors=True))
        fail[m] = [(q.decode_batch(det)[:, 0] != obs).mean() for q in (dec.matcher(dec.prior), best)]
    assert fail["scaled_x2"][0] < 1.1 * fail["scaled_x2"][1]
    assert fail["hot_spot"][0] > 1.3 * fail["hot_spot"][1]


def test_pilot_table_limits():
    t = {(r["p"], r["pilots"]): r for r in X.pilot_table()}
    assert t[(.95, 0)]["accuracy"] < .01 < .99 < t[(.95, 5)]["accuracy"]
    assert np.isclose(t[(.5, 15)]["accuracy"], .5)


def test_shared_rate_theory_flags_only_real_same_shot_coupling():
    from butterfly.phase2.followup import common_rate
    b, ids = P.phase_view(np.random.default_rng(1).uniform(0, 715, 600), 4096, 72, 715.)
    prof = np.stack([.004 + .1 * (np.arange(72) >= 20) * np.exp(-np.maximum(np.arange(72) - 20, 0) / 3.)] * 2)
    a = common_rate(P.shared_rate_world(prof, b, .4, ids, 0., 3), 10, 300)
    c = common_rate(P.shared_rate_world(prof, b, .4, ids, 6e-4, 3), 10, 300)
    assert a["excess_ci99"][0] < .05 and abs(a["excess_over_shared_rate"]) < .1
    assert c["excess_ci99"][0] > .1


def test_strict_sham_keeps_settings():
    from butterfly.phase2.followup import moved
    r = fake_run()
    m = moved(r, 7)
    assert np.array_equal(m["phase"], r["phase"]) and np.array_equal(m["R"], r["R"]) and np.array_equal(m["pre"][7], r["pre"][0])


def test_power_formula_matches_simulation():
    from butterfly.phase2 import power as W
    g = W.ramsey_gain_bits(.3)
    n = W.shots_needed(g, .01, .9)
    rng = np.random.default_rng(0)
    x = rng.normal(0, .3, (1500, n))
    p = .5 + .45 * np.sin(x)
    y = rng.random(x.shape) < p
    d = np.where(y, np.log2(p / .5), np.log2((1 - p) / .5))       # known probability against a fair coin
    z = d.mean(1) / (d.std(1, ddof=1) / np.sqrt(n))
    assert .85 < (z > 2.326).mean() < .95
