"""Phase 7: limits against simulation, blindness to single readers, validity of early stopping (all outcomes here are SYNTHETIC)."""
from itertools import product

import numpy as np
import pytest

from butterfly.phase7 import adaptive as A
from butterfly.phase7 import attack as V
from butterfly.phase7 import chip as K
from butterfly.phase7 import sequential as Q
from butterfly.phase7 import theory as T


def test_information_is_the_curvature_of_total_correlation():
    a, b = [.2, .3, .15], [.6, .5, .7]
    I, p = T.information(T.strength(np.array(a), np.array(b))), 1e-4
    assert np.isclose(T.total_correlation(a, b, p), p * p * I / 2, rtol=.01)


def test_one_reader_says_nothing_without_reference():
    assert T.information(np.array([5.])) == 0 and abs(T.total_correlation([.2], [.9], .1)) < 1e-12


@pytest.mark.parametrize("d", [2, 3, 4])
def test_perfect_readers_respect_the_entropy_bound(d):
    a, b = [1e-9] * d, [1 - 1e-9] * d
    assert np.isclose(T.shots_bound(a, b, .01), T.entropy_bound(d, .01), rtol=1e-3)
    assert T.shots_bound([.1] * d, [.8] * d, .01) > T.entropy_bound(d, .01)


def test_quantum_strength_is_the_best_axis():
    phi = np.linspace(0, 2 * np.pi, 20001)
    for C, th in ((.9, 3.), (.5, 1.), (.7, 2.)):
        assert np.isclose(T.axis_strength(C, th, phi).max(), T.quantum_strength(C, th), rtol=1e-4)


def test_no_test_beats_the_bound():
    a, b = [.14] * 3, [.78] * 3
    assert T.exact_shots(a, b, .05, runs=500) > T.shots_bound(a, b, .05)


def test_best_reader_waits_half_a_beat_when_coherence_allows():
    r = T.best_reader(10., 10., t=np.linspace(.01, .15, 1400))
    assert abs(r["t"] - .05) < .003 and r["b"] > .9 and r["a"] < .1


def test_shared_marginals_do_not_trigger_the_score():
    rng = np.random.default_rng(0)
    N = rng.multinomial(4000, np.prod(np.where(V.Y4, .3, .7), 1), size=300)
    z = V.score_stat(np.array([.3, .4, .2, .3]))(N)
    assert abs(z.mean() / z.std()) < 4 / 300 ** .5


def test_evidence_rarely_crosses_without_a_signal():
    rng, y = np.random.default_rng(1), np.array(list(product((0, 1), repeat=3)))
    a, d = np.full(3, .15), np.full(3, .6)
    u = d * (y - a) / (a * (1 - a))
    S = np.prod(1 + u, 1) - 1 - u.sum(1)
    P = np.prod(np.where(y, a, 1 - a), 1)
    v = S[rng.choice(8, p=P, size=(1500, 3000))]
    I = np.full(v.shape, P @ S ** 2)
    e = Q.evidence(v, I, .95 / abs(S.min()))
    assert (e > np.log(20)).any(1).mean() < .05 + 3 * (.05 * .95 / 1500) ** .5


def test_adaptive_choice_beats_uniform_and_finds_nothing_in_nothing():
    r = {k: A.simulate(k, .03, 4, runs=60, particles=300)["mean"] for k in ("uniform", "adaptive")}
    assert r["adaptive"] < r["uniform"]
    assert A.simulate("adaptive", 0., 3, runs=200, limit=3000, particles=200)["unfinished"] >= 197


def test_decay_weights_sum_to_one():
    e, w = K.decay(.03, .1)
    assert np.isclose(w.sum(), 1) and e.max() == .03 and (e > 0).all()
