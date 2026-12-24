"""Phase 4: the audit's own tools must be right before they criticise anything."""
import numpy as np
import pytest

from butterfly.phase4 import audit as A
from butterfly.phase4 import design as D


def test_rotating_frame_agrees_with_published_formula_for_both_axes():
    r = A.rotating_frame({"arm_m": .224})
    assert abs(r["axis_x"]) == pytest.approx(r["published_formula"], rel=1e-4)
    assert r["axis_y"] == pytest.approx(-r["axis_x"], rel=1e-6)


def test_hmm_finds_hidden_states_and_uses_only_the_past():
    rng = np.random.default_rng(1)
    s = np.cumsum(rng.random(4000) < .02) % 2
    P = np.where(s[:, None] == 0, .2, .8) * np.ones(6)
    y = rng.binomial(2, P).astype(float)
    h = A.HMM(y[None, None, :2000], 2, 0)
    p = h.predict(y[None, None])[0, 0]
    assert A.loss_bits(y[2000:], p[2000:]).mean() < A.loss_bits(y[2000:], P[2000:]).mean() + .03
    z = y.copy()
    z[3000:] = 2 - z[3000:]
    assert np.array_equal(h.predict(z[None, None])[0, 0][:3001], p[:3001])


def test_history_leaves_everything_for_fast_noise_and_little_for_slow_noise():
    assert D.left_by_history(.1, .01) == pytest.approx(.01, rel=1e-6)
    assert D.left_by_history(.3, 1e5) < .02 * .09


def test_small_phase_formula_against_exact_filter():
    r = D.simulate(.1, 10, .9, 800, 400, 3)
    assert r["bits"] == pytest.approx(D.gain_bits(.1, 10), abs=4 * r["se"] + 2e-4)


def test_guess_limits():
    assert D.guess_limit(2.) == pytest.approx(1) == D.guess_limit(2., False)
    assert D.guess_limit(2 * np.sqrt(2)) == pytest.approx(.5, abs=1e-6)
    assert D.guess_limit(4., False) == pytest.approx(.5)
    assert D.guess_limit(2.4) < D.guess_limit(2.4, False)


def test_log_loss_bounds_entropy_from_above_only():
    """The point of the audit: a poor model has a high loss although the outcome is nearly determined."""
    rng = np.random.default_rng(0)
    hidden = rng.random(100_000) < .5
    y = np.where(rng.random(100_000) < .98, hidden, ~hidden).astype(float)
    without, knowing = A.loss_bits(y, np.full(len(y), .5), 1).mean(), A.loss_bits(y, np.where(hidden, .98, .02), 1).mean()
    assert without == pytest.approx(1) and knowing < .15
