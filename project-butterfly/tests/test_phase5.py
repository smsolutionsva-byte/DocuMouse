"""Phase 5: causality of the shot tracker, no use of held-out circuits, known answers of the three bounds (all data synthetic)."""
import numpy as np
import pytest
import yaml

from butterfly.phase5 import bounds as B
from butterfly.phase5 import common as C
from butterfly.phase5 import neighbour as N
from butterfly.phase5 import shots as S
from butterfly.phase5 import synthetic as Y
from butterfly.runinfo import ROOT

TH = np.array([4.54, .94, .485, .484, .0, 1.])
CFG = yaml.safe_load((ROOT / "configs/phase5.yaml").read_text())


@pytest.fixture(scope="module")
def data():
    rng = np.random.default_rng(1)
    f = Y.frequency(600, rng)
    p = Y.truth(TH, f)
    return (rng.random(p.shape) < p).astype(np.int8), p


def test_causal_forecast_ignores_present_and_future(data):
    y, _ = data
    tr = S.Tracker(TH, CFG["tracker"])
    a = tr.causal(y[:120])
    for cut in (0, 17, 65):
        z = y[:120].copy()
        z[80, S.ORDER[cut:]] ^= 1
        z[81:] ^= 1
        b = tr.causal(z)
        assert np.array_equal(a[:80], b[:80])
        assert np.array_equal(a[80, S.ORDER[:cut + 1]], b[80, S.ORDER[:cut + 1]])
        assert not np.array_equal(a[81], b[81])


@pytest.mark.parametrize("k", [6])
def test_crossfit_never_uses_the_same_circuit(data, k):
    y, _ = data
    tr = S.Tracker(TH, CFG["tracker"])
    h = S.folds(k)[2]
    z = y[:80].copy()
    z[:, h] ^= 1
    assert np.array_equal(S.crossfit(tr, y[:80], k)[:, h], S.crossfit(tr, z, k)[:, h])
    assert np.sum(S.folds(k), 0).tolist() == [1] * 66


def test_tracker_close_to_truth(data):
    y, p = data
    q = S.Tracker(TH, CFG["tracker"]).causal(y)[100:]
    H = B.h2(p[100:]).mean()
    assert H < S.bits(y[100:], q).mean() < H + .02


def test_two_shot_bound_holds_exactly():
    """For discrete L the inequality loss - log2(1 + chi2) <= H(y|L) <= loss is checked without sampling."""
    rng = np.random.default_rng(0)
    for _ in range(200):
        w, p, q = rng.dirichlet(np.ones(5)), rng.uniform(.01, .99, 5), rng.uniform(.05, .95)
        loss = -(w * (p * np.log2(q) + (1 - p) * np.log2(1 - q))).sum()
        chi = (w * (p - q) ** 2).sum() / (q * (1 - q))
        H = (w * B.h2(p)).sum()
        assert loss - np.log2(1 + chi) <= H + 1e-12 <= loss + 2e-12


def test_pair_excess_is_unbiased():
    rng = np.random.default_rng(2)
    n = 200000
    L = np.repeat(rng.random(n // 2) < .5, 2)
    y = (rng.random((n, 1)) < np.where(L, .7, .3)[:, None]).astype(np.int8)
    e = B.pair_excess(y, np.full((n, 1), .5), 1)[::2]
    assert abs(e.mean() - .16) < 4 * e.std() / len(e) ** .5


def test_coherence_floor():
    assert np.allclose(B.coherence_floor([0, 1]), [0, 1], atol=1e-6)
    # splitting a dephased state into pure states with the same coherence cannot leave less entropy
    rng = np.random.default_rng(3)
    for _ in range(100):
        a = rng.uniform(0, 2 * np.pi, 4)
        w = rng.dirichlet(np.ones(4))
        assert (w * B.h2((1 + np.sin(a)) / 2)).sum() >= B.coherence_floor(abs((w * np.cos(a)).sum())) - 1e-9


def test_common_share_recovers_injected_value():
    for g in (0., .3, -.3):
        e, s = C.synthetic(g, 4000, TH, TH, 200., 200., np.random.default_rng(4))
        assert abs(e - g) < 4 * s + .05 * abs(g)


def test_blind_spot_same_bits_two_stories():
    a, Ha = Y.world("telegraph", 50, TH, np.random.default_rng(5))
    b, Hb = Y.world("deterministic, pseudorandom", 50, TH, np.random.default_rng(5))
    assert np.array_equal(a, b) and Hb == 0 < Ha


def test_published_shift_matches_perturbation_theory():
    for J, wa, wb, aa, ab in ((.011, 5.03, 5.128, -.336, -.318), (.0118, 5.247, 5.128, -.334, -.318)):
        d, g = wa - wb, J / (2 * np.pi)
        assert N.zz(J, wa, wb, aa, ab) == pytest.approx(-1e6 * 2 * g * g * (aa + ab) / ((d + aa) * (ab - d)), rel=.02)


def test_neighbour_patterns_against_direct_integration():
    """First-order pattern of an excitation present at the start, against the exact covariance for a small probability."""
    from scipy.integrate import solve_ivp
    fa, fb, life, p = 43., 49., 83., 1e-5
    k = -2e-3 * np.pi

    def mean(w):
        r = solve_ivp(lambda t, y: [y[1] / life, (1j * w - 1 / life) * y[1]], (0, S.IDLE[-1]), [1 - p + 0j, p + 0j], t_eval=S.IDLE, rtol=1e-11, atol=1e-13)
        return r.y.sum(0)
    A, B = mean(k * fa), mean(k * fb)
    P, Q = mean(k * (fa + fb)) / (A * B) - 1, mean(k * (fa - fb)) / (A * np.conj(B)) - 1
    want = np.array([(Q.real + P.real) / 2, (Q.real - P.real) / 2, (P.imag + Q.imag) / 2, (P.imag - Q.imag) / 2])
    assert np.allclose(N.basis(fa, fb, life)[0], want / p, atol=2e-3)


def test_neighbour_map_finds_planted_shifts():
    x = [N.simulate((60., -40., .02, .002, 83., 8000, TH, TH, s)) for s in range(2)]
    grid = np.arange(-100, 101, 10.)
    R = N.scan(sum(x), 83., grid)
    a, b = np.unravel_index(R.argmax(), R.shape)
    assert abs(grid[a] - 60) <= 10 and abs(grid[b] + 40) <= 10


def test_sign_convention_of_the_forecast():
    """Textbook circuit: positive f in shots.table means a qubit above the drive frequency, as in Eq. (3) of arXiv:2505.23622."""
    sx, H = .5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]]), np.array([[1, 1], [1, -1]]) / 2 ** .5
    psi = np.diag([1, np.exp(-2e-3j * np.pi * 10. * S.IDLE[2])]) @ sx @ [1, 0]
    P = S.table([30., 1., .5, .5, 0., 1.], np.array([10.]))[:, 0]
    assert abs((H @ psi)[1]) ** 2 == pytest.approx(P[2], abs=2e-3) and P[2] > .5
    assert abs((H @ np.diag([1, -1j]) @ psi)[1]) ** 2 == pytest.approx(P[35], abs=2e-3)
