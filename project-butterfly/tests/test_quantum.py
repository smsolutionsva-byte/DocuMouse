import numpy as np
import pytest

from butterfly.experiments.corruption import binomial_failure
from butterfly.quantum import stim_lab as S


@pytest.mark.parametrize("p", [.05, .2, .5, .9, .99])
def test_repetition_matches_binomial(p):
    r = S.repetition_capacity(5, p, 60_000, 3)
    f = binomial_failure(5, p)
    tol = 5 * np.sqrt(.25 / 60_000)
    assert abs(r["naive"] - f) < tol
    assert abs(r["bias_aware"] - min(f, 1 - f)) < tol


def test_twirl_limits():
    assert np.allclose(S.pauli_twirl_relaxation(0, 1e-6), 0)
    assert np.allclose(S.pauli_twirl_relaxation(1e12, 1), .25)


def test_surface_code_suppression():
    ler = []
    for d in (3, 5):
        c = S.surface_memory(d, d, (3e-4, 3e-4, 3e-4), 1e-3)
        ler.append(S.failures(c, [S.matcher(c)], 60_000, 1).mean())
    assert ler[1] < ler[0]


@pytest.mark.aer
def test_aer_agrees_with_kraus_algebra():
    pytest.importorskip("qiskit_aer")
    from butterfly.quantum import aer_lab as A
    assert max(r["aer_vs_kraus_maxdiff"] for r in A.sweep([.1, .5, 1.0])) < 1e-7
    c = A.builtin_checks()
    assert max(v for k, v in c.items() if not k.startswith("readout")) < 1e-9
    assert abs(c["readout_P(0|1)_sampled"] - .05) < .003
