"""Single-qubit Kraus channels with a strength parameter in [0,1], plus analytic references."""
from __future__ import annotations

import numpy as np

I2 = np.eye(2, dtype=complex)
X = np.array([[0, 1], [1, 0]], complex)
Y = np.array([[0, -1j], [1j, 0]])
Z = np.diag([1, -1]).astype(complex)


def bit_flip(s):
    return [np.sqrt(1 - s) * I2, np.sqrt(s) * X]


def phase_flip(s):
    return [np.sqrt(1 - s) * I2, np.sqrt(s) * Z]


def pauli_xyz(s):
    """X, Y, Z each with probability s/3."""
    return [np.sqrt(1 - s) * I2] + [np.sqrt(s / 3) * P for P in (X, Y, Z)]


def depolarizing(s):
    """rho -> (1-s) rho + s I/2; s=1 is complete depolarisation (not inversion)."""
    return [np.sqrt(1 - 3 * s / 4) * I2] + [np.sqrt(s / 4) * P for P in (X, Y, Z)]


def amplitude_damping(s):
    return [np.array([[1, 0], [0, np.sqrt(1 - s)]], complex), np.array([[0, np.sqrt(s)], [0, 0]], complex)]


def phase_damping(s):
    return [np.array([[1, 0], [0, np.sqrt(1 - s)]], complex), np.array([[0, 0], [0, np.sqrt(s)]], complex)]


def thermal(s, p1=0.1):
    """Generalised amplitude damping toward excited population p1 (T1-limited thermal relaxation)."""
    a = amplitude_damping(s)
    b = [X @ k @ X for k in a]
    return [np.sqrt(1 - p1) * k for k in a] + [np.sqrt(p1) * k for k in b]


def coherent_x(s):
    """Unitary over-rotation about X by angle pi*s: strength is an angle, not a probability."""
    t = np.pi * s / 2
    return [np.cos(t) * I2 - 1j * np.sin(t) * X]


CHANNELS = {f.__name__: f for f in (bit_flip, phase_flip, pauli_xyz, depolarizing, amplitude_damping, phase_damping,
                                    thermal, coherent_x)}


def apply(kraus, rho, qubit: int, n: int):
    out = np.zeros_like(rho)
    for k in kraus:
        op = np.eye(1)
        for j in range(n - 1, -1, -1):  # little-endian, matching Qiskit
            op = np.kron(op, k if j == qubit else I2)
        out = out + op @ rho @ op.conj().T
    return out


def entropy_bits(rho):
    w = np.linalg.eigvalsh(rho)
    w = w[w > 1e-13]
    return float(-(w * np.log2(w)).sum())


def coherent_information(kraus):
    """I_c for a maximally mixed input: S(B) - S(RB). Positive values lower-bound quantum capacity."""
    phi = np.zeros(4, complex)
    phi[[0, 3]] = 1 / np.sqrt(2)
    out = apply(kraus, np.outer(phi, phi.conj()), 0, 2)
    r = out.reshape(2, 2, 2, 2)
    rb = np.einsum("abac->bc", r)  # trace out reference (high-order qubit)
    return entropy_bits(rb) - entropy_bits(out), float(np.real(phi.conj() @ out @ phi))


def holevo_basis(kraus):
    """Accessible classical information (bits) for uniformly random Z- and X-basis inputs and measurements."""
    from ..statistics.information import h2
    res = {}
    for name, u in (("Z", I2), ("X", np.array([[1, 1], [1, -1]], complex) / np.sqrt(2))):
        p1 = []
        for b in (0, 1):
            v = u[:, b]
            o = sum(k @ np.outer(v, v.conj()) @ k.conj().T for k in kraus)
            p1.append(float(np.real(u[:, 1].conj() @ o @ u[:, 1])))
        p1 = np.clip(p1, 0, 1)
        res[name] = {"mi": float(h2(p1.mean()) - np.mean(h2(p1))), "best_accuracy": float(0.5 + abs(p1[1] - p1[0]) / 2),
                     "naive_accuracy": float((1 - p1[0] + p1[1]) / 2)}
    return res
