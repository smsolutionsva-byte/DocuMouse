"""Causal adaptive matching decoder on measured surface-code data, against the predictions published with the data.

Record: Google Quantum AI (Zenodo 6804040): detection events, actual logical flips, and predictions of four established
decoders (matching, correlated matching, belief matching, tensor network) for the same shots.

Adaptive prior. Let mechanism j flip the detector set S_j with probability p_j and put t_j = -ln(1 - 2 p_j) / 2. For
independent mechanisms and z = 1 - 2 * event,  -ln<z_i>/2 = sum_{j contains i} t_j  and
(m_i + m_k - m_ik)/2 = sum_{j contains i and k} t_j  with m = -ln<z>/2. These moments are *linear* in t. Mechanisms that
differ only by a shift in time share one scale factor; the factors are found by ridge regression towards the
supplied circuit model. Only syndromes of earlier shots are used; logical outcomes are never used.
"""
from __future__ import annotations

import time
import zipfile

import numpy as np
import pymatching
import stim
from scipy import sparse

from ..runinfo import data_dir

PUBLISHED = ("pymatching", "correlated_matching", "belief_matching", "tensor_network_contraction")


def archive():
    return zipfile.ZipFile(data_dir() / "raw" / "google_qec2022" / "google_qec3v5_experiment_data.zip")


def _bits(z, n):
    return (np.frombuffer(z.read(n).replace(b"\n", b""), np.uint8) - 48).astype(np.uint8)


def load(name, outcomes=True):
    with archive() as z:
        dem = stim.DetectorErrorModel(z.read(f"{name}/circuit_detector_error_model.dem").decode())
        a = np.frombuffer(z.read(f"{name}/detection_events.b8"), np.uint8)
        per = (dem.num_detectors + 7) // 8
        det = np.unpackbits(a.reshape(-1, per), axis=1, bitorder="little")[:, :dem.num_detectors]
        r = {"dem": dem, "det": det}
        if outcomes:
            r["y"] = _bits(z, f"{name}/obs_flips_actual.01")
            r["published"] = {k: _bits(z, f"{name}/obs_flips_predicted_by_{k}.01") for k in PUBLISHED}
            r["pij"] = {k: stim.DetectorErrorModel(z.read(f"{name}/pij_from_{k}.dem").decode()) for k in ("even_for_odd", "odd_for_even")}
    return r


class Prior:
    """Time-tied linear moment model of a detector error model."""

    def __init__(self, dem):
        self.dem = dem.flattened()
        xy = dem.get_detector_coordinates()
        self.err = [i for i in self.dem if i.type == "error"]
        self.p0 = np.array([i.args_copy()[0] for i in self.err])
        sets, sig = [], {}
        cls = []
        for e in self.err:
            c = {}
            for t in e.targets_copy():
                if t.is_relative_detector_id():
                    c[t.val] = c.get(t.val, 0) ^ 1
            s = tuple(sorted(k for k, v in c.items() if v))
            sets.append(s)
            q = [xy[k] for k in s]
            t0 = min((w[-1] for w in q), default=0)
            key = tuple(sorted((*w[:-1], w[-1] - t0) for w in q))
            cls.append(sig.setdefault(key, len(sig)))
        self.cls, self.ncls = np.array(cls), len(sig)
        t = -.5 * np.log1p(-2 * self.p0)
        pair, pk = {}, {}
        r, c, v = [], [], []
        for j, s in enumerate(sets):
            for a in range(len(s)):
                for b in range(a, len(s)):
                    i = pair.setdefault((s[a], s[b]), len(pair))
                    r.append(i), c.append(cls[j]), v.append(t[j])
        self.pairs = np.array(list(pair))
        rows = []
        for (a, b) in pair:
            t0 = min(xy[a][-1], xy[b][-1])
            rows.append(pk.setdefault(tuple(sorted(((*xy[a][:-1], xy[a][-1] - t0), (*xy[b][:-1], xy[b][-1] - t0)))), len(pk)))
        self.rows, self.nrow = np.array(rows), len(pk)
        A = sparse.coo_matrix((v, (r, c)), (len(pair), self.ncls)).tocsr()
        self.T = sparse.coo_matrix((np.ones(len(rows)), (rows, np.arange(len(rows)))), (self.nrow, len(rows))).tocsr()
        self.A = (self.T @ A).toarray()
        self.t = t

    def moments(self, det):
        """Sufficient statistics of a block: single and pair event counts."""
        d = det.astype(np.float32)
        a, b = self.pairs.T
        return np.array(len(d), float), d.sum(0).astype(float), (d.T @ d)[a, b].astype(float)

    def scales(self, stat, strength):
        n, s, c = stat
        a, b = self.pairs.T
        f, g = s / n, c / n
        m = -.5 * np.log(np.clip(1 - 2 * f, .02, 1))
        both = np.clip(1 - 2 * (f[a] + f[b] - 2 * g), .02, 1)
        y = np.where(a == b, m[a], .5 * (m[a] + m[b] + .5 * np.log(both)))
        var = np.where(a == b, f[a] / n, (g + .25 * (f[a] + f[b]) ** 2) / n) + 1e-9
        Y, V = self.T @ y, self.T @ var
        w = 1 / np.sqrt(V + (.05 * self.A.sum(1)) ** 2)           # 5 % model error keeps a few large moments from dominating
        M = np.vstack([self.A * w[:, None], np.eye(self.ncls) * strength])
        x = np.linalg.lstsq(M, np.r_[(Y - self.A.sum(1)) * w, np.zeros(self.ncls)], rcond=None)[0]
        return np.clip(1 + x, .1, 6)

    def model(self, scale):
        p = .5 * (1 - np.exp(-2 * self.t * scale[self.cls]))
        out = stim.DetectorErrorModel()
        for e, q in zip(self.err, np.clip(p, 1e-6, .45)):
            out.append("error", float(q), e.targets_copy())
        for i in self.dem:
            if i.type == "detector":
                out.append(i)
        return out


def decode(dem, det, corr=True):
    m = pymatching.Matching.from_detector_error_model(dem, enable_correlations=corr)
    return m.decode_batch(det, enable_correlations=corr)[:, 0].astype(np.uint8)


def adaptive(r, block, strength, half=np.inf, first_only=False, corr=True):
    """Block b is decoded with a prior estimated from blocks < b (block 0 uses the supplied circuit model)."""
    pr, det = Prior(r["dem"]), r["det"]
    out, stat, tm = np.empty(len(det), np.uint8), None, {"update": 0., "decode": 0., "n": 0}
    dem, g, S = r["dem"], .5 ** (block / half), []
    for i in range(0, len(det), block):
        x = det[i:i + block]
        t = time.perf_counter()
        out[i:i + block] = decode(dem, x, corr)
        tm["decode"] += time.perf_counter() - t
        if first_only and stat is not None:
            continue
        t = time.perf_counter()
        new = pr.moments(x)
        stat = new if stat is None else tuple(g * a + b for a, b in zip(stat, new))
        s = pr.scales(stat, strength)
        dem = pr.model(s)
        tm["update"] += time.perf_counter() - t
        tm["n"] += 1
        S.append(s)
    return out, np.array(S), tm


def crossed(r, corr=True):
    """The non-causal p_ij models published with the data (even shots -> odd shots and the reverse)."""
    out = np.empty(len(r["det"]), np.uint8)
    out[1::2] = decode(r["pij"]["even_for_odd"], r["det"][1::2], corr)
    out[::2] = decode(r["pij"]["odd_for_even"], r["det"][::2], corr)
    return out


def belief(dem, det, iterations):
    from beliefmatching import BeliefMatching
    return BeliefMatching(dem, max_bp_iters=iterations).decode_batch(det)[:, 0].astype(np.uint8)


def compare(name, c):
    """Published predictions, and our decoders with the supplied, first-block and continuously adapted priors."""
    r = load(name)
    y, det, B = r["y"], r["det"], c["block"]
    pr = Prior(r["dem"])
    P = {f"published_{k}": v for k, v in r["published"].items()}
    P["correlated_prior"] = decode(r["dem"], det)
    P["correlated_adaptive"], _, tm = adaptive(r, B, c["strength"])
    t = time.perf_counter()
    P["belief_prior"] = belief(r["dem"], det, c["bp_iterations"])
    sec = time.perf_counter() - t
    P["belief_adaptive"], P["belief_first_block"] = P["belief_prior"].copy(), P["belief_prior"].copy()
    stat, first = None, None
    for i in range(0, len(det) - B, B):
        new = pr.moments(det[i:i + B])
        stat = new if stat is None else tuple(a + b for a, b in zip(stat, new))
        dem = pr.model(pr.scales(stat, c["strength"]))
        x = belief(dem, det[i + B:i + 2 * B], c["bp_iterations"])
        P["belief_adaptive"][i + B:i + 2 * B] = x
        first = first or dem
        P["belief_first_block"][i + B:i + 2 * B] = x if i == 0 else belief(first, det[i + B:i + 2 * B], c["bp_iterations"])
    W = {k: (v != y) for k, v in P.items()} | {"actual_zero": y > 0}
    blocks = {k: W[k].reshape(-1, B).mean(1) for k in ("belief_prior", "belief_adaptive", "correlated_prior", "correlated_adaptive")}
    return {"name": name, "detectors": int(det.shape[1]), "mechanisms": len(pr.err), "tied_classes": pr.ncls, "logical_error": {k: float(v.mean()) for k, v in W.items()},
            "event_rate_by_block": det.reshape(-1, B, det.shape[1]).mean((1, 2)), "by_block": blocks,
            "microseconds_per_shot": {"belief_matching": 1e6 * sec / len(det), "correlated_matching": 1e6 * tm["decode"] / len(det)},
            "prior_update_ms": 1e3 * tm["update"] / tm["n"], "wrong": W}
