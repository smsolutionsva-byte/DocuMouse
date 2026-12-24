"""Density-matrix simulations in Qiskit Aer, cross-checked against explicit Kraus algebra (B3)."""
from __future__ import annotations

import numpy as np

from ..noise.channels import CHANNELS, apply, coherent_information, holevo_basis

STATES = {"zero": (1, []), "one": (1, [("x", 0)]), "plus": (1, [("h", 0)]),
          "bell": (2, [("h", 0), ("cx", 0, 1)]), "ghz3": (3, [("h", 0), ("cx", 0, 1), ("cx", 1, 2)])}


def ideal(name):
    from qiskit import QuantumCircuit
    from qiskit.quantum_info import Statevector
    n, ops = STATES[name]
    qc = QuantumCircuit(n)
    for g, *q in ops:
        getattr(qc, g)(*q)
    return qc, np.asarray(Statevector(qc))


def aer_density(name, kraus):
    """Prepare the state ideally, then apply the channel to every qubit, in Aer's density_matrix method."""
    from qiskit_aer import AerSimulator
    from qiskit_aer.noise import kraus_error
    qc, _ = ideal(name)
    err = kraus_error([np.asarray(k) for k in kraus]).to_instruction()
    for q in range(qc.num_qubits):
        qc.append(err, [q])
    qc.save_density_matrix()
    return np.asarray(AerSimulator(method="density_matrix").run(qc).result().data(0)["density_matrix"])


def kraus_density(name, kraus):
    _, psi = ideal(name)
    n = int(np.log2(len(psi)))
    rho = np.outer(psi, psi.conj())
    for q in range(n):
        rho = apply(kraus, rho, q, n)
    return rho


def sweep(grid):
    rows = []
    for cname, chan in CHANNELS.items():
        for s in grid:
            k = chan(s)
            ic, fe = coherent_information(k)
            hb = holevo_basis(k)
            for st in STATES:
                rho, ref = aer_density(st, k), kraus_density(st, k)
                _, psi = ideal(st)
                rows.append({"channel": cname, "strength": s, "state": st,
                             "fidelity": float(np.real(psi.conj() @ rho @ psi)),
                             "aer_vs_kraus_maxdiff": float(np.abs(rho - ref).max()),
                             "coherent_information": ic, "entanglement_fidelity": fe,
                             "mi_Z": hb["Z"]["mi"], "mi_X": hb["X"]["mi"], "best_acc_Z": hb["Z"]["best_accuracy"],
                             "naive_acc_Z": hb["Z"]["naive_accuracy"], "best_acc_X": hb["X"]["best_accuracy"]})
    return rows


def builtin_checks():
    """Our parametrisations against Aer's own constructors, plus a readout-error sampling check."""
    from qiskit import QuantumCircuit
    from qiskit.quantum_info import SuperOp
    from qiskit_aer import AerSimulator
    from qiskit_aer import noise as N
    from ..noise import channels as c
    d = lambda k, e: float(np.abs(sum(np.kron(a.conj(), a) for a in k) - SuperOp(e).data).max())  # noqa: E731
    t1, t = 200e-6, 50e-6
    out = {"depolarizing": d(c.depolarizing(.3), N.depolarizing_error(.3, 1)),
           "amplitude_damping": d(c.amplitude_damping(.3), N.amplitude_damping_error(.3)),
           "phase_damping": d(c.phase_damping(.3), N.phase_damping_error(.3)),
           "thermal_T2=2T1": d(c.thermal(1 - np.exp(-t / t1), .1),
                               N.thermal_relaxation_error(t1, 2 * t1, t, excited_state_population=.1))}
    nm = N.NoiseModel()
    nm.add_all_qubit_readout_error(N.ReadoutError([[.98, .02], [.05, .95]]))
    qc = QuantumCircuit(1, 1)
    qc.x(0)
    qc.measure(0, 0)
    r = AerSimulator(noise_model=nm, seed_simulator=7).run(qc, shots=200_000).result().get_counts()
    out["readout_P(0|1)_sampled"] = r.get("0", 0) / 200_000
    out["readout_P(0|1)_expected"] = 0.05
    return out


def correlated_dephasing(grid):
    """Independent vs perfectly correlated (ZZ) phase flips with the same per-qubit marginal p."""
    s = 1 / np.sqrt(2)
    bell = {"phi_plus": np.array([s, 0, 0, s]), "psi_plus": np.array([0, s, s, 0]), "plus_plus": np.full(4, .5)}
    z1, z2, i4 = np.kron(np.eye(2), np.diag([1, -1])), np.kron(np.diag([1, -1]), np.eye(2)), np.eye(4)
    rows = []
    for p in grid:
        for st, v in bell.items():
            rho = np.outer(v, v)
            ind = sum(w * k @ rho @ k for w, k in (((1 - p) ** 2, i4), (p * (1 - p), z1), (p * (1 - p), z2), (p * p, z1 @ z2)))
            cor = (1 - p) * rho + p * z1 @ z2 @ rho @ z1 @ z2
            rows.append({"p": p, "state": st, "independent": float(v @ ind @ v), "correlated": float(v @ cor @ v)})
    return rows
