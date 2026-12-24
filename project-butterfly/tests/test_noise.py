import numpy as np
import pytest

from butterfly.experiments.corruption import (GRID, b1_predict, b2_exact, b2_monte_carlo, binomial_failure,
                                              block_distribution)
from butterfly.noise.channels import CHANNELS, coherent_information, holevo_basis
from butterfly.noise.processes import PROCESSES, entropy_rate, spatial
from butterfly.statistics.information import h2


@pytest.mark.parametrize("kind", PROCESSES)
@pytest.mark.parametrize("p", [0, .01, .2, .5, .99, 1])
def test_marginals_match(kind, p):
    m = [PROCESSES[kind](p, 40_000, np.random.default_rng([3, s]))[0].mean() for s in range(12)]
    assert abs(np.mean(m) - p) < 5 * (np.std(m, ddof=1) / np.sqrt(12) + 1e-4)


def test_spatial_marginal_and_correlation():
    e = spatial(.2, 200_000, 5, .5, np.random.default_rng(0))
    assert np.allclose(e.mean(0), .2, atol=.005)
    assert abs(np.corrcoef(e[:, 0], e[:, 4])[0, 1] - .5) < .02


def test_streaky_autocorrelation():
    e = PROCESSES["streaky"](.3, 200_000, np.random.default_rng(1))[0].astype(float)
    assert abs(np.corrcoef(e[:-1], e[1:])[0, 1] - .8) < .01


@pytest.mark.parametrize("name", CHANNELS)
@pytest.mark.parametrize("s", [0, .3, 1])
def test_trace_preserving(name, s):
    k = CHANNELS[name](s)
    assert np.allclose(sum(a.conj().T @ a for a in k), np.eye(2))


def test_known_answers():
    # 99 % bit flip: inversion recovers 99 %; 50 %: nothing left; complete depolarisation is not inversion
    assert holevo_basis(CHANNELS["bit_flip"](.99))["Z"]["best_accuracy"] == pytest.approx(.99)
    assert holevo_basis(CHANNELS["bit_flip"](.99))["Z"]["naive_accuracy"] == pytest.approx(.01)
    assert holevo_basis(CHANNELS["bit_flip"](.5))["Z"]["mi"] == pytest.approx(0, abs=1e-12)
    assert holevo_basis(CHANNELS["bit_flip"](.5))["X"]["mi"] == pytest.approx(1)
    assert holevo_basis(CHANNELS["bit_flip"](1))["Z"]["mi"] == pytest.approx(1)
    assert holevo_basis(CHANNELS["depolarizing"](1))["Z"]["mi"] == pytest.approx(0, abs=1e-12)
    ic, fe = coherent_information(CHANNELS["phase_flip"](.1))
    assert ic == pytest.approx(1 - h2(.1)) and fe == pytest.approx(.9)


def test_block_distributions_normalised_with_matched_marginals():
    for kind in ("iid", "spatial", "streaky", "gilbert_elliott"):
        for p in GRID:
            pats, pe = block_distribution(kind, p, 5)
            assert pe.sum() == pytest.approx(1)
            assert np.allclose(pe @ pats, p)


def test_exact_decoding():
    r = b2_exact(.2, "iid", "repetition5")
    assert r["acc_naive"] == pytest.approx(1 - binomial_failure(5, .2))
    assert b2_exact(.99, "iid", "uncoded")["acc_bias_aware"] == pytest.approx(.99)
    # at p = 1/2 memory leaves information that a repetition code cannot see but a spread code can
    assert b2_exact(.5, "streaky", "repetition5")["mi_bits"] == pytest.approx(0, abs=1e-9)
    assert b2_exact(.5, "streaky", "spread5")["mi_bits"] > .3
    assert b2_exact(.5, "iid", "spread5")["mi_bits"] == pytest.approx(0, abs=1e-9)
    for kind in ("iid", "spatial", "streaky", "gilbert_elliott"):
        for p in GRID:
            r = b2_exact(p, kind, "spread5")
            assert r["mi_bits"] <= r["block_noise_capacity_bits"] + 1e-9


def test_monte_carlo_agrees_with_enumeration():
    for kind in ("iid", "streaky", "gilbert_elliott", "spatial"):
        ex = b2_exact(.2, kind, "spread5")["acc_memory_aware"]
        mc, _ = b2_monte_carlo(.2, kind, "spread5", 20_000, 5)
        assert abs(ex - mc) < 4.5 * np.sqrt(ex * (1 - ex) / 20_000)


def test_entropy_rates():
    assert entropy_rate("iid", .3) == h2(.3)
    for k in ("streaky", "gilbert_elliott", "periodic", "drifting"):
        assert entropy_rate(k, .3) < h2(.3)
        assert entropy_rate(k, 0) == pytest.approx(0, abs=1e-9)


def test_b1_no_gain_for_iid_and_gain_for_streaky():
    r = b1_predict(.3, "iid", 20_000, 1)
    assert r["constant"] - r["learned"] < .003
    r = b1_predict(.3, "streaky", 20_000, 1)
    assert r["constant"] - r["learned"] > .2
    assert r["learned"] >= r["oracle"] - 4 * r["advantage_se"]
