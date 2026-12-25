"""Phase 8: exact confusions, the repaired fit, the clocking formula and the saved verdicts. All outcomes generated here are SYNTHETIC."""
import json
from pathlib import Path

import numpy as np
import pytest

from butterfly.phase8 import checks as K
from butterfly.phase8 import cowitness as W
from butterfly.phase8 import fake as F
from butterfly.phase8 import idle as I
from butterfly.phase8 import mains as M

OUT = Path(__file__).resolve().parents[1] / "results" / "phase8"


@pytest.mark.parametrize("f,p", [(16., .0055), (8., .02), (5., .3)])
def test_at_the_dark_fringe_excitation_joint_loss_and_zz_are_the_same(f, p):
    m, q, x, rate, J = F.dark_fringe(f, p)
    t = np.array([1 / (2 * f)])
    assert np.isclose(m, x) and np.isclose(q, x)
    for other in (F.joint_loss(t, rate), F.clock_clock(t, J)):
        assert np.allclose([other[0][0], other[1][0]], [m, q])


def test_small_excitation_equals_loss_rate_over_eight_shifts():
    assert np.isclose(F.dark_fringe(16., 1e-5)[3] / (8 * 16.), 1e-5, rtol=1e-3)


@pytest.mark.parametrize("shifts", [(16., 14.), (8., 6.)])
def test_estimator_is_right_for_excitation_and_fooled_without_any(shifts):
    r = {x["process"]: x for x in F.table(*shifts)["rows"]}
    assert abs(r["hidden qubit excited, 1 %"]["all_waits"] - .01) < 5e-4
    fooled = [x for k, x in r.items() if k.startswith("NO")]
    assert len(fooled) == 3 and all(x["all_waits"] > .003 for x in fooled)
    assert abs(r["NO excitation: joint loss 0.7 per ms"]["repaired"]) < 2e-4


def test_one_wait_at_the_dark_fringe_hides_the_wrong_model_many_waits_do_not():
    one = np.array([1 / 32.])
    p, left, tot = F.apparent(F.joint_loss(one, .7), one, 16., 16.)
    assert p > .004 and left / tot < .01
    p, left, tot = F.apparent(F.joint_loss(F.T, .7), F.T, 16., 16.)
    assert left / tot > .5


def test_superposition_equals_mixture():
    """The hidden qubit in a pure superposition gives every clock correlator of the classical mixture (exact state vectors, no decay)."""
    p, t, f = .1, .02, (16., 14.)
    psi = np.kron(np.array([np.sqrt(1 - p), np.sqrt(p) * 1j]), np.full(4, .5)).astype(complex)
    k = np.arange(8)
    h, a, b = k >> 2 & 1, k >> 1 & 1, k & 1
    psi = psi * np.exp(-2j * np.pi * t * h * (f[0] * a + f[1] * b))
    rho = np.outer(psi, psi.conj()).reshape(2, 4, 2, 4)
    traced = rho[0, :, 0] + rho[1, :, 1]
    ph = np.exp(-2j * np.pi * t * (f[0] * a[:4] + f[1] * b[:4]))
    v = np.full(4, .5)
    mix = (1 - p) * np.outer(v, v) + p * np.outer(v * ph, (v * ph).conj())
    assert np.allclose(traced, mix)


def test_sampled_joint_loss_is_recovered():
    t = np.array([.02, .04])
    ui, uj, (cx, cy) = F.sample(lambda t, a, b: F.joint_loss(t, 2.), 16., 14., t, 400_000, np.random.default_rng(1))
    s = np.array([1, -1, -1, 1])
    e = (cx @ s + cy @ s) / 400_000                         # E xx + E yy = Re E s_i s_j*
    q = e / (ui * uj.conj()).real - 1
    assert np.allclose(q, np.exp(2 * t) - 1, atol=.03)


def test_idle_fit_separates_joint_loss_from_common_phase():
    rng = np.random.default_rng(2)
    n, N, L, P = 6, 400_000, .08, .05
    ang = rng.uniform(0, 2 * np.pi, n)
    C = []
    for f in (np.cos, np.sin):
        same = rng.random(N) < 1 / (1 + L)                    # both keep their contrast or both lose it: E[k^2]/E[k]^2 - 1 = L
        d = rng.normal(0, P ** .5, N)[:, None]
        m = .7 * same[:, None] * f(ang + d)
        C.append(I.pair_terms([np.where(rng.random((N, n)) < (1 + m) / 2, 1., -1.)]))
    r = I.fit(C, np.ones((n, n), bool))
    assert abs(r["L"] - L) < .015 and abs(r["P"] - P) < .015


def test_alias_is_the_true_frequency_modulo_the_round():
    S, n, dead = 7.123, 100, 9.55
    T = (S + n * dead * 1e-3) * 1e-3
    y = np.cos(2 * np.pi * 60 * T * np.arange(4096))
    k = np.argmax(abs(np.fft.rfft(y))) / 4096
    assert abs(k - M.alias(60., dead, S, n)) < 1 / 4096


def test_cowitness_templates_match_a_simulation():
    rng = np.random.default_rng(3)
    t, w, T1, N = .04, 12., .15, 2_000_000
    life = rng.exponential(T1, N)                              # excited at the start: turned while excited, read 1 if still excited
    sim = (np.exp(-2j * np.pi * w * np.minimum(life, t)) * (life > t)).mean() - (life > t).mean()
    assert abs(sim - W.templates(t, w, T1)[0]) < 3e-3


def test_needed_coupling():
    J, t = 1.3, .05
    assert np.isclose(K.needed_coupling((np.pi * J * t) ** 2 / t, t), J)


def test_saved_verdicts_follow_from_the_saved_numbers():
    g = lambda n: json.loads((OUT / f"{n}.json").read_text())
    v = g("verdicts")
    assert v["C1"]["confirmed"] and v["C1"]["hits"] == 5
    assert v["C2"]["confirmed"] and v["C2"]["ci"][0] > 0
    assert v["C3"]["confirmed"]
    d5 = next(o for o in g("confirm_marrakesh")["others"] if o["distance"] == 5)
    assert d5["rate"] / d5["se"] > 3 and not v["C4"]["marrakesh"]["passed"] and not v["C4"]["confirmed"]      # C4 failed as written and must stay so


def test_repair_brings_phoenix_to_the_cowitness_but_not_fez():
    a, b = [json.loads((OUT / f"agreement_{c}.json").read_text()) for c in ("phoenix", "fez")]
    z = lambda r, k: (r[k]["inferred"] - r[k]["cowitness_same_weights"]) / r[k]["se"]
    assert z(a, "old") > 5 and abs(z(a, "new")) < 1
    assert z(b, "old") > z(b, "new") > 3
