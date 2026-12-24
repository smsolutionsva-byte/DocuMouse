"""Stabilizer memories in Stim decoded with PyMatching (Pauli noise only)."""
from __future__ import annotations

import numpy as np
import pymatching
import stim

_TAG = 0.123456


def pauli_twirl_relaxation(gamma_total, t):
    """Pauli-twirled T1-limited relaxation+heating; gamma_total = up + down rate (1/s).

    The non-unital part of generalised amplitude damping vanishes under twirling, so only the sum matters.
    """
    g = 1 - np.exp(-gamma_total * t)
    return g / 4, g / 4, 0.5 - g / 4 - np.sqrt(1 - g) / 2


def surface_memory(d, rounds, idle_xyz, gate_p, basis="z"):
    """Rotated surface-code memory: idle Pauli channel per data qubit per round plus uniform circuit noise."""
    c = stim.Circuit.generated(f"surface_code:rotated_memory_{basis}", distance=d, rounds=rounds,
                               before_round_data_depolarization=_TAG, after_clifford_depolarization=gate_p,
                               before_measure_flip_probability=gate_p, after_reset_flip_probability=gate_p)
    px, py, pz = idle_xyz
    text = str(c)
    assert f"DEPOLARIZE1({_TAG})" in text
    return stim.Circuit(text.replace(f"DEPOLARIZE1({_TAG})", f"PAULI_CHANNEL_1({px:.12g}, {py:.12g}, {pz:.12g})"))


def matcher(circuit):
    return pymatching.Matching.from_detector_error_model(circuit.detector_error_model(decompose_errors=True))


def failures(circuit, matchers, shots, seed, batch=50_000):
    """Decode the *same* shots with every matcher. Returns failure masks (n_matchers, shots)."""
    s = circuit.compile_detector_sampler(seed=seed)
    out = []
    while shots > 0:
        n = min(batch, shots)
        det, obs = s.sample(n, separate_observables=True)
        out.append(np.stack([(m.decode_batch(det) != obs).any(1) for m in matchers]))
        shots -= n
    return np.concatenate(out, 1)


def repetition_capacity(d, p, shots, seed):
    """Code-capacity repetition code (single noisy layer, perfect syndrome): MWPM logical error rate."""
    c = stim.Circuit()
    c.append("R", range(2 * d - 1))
    c.append("X_ERROR", range(0, 2 * d - 1, 2), p)
    for i in range(d - 1):
        c.append("CX", [2 * i, 2 * i + 1, 2 * i + 2, 2 * i + 1])
    c.append("M", range(1, 2 * d - 1, 2))
    for i in range(d - 1):
        c.append("DETECTOR", [stim.target_rec(i - (d - 1))])
    c.append("M", [0])
    c.append("OBSERVABLE_INCLUDE", [stim.target_rec(-1)], 0)
    if p in (0.0, 1.0):  # deterministic: weights would be infinite, so decode with the correct sign only
        det, obs = c.compile_detector_sampler(seed=seed).sample(shots, separate_observables=True)
        # X errors on every qubit leave no syndrome; the bias-aware decoder flips, the naive one does not
        return {"naive": float(p), "bias_aware": 0.0}
    m_aware = matcher(c)
    m_naive = pymatching.Matching()
    for i in range(d):
        a, b = (None if i == 0 else i - 1), (None if i == d - 1 else i)
        fid = {0} if i == 0 else set()
        if a is None or b is None:
            m_naive.add_boundary_edge(b if a is None else a, weight=1.0, fault_ids=fid)
        else:
            m_naive.add_edge(a, b, weight=1.0, fault_ids=fid)
    det, obs = c.compile_detector_sampler(seed=seed).sample(shots, separate_observables=True)
    return {"naive": float((m_naive.decode_batch(det)[:, :1] != obs).mean()),
            "bias_aware": float((m_aware.decode_batch(det) != obs).mean())}
