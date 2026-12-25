"""Phase 6: signs from theory, blind identification of a planted hidden qubit, controls (all outcomes here are SYNTHETIC)."""
import numpy as np
import pytest

from butterfly.phase5 import neighbour as N
from butterfly.phase6 import chip as C
from butterfly.phase6 import lima as L
from butterfly.phase6 import phoenix as X
from butterfly.phase6 import signs as S


def test_hamiltonian_raises_both_and_agrees_with_two_qubit_formula():
    h = S.hamiltonian()["shift_kHz_if_qubit_1_excited"]
    assert np.allclose([h[0], h[2]], N.published(), atol=.02) and min(h.values()) > 0


def test_pulse_direction():
    p = S.pulses()
    a, b, c = p.values()
    assert a["P1_X"] > .5 and np.isclose(a["P1_X"], b["P1_X"]) and np.isclose(c["P1_X"], 1 - a["P1_X"])
    assert np.isclose(a["P1_Y"], c["P1_Y"])


def plant(shots=4000, cycles=8, seed=0, flip=.1, private=True):
    """One hidden qubit that flips, four readers, optionally with a private slow flipper each."""
    rng = np.random.default_rng(seed)
    s = np.logical_xor.accumulate(np.hstack([np.zeros((shots, 1), bool), rng.random((shots, cycles)) < flip]), 1)[:, 1:]
    lo, hi = np.array([.25, .24, .28, .15]), np.array([.58, .68, .47, .42])
    p = np.where(s[..., None], hi, lo)
    if private:
        w = np.logical_xor.accumulate(np.concatenate([rng.random((shots, 1, 4)) < .5, rng.random((shots, cycles - 1, 4)) < .03], 1), 1)
        p = np.clip(p + np.where(w, .06, -.06), 0, 1)
    return (rng.random(p.shape) < p).astype(np.int8), s, lo, hi


def test_blind_model_finds_planted_qubit():
    y, s, lo, hi = plant()
    M = X.learn_private(X.group([(y, s[:, -1].astype(np.int8), {"arm": "x"})]), iters=40)
    assert np.allclose(M["p_mean"][1] - M["p_mean"][0], hi - lo, atol=.06)
    assert abs(M["A"][0, 1] - .1) < .03


def test_signed_shift_inverts_ramsey():
    f, ax, eta = 14., .9, .95
    p = lambda k: .5 * (1 - eta * np.cos(2 * np.pi * k * X.TAU - ax))
    z = X.signed_shift(np.array([p(0)] * 4), np.array([p(f)] * 4), np.array([ax] * 4), np.array([eta] * 4))
    assert np.allclose(np.abs(z), f, atol=.5)


def test_turn_limits():
    t = np.linspace(0, .15, 5)
    w = 2 * np.pi * 12
    assert np.allclose(C.turn(w, t, 1e-9, 1.), np.exp(-1j * w * t), atol=1e-5) and np.allclose(C.turn(w, t, 5., 0.), 1)


@pytest.fixture(scope="module")
def square():
    """Three read qubits around one unread qubit; one of the couplings has the opposite sign."""
    rng, t, f, det = np.random.default_rng(4), np.arange(.002, .15, .004), [12., 9., -7.], [5., 8., -4.]
    D = {"t": t, "A": [0, 1, 2], "B": [9], "nb": {0: [9], 1: [9], 2: [9]}, "T1": {9: .2}, "shots": 4000, "mean": {}, "cov": {}}
    for arm, p in (("0", 0.), ("+", .5), ("1", 1.)):
        M, V = [], []
        for quad in (0, np.pi / 2):
            m, v = [], []
            for x in t:
                n = D["shots"]
                on = np.where(rng.random(n) < p, np.minimum(rng.exponential(.2, n), x), 0)
                ph = np.pi / 2 + 2 * np.pi * (np.outer(np.ones(n), det) * x + np.outer(on, f))
                z = np.where(rng.random((n, 3)) < .5 * (1 + .9 * np.exp(-4 * x) * np.cos(ph + quad)), 1., -1.)
                m.append(z.mean(0))
                v.append(np.cov(z.T))
            M.append(m)
            V.append(v)
        D["mean"][arm], D["cov"][arm] = np.array(M[0]) + 1j * np.array(M[1]), np.array(V)
    return D, f


def test_correlations_give_size_and_direction_of_never_read_qubit(square):
    D, f = square
    r = min((C.Map(D).fit(0, start=s) for s in (-12, -6, 6, 12)), key=lambda x: x[0])[1]
    assert np.allclose([r[i, 9] for i in range(3)], f, atol=1.5)
    assert np.sign(C.measured_total(D, 2)[0]) == -1 and C.measured_total(D, 0)[0] > 0


def test_no_excitation_reported_when_there_is_none(square):
    D, f = square
    a, b = C.rare(D, {(i, 9): v for i, v in enumerate(f)})
    assert abs(a.sum() / b.sum()) < 4 * (2 / D["shots"] / b.sum()) ** .5


def test_reset_objects():
    o = L.objects(40., 48., 12.)
    f = o["free"][0]
    assert np.allclose(o["never reset"][0][0], 12 * f[0] + f[1]) and len(o["always reset"][0]) == 2
