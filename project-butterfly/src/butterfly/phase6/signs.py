"""Which way should the shifts point? Derived twice, from the chip's Hamiltonian and from the pulses, without using any measured outcome.

Values: IBM's Hamiltonian for ibmq_lima (qiskit-ibm-runtime snapshot), rad/ns. H = sum w_i/2 (1 - Z_i) + delta_i/2 O_i (O_i - 1) + sum J_ij (a_i+ a_j + h.c.),
so |1> lies above |0> and a positive shift means a faster qubit."""
from __future__ import annotations

import numpy as np

W = {0: 31.60244634701445, 1: 32.222195539816184, 2: 32.9709602992653, 3: 33.321865847041835}
D = {0: -2.109526390232452, 1: -2.0002465324219205, 2: -2.0960936199138844, 3: -2.0812544393432897}
J = {(0, 1): .011088625669671271, (1, 2): .011792549393436342, (1, 3): .011913891984976947}


def levels(move_1=0., n=4):
    """Dressed energies of four coupled transmons. Returns E(occupations) in kHz; the state with the largest overlap carries the label."""
    a, I = np.diag(np.sqrt(np.arange(1, n)), 1), np.eye(n)

    def op(k):
        r = np.eye(1)
        for i in range(4):
            r = np.kron(r, a if i == k else I)
        return r
    A = [op(k) for k in range(4)]
    H = 0
    for q in range(4):
        m = A[q].T @ A[q]
        H = H + (W[q] + (2e-3 * np.pi * move_1 if q == 1 else 0)) * m + D[q] / 2 * (m @ m - m)
    for (x, y), g in J.items():
        H = H + g * (A[x].T @ A[y] + A[y].T @ A[x])
    e, V = np.linalg.eigh(H)
    return lambda *o: float(e[(V[int(np.dot(o, [n ** 3, n ** 2, n, 1]))] ** 2).argmax()] / (2 * np.pi) * 1e6)


def hamiltonian():
    def shift(E, q, one):
        o = [0, one, 0, 0]
        p = list(o)
        p[q] = 1
        return E(*p) - E(*o)
    E = levels()
    return {"shift_kHz_if_qubit_1_excited": {q: shift(E, q, 1) - shift(E, q, 0) for q in (0, 2)}, "shift_kHz_if_qubit_1_in_level_2": {q: shift(E, q, 2) - shift(E, q, 0) for q in (0, 2)},
            "direct_coupling_0_2_kHz": E(1, 0, 1, 0) - E(1, 0, 0, 0) - E(0, 0, 1, 0) + E(0, 0, 0, 0),
            "if_qubit_1_moves_MHz": {str(d): [(lambda F: shift(F, q, 1) - shift(F, q, 0))(levels(d)) for q in (0, 2)] for d in (-30, -10, 10, 30)}}


def rz(a):
    return np.diag([np.exp(-.5j * a), np.exp(.5j * a)])


SX = .5 * np.array([[1 + 1j, 1 - 1j], [1 - 1j, 1 + 1j]])
H = rz(np.pi / 2) @ SX @ rz(np.pi / 2)
READ = {"X: H; Y: S-dagger H (textbook)": (H, H @ rz(-np.pi / 2)), "X: rz(+90) sx; Y: sx": (SX @ rz(np.pi / 2), SX), "X: rz(-90) sx; Y: sx": (SX @ rz(-np.pi / 2), SX)}


def pulses(f=10., us=5.):
    """P(1) in X and Y after sx, a wait at f kHz above the drive, and each way to read X and Y. X above 1/2 means a faster qubit gives more ones in X."""
    idle = np.diag([1, np.exp(-2e-3j * np.pi * f * us)])
    p = lambda U: float(abs((U @ idle @ SX)[1, 0]) ** 2)
    return {n: {"P1_X": p(x), "P1_Y": p(y)} for n, (x, y) in READ.items()}
