import pickle

import numpy as np
import pytest

from butterfly.datasets.epfl import MAX_SHIFT_MS, SafeUnpickler, orientation, recover_offsets
from butterfly.experiments.env import autocorrelation, cross_qubit, split, synthetic, window_target
from butterfly.predictors.features import history, readout_profiles
from butterfly.statistics.inference import benjamini_hochberg, block_bootstrap_mean, holm, wilson
from butterfly.statistics.information import (conditional_mi, h2, markov_min_entropy, mcv_min_entropy,
                                              mutual_information)
from butterfly.telemetry.phase import (PERIOD_MS, causal_offset, circular_error, fit_profile, phase_bins, track_phase,
                                       window_profile)

NB = 119


@pytest.fixture(scope="module")
def world():
    y, off = synthetic(40, 2500, seed=3)
    b = phase_bins(off, 2500, NB)
    prof = np.stack([fit_profile(y[q], b, NB) for q in (0, 1)])
    read = readout_profiles(prof, fit_profile(y[0] & y[1], b, NB), 50)
    return y, off, prof, read


def test_features_never_see_the_future(world):
    """Corrupting every outcome from shot 2000 on must leave features at t <= 2000 unchanged."""
    y, _, prof, read = world
    t = np.array([1500, 1777, 2000])
    y2 = y.copy()
    y2[:, :, 2000:] = 1 - y2[:, :, 2000:]
    a, b = (history(v, track_phase(v, prof, read), t) for v in (y, y2))
    assert a.keys() == b.keys()
    for k in a:
        assert np.array_equal(a[k], b[k]), k


def test_window_target_is_future_only():
    y = np.zeros((2, 1, 200), np.uint8)
    y[:, 0, 100] = 1
    t = np.array([49, 50, 51, 100, 101])
    assert window_target(y, t, 50)[0].tolist() == [0, 0, 1, 1, 0]


def test_tracker_recovers_phase_information(world):
    y, off, prof, _ = world
    true = prof[0][phase_bins(off, 2500, NB)][:, 1500:]
    est = track_phase(y, prof)[0][:, 1500:]
    assert np.corrcoef(true.ravel(), est.ravel())[0, 1] > .9


def test_split_is_chronological_with_gaps():
    s = split(3100, {"train_frac": .6, "val_frac": .2, "gap": 20})
    assert s["train"][-1] + 20 < s["val"][0] and s["val"][-1] + 20 < s["test"][0] and s["test"][-1] == 3099


def test_offsets_from_padding():
    r = np.full((2, 3, 100 + 2 * MAX_SHIFT_MS), np.nan)
    for j, o in enumerate((-500, 0, 321)):
        r[:, j, o + MAX_SHIFT_MS: o + MAX_SHIFT_MS + 100] = 1.
    assert recover_offsets(r).tolist() == [-500, 0, 321]


def test_window_profile():
    assert window_profile(np.full(NB, .01), 50) == pytest.approx(1 - .99 ** 50)


def test_causal_offset_on_synthetic_vibration():
    fs, rng = 2000, np.random.default_rng(0)
    n = int(PERIOD_MS / 1e3 * fs)
    ref = np.tile(rng.standard_normal(n), 6)
    x = np.roll(ref, -613)[:4000] + rng.standard_normal(4000)
    o, c = causal_offset(ref, x, fs, .5)
    assert abs(circular_error(o, 613 / fs * 1e3)) < 1 and c > .5


def test_information_measures():
    assert h2(.5) == 1 and h2(0) == 0
    assert mutual_information([[50, 0], [0, 50]], corrected=False) == pytest.approx(1)
    assert mutual_information([[25, 25], [25, 25]], corrected=False) == pytest.approx(0)
    rng = np.random.default_rng(0)
    z = rng.integers(0, 4, 40_000)
    p = np.array([.02, .1, .4, .8])[z]
    x, y = (rng.random((2, 40_000)) < p).astype(int)
    assert mutual_information(np.bincount(2 * x + y, minlength=4).reshape(2, 2)) > .1  # common cause
    obs, null = conditional_mi(x, y, z, 4, rng, 50)
    assert abs(obs - null.mean()) < 5 * null.std()


def test_min_entropy_estimators():
    b = np.random.default_rng(0).integers(0, 2, 200_000)
    assert mcv_min_entropy(b) > .98 and markov_min_entropy(b) > .97
    assert mcv_min_entropy(np.zeros(1000, int)) == 0
    # a perfectly alternating source looks unbiased to MCV but not to the Markov estimator
    alt = np.arange(200_000) % 2
    assert mcv_min_entropy(alt) > .98 and markov_min_entropy(alt) < .02


def test_bootstrap_coverage_and_multiplicity():
    hits = 0
    for s in range(150):
        x = np.random.default_rng(s).standard_normal(200)
        r = block_bootstrap_mean(x, block=5, n_boot=400, seed=s, alpha=.1)
        hits += r["ci_low"] <= 0 <= r["ci_high"]
    assert .78 < hits / 150 < .97
    assert benjamini_hochberg([.001, .02, .9])[0].tolist() == [True, True, False]
    assert holm([.004, .03])[1].tolist() == pytest.approx([.008, .03])
    lo, hi = wilson(0, 1000)
    assert lo == 0 and 0 < hi < .01


def test_cross_qubit_common_cause():
    y, off = synthetic(60, 3000, seed=5)
    r = cross_qubit(y, off, np.arange(60), NB, 0, 0, 60)
    assert r["mi_bits"] > 1e-3 and r["fraction_explained_by_phase"] > .85


def test_autocorrelation_peak_at_period():
    y, _ = synthetic(60, 4096, seed=6)
    ac = autocorrelation(y[0], 1000)
    assert abs(300 + np.argmax(ac[300:]) - PERIOD_MS) < 15


def test_unpickler_blocks_code_execution(tmp_path):
    import os

    class Evil:
        def __reduce__(self):
            return os.system, ("true",)
    f = tmp_path / "x"
    f.write_bytes(pickle.dumps(Evil()))
    with pytest.raises(pickle.UnpicklingError), open(f, "rb") as h:
        SafeUnpickler(h).load()


def test_orientation_undoes_arbitrary_pca_signs():
    g, e, f = (np.array([m]) for m in ([-4., -1.], [3., -1.], [3.5, 3.]))
    for flip in ([1, 1], [-1, 1], [1, -1], [-1, -1]):
        sg = orientation(g * flip, e * flip, f * flip)
        assert np.array_equal(g * flip * sg, g)


def test_unrelated_sensor_control_leaves_history_untouched():
    """Swapping only the telemetry side must not change any qubit-only prediction."""
    from butterfly.experiments import env
    y, off = env.synthetic(60, 2500, seed=3)
    cfg = env.config("smoke") | {"gap": 2, "block": 3, "train_stride": 1}
    a = env.run_tasks(y, off, cfg, 0, lambda *_: None)["results"]["A1_q0"]["test"]
    o = np.random.default_rng(0).uniform(0, 700, len(off))
    b = env.run_tasks(y, off, cfg | {"telemetry_offset": o}, 0, lambda *_: None)["results"]["A1_q0"]["test"]
    assert a["history:logistic"]["log_loss_bits"] == b["history:logistic"]["log_loss_bits"]
    assert a["physical_phase_model"]["skill"] > .05 > b["physical_phase_model"]["skill"]
