"""SYNTHETIC. Error correction when the noise mechanism is unknown to the decoder or changes without notice.

Surface-code memories (Stim) decoded by minimum-weight matching (PyMatching). Decoders differ only in edge weights.
Adaptive weights come from pairwise detector statistics (Spitz et al., Adv. Quantum Technol. 1, 1800012, 2018).
"""
from __future__ import annotations

from math import comb

import numpy as np
import pymatching
import stim

BASE = {"idle": .004, "gate": .002, "meas": .004}


def circuit(d, mech):
    """Rotated memory-Z circuit with d rounds. `mech` changes where errors happen, not the circuit."""
    p = dict(BASE)
    bias, hot, scale = None, None, 1.0
    if mech == "measurement_dominated":
        p.update(idle=.001, gate=.001, meas=.03)
    elif mech == "idle_dominated":
        p.update(idle=.03, gate=.0005, meas=.0005)
    elif mech == "bit_flip_biased":
        p.update(gate=.001)
        bias = (.02, 1e-4, 1e-4)
    elif mech == "hot_spot":
        hot = .12
    elif mech == "scaled_x2":
        scale = 2.0
    elif mech != "baseline":
        raise ValueError(mech)
    c = stim.Circuit.generated("surface_code:rotated_memory_z", distance=d, rounds=d,
                               before_round_data_depolarization=.0123, after_clifford_depolarization=p["gate"] * scale,
                               before_measure_flip_probability=p["meas"] * scale, after_reset_flip_probability=p["meas"] * scale)
    data = None
    out = stim.Circuit()

    def walk(block):
        nonlocal data
        o = stim.Circuit()
        for op in block:
            if isinstance(op, stim.CircuitRepeatBlock):
                o.append(stim.CircuitRepeatBlock(op.repeat_count, walk(op.body_copy())))
            elif op.name == "DEPOLARIZE1" and abs(op.gate_args_copy()[0] - .0123) < 1e-9:
                q = [t.value for t in op.targets_copy()]
                if bias:
                    o.append("PAULI_CHANNEL_1", q, bias)
                else:
                    o.append("DEPOLARIZE1", q, p["idle"] * scale)
                if hot:                                       # two neighbouring data qubits near the centre go bad
                    m = len(q) // 2
                    o.append("DEPOLARIZE1", q[m:m + 2], hot)
            else:
                o.append(op)
        return o
    out = walk(c)
    return out


class Decoder:
    """Fixed matching graph of the baseline circuit with replaceable edge probabilities."""

    def __init__(self, d):
        self.base = circuit(d, "baseline")
        dem = self.base.detector_error_model(decompose_errors=True)
        g = pymatching.Matching.from_detector_error_model(dem)
        self.n = dem.num_detectors
        self.edges = []
        for u, v, a in g.edges():
            b = v is None or v >= self.n
            self.edges.append((u, None if b else v, frozenset(a["fault_ids"]), a["error_probability"]))
        self.prior = np.array([e[3] for e in self.edges])
        self.inner = np.array([i for i, e in enumerate(self.edges) if e[1] is not None])
        self.outer = np.array([i for i, e in enumerate(self.edges) if e[1] is None])
        self.u = np.array([e[0] for e in self.edges])
        self.v = np.array([-1 if e[1] is None else e[1] for e in self.edges])

    def matcher(self, p):
        m = pymatching.Matching()
        w = np.log((1 - p) / p)
        for (u, v, f, _), wi, pi in zip(self.edges, w, p):
            if v is None:
                m.add_boundary_edge(u, weight=wi, fault_ids=set(f), error_probability=pi, merge_strategy="independent")
            else:
                m.add_edge(u, v, weight=wi, fault_ids=set(f), error_probability=pi, merge_strategy="independent")
        m.ensure_num_fault_ids(1)
        return m

    def estimate(self, det, prior_shots=200):
        """Edge probabilities from detection events only (no logical outcomes), shrunk towards the prior."""
        n = len(det)
        x = det.astype(np.float32)
        m = x.mean(0).astype(float)
        cc = (x.T @ x / n).astype(float)
        i, j = self.u[self.inner], self.v[self.inner]
        num, den = cc[i, j] - m[i] * m[j], 1 - 2 * m[i] - 2 * m[j] + 4 * cc[i, j]
        q = .5 - np.sqrt(np.clip(.25 - num / np.where(np.abs(den) < 1e-6, 1e-6, den), 0, .25))
        p = np.empty(len(self.edges))
        p[self.inner] = np.clip(q, 1e-6, .45)
        # single-detector boundary edges: what the pair edges do not account for
        prod = np.ones(self.n)
        np.multiply.at(prod, i, 1 - 2 * p[self.inner])
        np.multiply.at(prod, j, 1 - 2 * p[self.inner])
        rest = .5 * (1 - (1 - 2 * m) / np.maximum(prod, .05))
        k = np.bincount(self.u[self.outer], minlength=self.n)
        p[self.outer] = np.clip(rest[self.u[self.outer]] / np.maximum(k[self.u[self.outer]], 1), 1e-6, .45)
        return np.clip((n * p + prior_shots * self.prior) / (n + prior_shots), 1e-6, .45)


def sample(c, n, seed):
    det, obs = c.compile_detector_sampler(seed=seed).sample(n, separate_observables=True)
    return det, obs[:, 0]


def bursty(c, n, seed, share=.05, factor_mech="idle_dominated", d=None):
    """Mechanism no independent-error graph can represent: a random 5 % of shots suffer much stronger noise."""
    rng = np.random.default_rng(seed)
    k = int(rng.binomial(n, share))
    a, oa = sample(c, n - k, seed + 1)
    b, ob = sample(circuit(d, factor_mech), k, seed + 2)
    o = rng.permutation(n)
    return np.concatenate([a, b])[o], np.concatenate([oa, ob])[o]


MECHS = ["measurement_dominated", "idle_dominated", "bit_flip_biased", "hot_spot", "bursty", "scaled_x2"]


def _draw(d, mech, n, seed):
    if mech == "bursty":
        return bursty(circuit(d, "baseline"), n, seed, d=d)
    return sample(circuit(d, mech), n, seed)


def replicate(d, mech, cfg, seed):
    """One stream: `pre` baseline shots, then the mechanism changes. Failure rates on common fresh test shots.

    windowed: trailing window, not told about the change. flagged: window restarts at the change (a perfect sensor).
    sham_flag: window restarts at a random earlier time (a sensor unrelated to the change).
    """
    s = int(np.random.SeedSequence([cfg["seed"], d, MECHS.index(mech), seed]).generate_state(1)[0])
    dec = Decoder(d)
    W, pre = cfg["window"], cfg["window"]
    det0, _ = _draw(d, "baseline", pre, s)
    det1, _ = _draw(d, mech, max(cfg["checkpoints"]), s + 11)
    test, obs = _draw(d, mech, cfg["test_shots"], s + 23)
    fail = lambda m: float((m.decode_batch(test)[:, 0] != obs).mean())  # noqa: E731
    true = circuit(d, "baseline" if mech == "bursty" else mech)
    out = {"no_correction": float(obs.mean()), "static": fail(dec.matcher(dec.prior)),
           "uniform": fail(dec.matcher(np.full(len(dec.prior), .01))),
           "informed": fail(pymatching.Matching.from_detector_error_model(true.detector_error_model(decompose_errors=True)))}
    big, _ = _draw(d, mech, cfg["reference_shots"], s + 37)
    out["learned_reference"] = fail(dec.matcher(dec.estimate(big)))
    rng = np.random.default_rng(s)
    back = int(rng.integers(pre // 4, 3 * pre // 4))
    for n in cfg["checkpoints"]:
        stream = np.concatenate([det0, det1[:n]])
        out[f"windowed@{n}"] = fail(dec.matcher(dec.estimate(stream[-W:])))
        out[f"flagged@{n}"] = fail(dec.matcher(dec.estimate(det1[max(0, n - W):n]))) if n else out["static"]
        out[f"sham_flag@{n}"] = fail(dec.matcher(dec.estimate(stream[-min(W, n + back):])))
    return out


def pilot_table(ks=(0, 1, 3, 5, 9, 15), ps=(.05, .2, .35, .5, .65, .8, .95)):
    """Exact: five-fold repetition over a binary symmetric channel whose flip probability silently jumps to p.

    Without known (pilot) bits a decoder cannot tell p from 1 - p, whatever it does with the data.
    """
    rows = []
    for p in ps:
        maj = sum(comb(5, k) * p ** k * (1 - p) ** (5 - k) for k in range(3))
        best = max(maj, 1 - maj)
        for k in ks:
            # sign chosen by majority of k pilots; ties (and k = 0) keep the old assumption p < 1/2
            flip = sum(comb(k, j) * p ** j * (1 - p) ** (k - j) for j in range(k + 1) if 2 * j > k)
            rows.append({"p": p, "pilots": k, "accuracy": (1 - flip) * maj + flip * (1 - maj), "accuracy_sign_known": best})
    return rows
