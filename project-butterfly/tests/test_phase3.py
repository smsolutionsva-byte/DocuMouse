"""Phase 3: derivation, causality of every adaptive predictor, decoder identities, and the audit statistics."""
import numpy as np
import pytest

from butterfly.phase2 import atoms as A
from butterfly.phase3 import fringes as F
from butterfly.phase3 import interferometer as I
from butterfly.phase3 import ramsey as Q
from butterfly.phase3 import repcode as C
from butterfly.phase3 import stats as S


# ---------------------------------------------------------------- physics
def test_exact_phase_reproduces_published_rotation_tilt_terms():
    k = A.K_EFF
    assert abs(I.coefficients(.006)[1]) == pytest.approx(2 * k * .006 ** 2 * (.006 + A.TOF), rel=2e-3)
    assert abs(I.coefficients(.010, 0.)[1]) == pytest.approx(k * .010 ** 3, rel=2e-3)


def test_phase_does_not_depend_on_the_rotation_centre():
    for eps in (None, 0.):
        assert np.allclose(I.coefficients(.01, eps), I.coefficients(.01, eps, pivot=.4), rtol=1e-3)


def test_resting_device_has_no_phase():
    assert abs(I.exact_phase(0., .2, .01) - I.exact_phase(0., 0., .01)) < 1e-2


def test_ignoring_one_of_two_equal_axes_doubles_the_coefficient():
    w, a = np.meshgrid([-.05, .02, .06], [-2., 1., 3.])
    both = w * a + w * a
    assert np.polyfit((w * a).ravel(), both.ravel(), 1)[0] == pytest.approx(2)


def test_units_of_k_eff_and_envelope():
    assert A.K_EFF == pytest.approx(4 * np.pi / 780.241e-9)
    v = np.sqrt(I.KB * 4e-6 / I.M_RB)
    w, T = .05, .006                             # contrast of a thermal cloud from the velocity average itself
    x = np.random.default_rng(0).normal(0, v, 400000)
    assert np.mean(np.cos(2 * A.K_EFF * T ** 2 * w * x)) == pytest.approx(np.exp(-(I.envelope(4., T) * w) ** 2), abs=4e-3)


# ---------------------------------------------------------------- causality
CFG = {"fmax_khz": 60, "df_khz": 2.}


def _world(n=120, seed=0):
    rng, f = np.random.default_rng(seed), Q.grid(CFG)
    P = Q.table(np.array([4.4, .87, .49, .49, 0.]), f)
    y = rng.binomial(2, P[rng.integers(0, len(f), (2, n))]).astype(float)
    return y, f, P, y[:1].copy()


@pytest.mark.parametrize("name", ["online", "changepoint", "bayes", "experts", "periodic"])
def test_future_outcomes_never_change_a_prediction(name):
    y, f, P, cal = _world()
    fun = {"online": lambda c: Q.online(c, 2, cal, 10), "changepoint": lambda c: Q.changepoint(c, 2, cal, .1, 20)[0],
           "bayes": lambda c: Q.bayes(c, 2, f, P, .3, .05, .9, 50)[0], "periodic": lambda c: Q.periodic_prev(c, y, 2, cal, 20, 10),
           "experts": lambda c: Q.experts(c, 2, [Q.online(c, 2, cal, 5), Q.bayes(c, 2, f, P, .3, .05)[0]], .01)[0]}[name]
    z = y.copy()
    z[:, 60:] = 2 - z[:, 60:]
    a, b = fun(y), fun(z)
    assert np.array_equal(a[:, :61], b[:, :61])
    assert not np.array_equal(a[:, 61:], b[:, 61:])


def test_fringe_bank_is_causal_and_learns():
    rng, n = np.random.default_rng(1), 400
    D = np.stack([rng.normal(0, .1, n), rng.normal(0, 1.5, n), rng.uniform(0, 6.28, n), rng.choice([-1, 1], n), np.zeros(n), np.zeros(n)], 1)
    D[:, 4] = .48 + .14 * np.cos(D[:, 2] - D[:, 3] * (30 * D[:, 0] ** 2 + 9 * D[:, 0] * D[:, 1])) + rng.normal(0, .03, n)
    H = F.grid((6., 1.), 60., 15.)
    p, _, top, _ = F.run_bank(D, H, share=.001)
    E = D.copy()
    E[200:, 4] += .3
    assert np.array_equal(p[:201], F.run_bank(E, H, share=.001)[0][:201])
    assert abs(top[-1][1] - 9) <= 1 and np.mean((p - D[:, 4])[200:] ** 2) < .0016


def test_grid_filter_finds_a_jump():
    f = Q.grid(CFG)
    P = Q.table(np.array([4.4, .87, .49, .49, 0.]), f)
    x = np.r_[np.full(80, 10), np.full(80, 45)]
    y = np.random.default_rng(2).binomial(2, P[x])[None].astype(float)
    mode = Q.bayes(y, 2, f, P, .3, .03)[1][0]
    assert abs(np.median(mode[20:80]) - f[10]) <= 2 and abs(np.median(mode[95:]) - f[45]) <= 2


# ---------------------------------------------------------------- decoding
def test_moment_equations_recover_known_rates():
    import stim

    from butterfly.phase3.decoding import Prior
    circ = lambda p: stim.Circuit.generated("surface_code:rotated_memory_z", distance=3, rounds=6, after_clifford_depolarization=p,
                                            before_measure_flip_probability=p, after_reset_flip_probability=p)
    dem = circ(.003).detector_error_model(decompose_errors=True)
    det = circ(.006).compile_detector_sampler(seed=3).sample(60000).astype(np.uint8)
    pr = Prior(dem)
    s = pr.scales(pr.moments(det), 1.)
    w = np.bincount(pr.cls, pr.t)
    assert np.average(s, weights=w) == pytest.approx(2., abs=.15)
    assert pr.model(np.ones(pr.ncls)).num_errors == len(pr.err)
    assert np.allclose([e.args_copy()[0] for e in pr.model(np.ones(pr.ncls)) if e.type == "error"], pr.p0, rtol=1e-6)


def test_repetition_graph_corrects_any_single_error():
    import pymatching
    base = {"space": .01, "time": .05, "diag": .01}
    g = C.graph(5, 3, C.edge_probabilities(5, list(range(9)), None, "Z", base))
    m = pymatching.Matching(g)
    for e in (i for i in g if i.type == "error"):
        x, o = np.zeros(g.num_detectors, np.uint8), 0
        for t in e.targets_copy():
            if t.is_relative_detector_id():
                x[t.val] ^= 1
            else:
                o ^= 1
        assert m.decode(x)[0] == o


def test_calibration_shuffle_keeps_values_but_breaks_the_link():
    import pandas as pd
    df = pd.DataFrame({"device": "a", "cal": "t", "anc": np.repeat(np.arange(30), 3)})
    T = np.repeat(np.arange(30.), 3)[:, None]
    s = C.shuffled(df, T, 0)
    assert sorted(s[:, 0]) == sorted(T[:, 0]) and (s == T).mean() < .3
    assert all(len(set(s[df.anc == a, 0])) == 1 for a in range(30))


# ---------------------------------------------------------------- audit statistics
def test_cluster_interval_covers_under_dependence():
    rng, hit = np.random.default_rng(4), 0
    for i in range(200):
        c = np.repeat(np.arange(20), 25)
        x = .3 + rng.normal(0, 1, 20)[c] + rng.normal(0, 1, 500)
        t = S.cluster_ratio(x, np.ones(500), c, i, 400, .05)
        hit += t["ci_low"] <= .3 <= t["ci_high"]
    assert hit / 200 > .89


def test_holm_matches_reference():
    assert np.allclose(S.holm([.01, .04, .03]), [.03, .06, .06])


def test_dropping_one_axis_doubles_factor_arm_and_temperature():
    import pandas as pd
    rng, n = np.random.default_rng(6), 1500        # SYNTHETIC, single precision like the recorded stream
    d = pd.DataFrame({"wx": rng.normal(0, .045, n), "ay": rng.normal(1.6, 1.1, n), "phase": rng.uniform(0, 6.28, n)}).astype(np.float32).astype(float)
    d["wy"], d["ax"] = d.wx, d.ay
    d["R"] = I.rigid_model([.48, .17, .3, 4.3, 1., .2327], d, 2) + rng.normal(0, .02, n)
    a, b = I.fit_rigid(d, 2), I.fit_rigid(d, 1)
    assert a[3:] == pytest.approx([4.3, 1., .2327], rel=.06)
    assert b[3:] == pytest.approx([8.6, 2., .4654], rel=.06)
