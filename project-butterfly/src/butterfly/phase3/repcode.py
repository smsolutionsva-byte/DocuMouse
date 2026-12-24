"""Do calibration readings taken before a circuit predict its individual error-detection outcomes?

Record: IBM repetition-code snapshots (Zenodo 20768087). `calibration.json` is the device calibration captured at submission,
hence before every outcome of the snapshot. Each detector outcome (did this syndrome bit change?) is one measured event.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from ..runinfo import data_dir

DEVICES = ("fez", "kingston", "pittsburgh")


def snapshots(device, dates=None):
    """[(calibration time, directory)] in time order; only calibration files are opened here."""
    root = data_dir() / "raw" / "ibm_repcode2026" / f"ibm_{device}"
    out = []
    for p in sorted(root.glob("d*_r*/job_*")):
        when = pd.Timestamp(json.loads((p / "calibration.json").read_text())["last_update_date"]).tz_convert("UTC")
        if dates is None or dates[0] <= when.strftime("%Y-%m-%d") <= dates[1]:
            out.append((when, p))
    return sorted(out, key=lambda x: (x[0], str(x[1])))


def _bits(v):
    a = np.asarray([[int(c) for c in s] for s in v] if isinstance(v[0], str) else v, dtype=np.uint8)
    return a


def _cal(c):
    q = [{p["name"]: p["value"] for p in x} for x in c["qubits"]]
    two = {}
    for g in c["gates"]:
        if len(g["qubits"]) == 2:
            e = [p["value"] for p in g["parameters"] if p["name"] == "gate_error"]
            if e:
                two[tuple(sorted(g["qubits"]))] = e[0]
    one = {g["qubits"][0]: p["value"] for g in c["gates"] if g["gate"] == "sx" for p in g["parameters"] if p["name"] == "gate_error"}
    return q, two, one


def _telemetry(q, two, a, nb):
    """Calibration values that concern one ancilla and its two data qubits; missing values become typical ones."""
    f = lambda x, d: float(x) if x is not None and np.isfinite(x) and x > 0 else d
    t = [np.log(f(q[i].get(k), 120.) / 120.) for k in ("T1", "T2") for i in (a, *nb)]
    e = [np.log(np.clip(f(two.get(tuple(sorted((a, d)))), .003), 1e-3, .3) / .003) for d in nb]
    r = [np.log(np.clip(f(q[i].get("readout_error"), .01), 1e-3, .4) / .01) for i in (a, *nb)]
    return [t[0], t[1] + t[2], t[3], t[4] + t[5], e[0] + e[1], r[0], r[1] + r[2]]


TELEMETRY = ["T1_anc", "T1_data", "T2_anc", "T2_data", "cz", "ro_anc", "ro_data"]


def read(path):
    """Chains of one snapshot: list of (state, chain qubits, detectors (n, rounds + 1, d - 1), data readout (n, d))."""
    info = json.loads((path / "info.json").read_text())
    m, R, out = info["d"] - 1, info["rounds"], []
    for circ in json.loads((path / "bitstrings.json").read_text()):
        for reg, v in circ["per_shot_cregs"].items():
            if not reg.startswith("c_data_"):
                continue
            d, s = _bits(v), _bits(circ["per_shot_cregs"][reg.replace("data", "syndrome")])
            if s.shape[1] != m * R or d.shape[1] != info["d"]:
                continue
            s = s.reshape(len(s), R, m)
            det = np.concatenate([s[:, :1], s[:, 1:] ^ s[:, :-1], (s[:, -1] ^ d[:, 1:] ^ d[:, :-1])[:, None]], 1)
            out.append((circ["metadata"]["logical_state"], [int(x) for x in reg[7:].split("_")], det, d))
    return info, out


def table(job, nbin=16):
    """One row per detector: event counts in `nbin` consecutive parts of the shots, with prior calibration values."""
    when, path = job
    q, two, _ = _cal(json.loads((path / "calibration.json").read_text()))
    info, chains = read(path)
    m, R, rows = info["d"] - 1, info["rounds"], []
    for state, chain, det, _ in chains:
        b = len(det) // nbin
        cnt = det[:b * nbin].reshape(nbin, b, R + 1, m).sum(1)
        for r in range(R + 1):
            kind = "first" if r == 0 else "final" if r == R else "bulk"
            for i in range(m):
                a, nb = chain[2 * i + 1], (chain[2 * i], chain[2 * i + 2])
                rows.append((path.parts[-3], when.isoformat(), "/".join(path.parts[-3:]), state, info["d"], R, info["basis"], r, kind, a, *nb, b,
                             *_telemetry(q, two, a, nb), *cnt[:, r, i]))
    cols = ["device", "cal", "snapshot", "state", "d", "rounds", "basis", "r", "kind", "anc", "d1", "d2", "bin"] + TELEMETRY
    return pd.DataFrame(rows, columns=cols + [f"n{i}" for i in range(nbin)])


# ---------------------------------------------------------------- model
GROUP = ["basis", "state", "kind"]


def design(df, telemetry=True, shuffle=None):
    """Setting terms for every basis x state x detector kind; telemetry slopes for every basis x state."""
    s = (df.basis.eq("X") * 2 + df.state).to_numpy()
    k = df.kind.map({"first": 0, "bulk": 1, "final": 2}).to_numpy()
    G = np.eye(12)[s * 3 + k]
    r, m = df.r.to_numpy() / 5., (df.rounds - df.r).to_numpy() / 5.
    X = [G, np.eye(4)[s] * r[:, None], np.eye(4)[s] * (df.r.to_numpy() == 1)[:, None], np.eye(4)[s] * m[:, None] / 5]
    if telemetry:
        T = df[TELEMETRY].to_numpy()
        if shuffle is not None:
            T = shuffled(df, T, shuffle)
        X += [(np.eye(4)[s][:, :, None] * T[:, None]).reshape(len(df), -1)]
    return np.hstack(X)


def shuffled(df, T, seed):
    """Every ancilla receives the readings of another ancilla of the same device and calibration (control)."""
    rng = np.random.default_rng(seed)
    out = T.copy()
    key = pd.factorize(df.device + df.cal)[0]
    anc = df.anc.to_numpy()
    for c in np.unique(key):
        i = np.flatnonzero(key == c)
        u, first, inv = np.unique(anc[i], return_index=True, return_inverse=True)
        out[i] = T[i[first[rng.permutation(len(u))]]][inv]
    return out


def fit(X, k, n, ridge=30., offset=0.):
    from scipy.optimize import minimize
    from scipy.special import expit
    s = n.sum()

    def f(b):
        z = X @ b + offset
        v = (n * np.logaddexp(0, z) - k * z).sum() / s + .5 * ridge / s * (b ** 2).sum()
        return v, X.T @ (n * expit(z) - k) / s + ridge / s * b
    return minimize(f, np.zeros(X.shape[1]), jac=True, method="L-BFGS-B", options={"maxiter": 500}).x


def loss(k, n, p):
    """Bits per detector outcome, for every row."""
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return -(k * np.log2(p) + (n - k) * np.log2(1 - p)) / n


# ---------------------------------------------------------------- decoding of the same record
def graph(d, R, p):
    """Repetition-code matching graph. p maps ('space', q), ('time', i), ('diag', i) to probabilities; observable = data qubit 0."""
    import stim
    m = d - 1
    e = stim.DetectorErrorModel()
    D = stim.target_relative_detector_id
    for r in range(R + 1):
        for i in range(m):
            e.append("detector", [i, r], [D(r * m + i)])
    for r in range(R + 1):
        for q in range(d):
            t = [D(r * m + i) for i in (q - 1, q) if 0 <= i < m]
            e.append("error", p["space", q], t + ([stim.target_logical_observable_id(0)] if q == 0 else []))
        if r < R:
            for i in range(m):
                e.append("error", p["time", i], [D(r * m + i), D((r + 1) * m + i)])
                if i + 1 < m:                       # data error between the two CZ gates of one round
                    e.append("error", p["diag", i], [D(r * m + i + 1), D((r + 1) * m + i)])
                    e.append("error", p["anti", i], [D(r * m + i), D((r + 1) * m + i + 1)])
    return e


def edge_probabilities(d, chain, cal, basis, base):
    """Edge weights. base = typical probabilities from development data; cal=None gives the uniform decoder."""
    p = {}
    f = lambda x, z: float(x) if x is not None and np.isfinite(x) and x > 0 else z
    for i in range(d):
        s = 1.
        if cal:
            q = cal[0]
            t = f(q[chain[2 * i]].get("T1" if basis == "Z" else "T2"), 120.)
            s = np.clip(120. / t, .3, 5)
        p["space", i] = min(base["space"] * s, .4)
    for i in range(d - 1):
        s = np.clip(f(cal[0][chain[2 * i + 1]].get("readout_error"), .01) / .01, .3, 8) if cal else 1.
        p["time", i] = min(base["time"] * s, .4)
        s = 1.
        if cal:
            z = [f(cal[1].get(tuple(sorted((chain[2 * i + 1], chain[2 * i + 2 * k])))), .003) for k in (0, 1)]
            s = np.clip(np.mean(z) / .003, .3, 8)
        p["diag", i] = p["anti", i] = min(base["diag"] * s, .4)
    return p


def edge_kinds(pr, m):
    """0 space or boundary, 1 time, 2 diagonal, for every class of time-equivalent edges."""
    out = np.zeros(pr.ncls, int)
    for e, c in zip(pr.err, pr.cls):
        t = [x.val for x in e.targets_copy() if x.is_relative_detector_id()]
        out[c] = 0 if len(t) == 1 or t[0] // m == t[1] // m else 1 if abs(t[0] - t[1]) == m else 2
    return out


def tempered(s, kind):
    """Keep the tuned level of every edge kind; use only half (in log) of the estimated differences between edges."""
    r = np.log(s)
    for k in range(3):
        if (kind == k).any():
            r[kind == k] -= r[kind == k].mean()
    return np.exp(r / 2)


def decode_job(job, base, block_frac, strength):
    """Logical errors of one snapshot: tuned fixed graph | weights from the prior calibration | weights learned online from
    syndromes of earlier shots. Both logical states are interleaved and pooled, because a decoder that estimated its
    prior separately for each state would be told the answer indirectly."""
    import time

    import pymatching

    from .decoding import Prior
    when, path = job
    cal = _cal(json.loads((path / "calibration.json").read_text()))
    info, chains = read(path)
    by, rows = {}, []
    for state, chain, det, data in chains:
        by.setdefault(tuple(chain), {})[state] = (det, data)
    for chain, v in by.items():
        if set(v) != {0, 1}:
            continue
        n = min(len(v[0][0]), len(v[1][0]))
        det = np.stack([v[0][0][:n], v[1][0][:n]], 1).reshape(2 * n, -1)
        flip = np.stack([v[0][1][:n, 0], v[1][1][:n, 0] ^ 1], 1).ravel()
        rec = {"device": path.parts[-3], "cal": when.isoformat(), "snapshot": "/".join(path.parts[-3:]), "chain": "_".join(map(str, chain)),
               "d": info["d"], "rounds": info["rounds"], "basis": info["basis"], "shots": 2 * n}
        G = {k: graph(info["d"], info["rounds"], edge_probabilities(info["d"], chain, c, info["basis"], base))
             for k, c in (("fixed", None), ("calibration", cal))}
        for k, g in G.items():
            rec[k] = int((pymatching.Matching(g).decode_batch(det)[:, 0] != flip).sum())
        pr = Prior(G["fixed"])
        kind, stat, m, bad, t = edge_kinds(pr, info["d"] - 1), None, pymatching.Matching(G["fixed"]), 0, 0.
        full, badf = m, 0
        B = max(int(2 * n * block_frac), 2)
        for i in range(0, 2 * n, B):
            bad += int((m.decode_batch(det[i:i + B])[:, 0] != flip[i:i + B]).sum())
            badf += int((full.decode_batch(det[i:i + B])[:, 0] != flip[i:i + B]).sum())
            s = time.perf_counter()
            new = pr.moments(det[i:i + B])
            stat = new if stat is None else tuple(a + b for a, b in zip(stat, new))
            x = pr.scales(stat, strength)
            m = pymatching.Matching(pr.model(tempered(x, kind)))
            t += time.perf_counter() - s
            full = pymatching.Matching(pr.model(x))
        rec |= {"online": bad, "online_untempered": badf, "update_ms": 1e3 * t * B / (2 * n)}
        rows.append(rec)
    return pd.DataFrame(rows)
