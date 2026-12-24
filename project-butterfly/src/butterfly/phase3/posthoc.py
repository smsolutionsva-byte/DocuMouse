"""POST HOC checks written after the confirmatory results were known. They explain or question results; they confirm nothing."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats as sps

from ..phase2 import atoms as A
from . import interferometer as I


def _gls(X, y, se):
    best = None
    for tau in np.r_[0, np.geomspace(.003, 2, 80)]:
        v = se ** 2 + tau ** 2
        H = X.T @ (X / v[:, None])
        b = np.linalg.solve(H, X.T @ (y / v))
        ll = -.5 * (np.log(v).sum() + ((y - X @ b) ** 2 / v).sum() + np.linalg.slogdet(H)[1])
        if best is None or ll > best[0]:
            best = ll, tau, b, np.sqrt(np.diag(np.linalg.inv(H)))
    q = sps.t(len(y) - X.shape[1]).isf(.005)
    return {"value": best[2], "ci99": [best[2] - q * best[3], best[2] + q * best[3]], "run_scatter_rad": float(best[1]), "log_likelihood": float(best[0])}


def mirror_session(runs):
    F = pd.DataFrame(runs)
    d = F[F.contrast > 5 * F.contrast_se].copy()
    m = {T: I.mirror_only(T) for T in d["T"].unique()}
    x = np.array([m[t] for t in d["T"]]) * d.rate.to_numpy() ** 2
    y = d.phase.to_numpy() - 1.12 * x
    for t in m:
        k = (d["T"] == t).to_numpy()
        y[k] -= 2 * np.pi * np.round((y[k] - y[k][np.argmin(d.rate[k])]) / (2 * np.pi))
    y += 1.12 * x
    O = np.column_stack([(d["T"] == t).astype(float) for t in m])
    lin = 2 * A.K_EFF * d["T"].to_numpy() ** 2 * d.rate.to_numpy()
    se = d.phase_se.to_numpy()
    r = {"base": _gls(np.column_stack([x, O]), y, se)}
    g = _gls(np.column_stack([x, lin, O]), y, se)
    r["with_sideways_velocity"] = {"curvature_ratio": g["value"][0], "ci99": [g["ci99"][0][0], g["ci99"][1][0]], "velocity_mm_s": 1e3 * g["value"][1],
                                   "velocity_ci99_mm_s": [1e3 * g["ci99"][0][1], 1e3 * g["ci99"][1][1]], "log_likelihood": g["log_likelihood"]}
    r["by_T"] = {}
    for t in m:
        k = (d["T"] == t).to_numpy()
        if k.sum() > 3:
            q = _gls(np.column_stack([x[k], np.ones(k.sum())]), y[k], se[k])
            r["by_T"][f"{1e3 * t:.0f} ms"] = {"curvature_ratio": q["value"][0], "ci99": [q["ci99"][0][0], q["ci99"][1][0]], "runs": int(k.sum())}
    low = d.rate.to_numpy() <= .08
    q = _gls(np.column_stack([x, O])[low], y[low], se[low])
    r["rates_up_to_80_mrad_s"] = {"curvature_ratio": q["value"][0], "ci99": [q["ci99"][0][0], q["ci99"][1][0]]}
    # extra distance that reproduces the measured ratio
    zs = np.arange(0, .041, .001)
    c = np.array([np.mean([I.mirror_only(T, z=I.Z_MOT + z) / m[T] for T in m]) for z in zs])
    b = r["base"]
    r["equivalent_extra_distance_mm"] = [float(1e3 * np.interp(v, c, zs)) for v in (b["value"][0], b["ci99"][0][0], b["ci99"][1][0])]
    r["base"] = {"curvature_ratio": b["value"][0], "ci99": [b["ci99"][0][0], b["ci99"][1][0]], "log_likelihood": b["log_likelihood"]}
    # temperature from contrast alone, separately for each T: ln C = a - s^2 rate^2, run-to-run scatter fitted
    r["temperature_uK_by_T"] = {}
    for t in m:
        k = d[(d["T"] == t)]
        s1 = I.envelope(1., t) ** 2
        q = _gls(np.column_stack([k.rate ** 2, np.ones(len(k))]), np.log(k.contrast.to_numpy()), (k.contrast_se / k.contrast).to_numpy())
        r["temperature_uK_by_T"][f"{1e3 * t:.0f} ms"] = {"value": -q["value"][0] / s1, "ci99": [-q["ci99"][1][0] / s1, -q["ci99"][0][0] / s1]}
    return r


# ---------------------------------------------------------------- IBM: attempts to break D3
BASES = [{"space": s, "time": t, "diag": d} for s in (.005, .01, .02) for t in (.03, .05, .08) for d in (.005, .01)]


def attack_job(job, block_frac, strength, base):
    """Fixed graphs tuned with hindsight; online weights given to the wrong edges of the same kind; errors by block."""
    import json
    import zlib

    import pymatching

    from . import repcode as C
    from .decoding import Prior
    _, path = job
    info, chains = C.read(path)
    rng, by, rows = np.random.default_rng(zlib.crc32(str(path.parts[-3:]).encode())), {}, []
    assert json.loads((path / "calibration.json").read_text())
    for state, chain, det, data in chains:
        by.setdefault(tuple(chain), {})[state] = (det, data)
    for chain, v in by.items():
        if set(v) != {0, 1}:
            continue
        n = min(len(v[0][0]), len(v[1][0]))
        det = np.stack([v[0][0][:n], v[1][0][:n]], 1).reshape(2 * n, -1)
        flip = np.stack([v[0][1][:n, 0], v[1][1][:n, 0] ^ 1], 1).ravel()
        G = [C.graph(info["d"], info["rounds"], C.edge_probabilities(info["d"], chain, None, info["basis"], b)) for b in BASES]
        rec = {"device": path.parts[-3], "snapshot": "/".join(path.parts[-3:]), "chain": "_".join(map(str, chain)), "rounds": info["rounds"], "shots": 2 * n}
        for i, g in enumerate(G):
            rec[f"base{i}"] = int((pymatching.Matching(g).decode_batch(det)[:, 0] != flip).sum())
        fixed = G[BASES.index(base)]
        pr, stat, B = Prior(fixed), None, max(int(2 * n * block_frac), 2)
        kind, m = C.edge_kinds(pr, info["d"] - 1), dict.fromkeys(("on", "wrong"), pymatching.Matching(fixed))
        f = pymatching.Matching(fixed)
        for j, i in enumerate(range(0, 2 * n, B)):
            x, y = det[i:i + B], flip[i:i + B]
            rec[f"fixed_b{j}"] = int((f.decode_batch(x)[:, 0] != y).sum())
            for k in m:
                rec[f"{k}_b{j}"] = int((m[k].decode_batch(x)[:, 0] != y).sum())
            new = pr.moments(x)
            stat = new if stat is None else tuple(a + b for a, b in zip(stat, new))
            s = C.tempered(pr.scales(stat, strength), kind)
            w = s.copy()
            for q in range(3):
                w[kind == q] = rng.permutation(s[kind == q])
            m = {"on": pymatching.Matching(pr.model(s)), "wrong": pymatching.Matching(pr.model(w))}
        rows.append(rec)
    return pd.DataFrame(rows)


def attack_ibm(c, jobs, workers=4):
    from concurrent.futures import ProcessPoolExecutor
    from functools import partial

    from . import stats as S
    with ProcessPoolExecutor(workers) as ex:
        D = pd.concat(ex.map(partial(attack_job, block_frac=c["block_frac"], strength=c["strength"], base=c["base"]), jobs, chunksize=2), ignore_index=True)
    J = range(8)
    for k in ("fixed", "on", "wrong"):
        D[k] = D[[f"{k}_b{j}" for j in J]].sum(axis=1)
    b = [f"base{i}" for i in range(len(BASES))]
    D["one_best"] = D[D[b].sum().idxmin()]
    dev_best = {d: v[b].sum().idxmin() for d, v in D.groupby("device")}
    D["best_per_device"] = [r[dev_best[r["device"]]] for _, r in D.iterrows()]
    g = {}
    for k in ("one_best", "best_per_device", "wrong", "fixed"):
        r = S.widest(*[S.cluster_ratio((D[k] - D["on"]).to_numpy(float), D[k].to_numpy(float), q, c["seed"], c["n_boot"], c["alpha"]) for q in ((D.device + D.chain).to_numpy(), D.snapshot.to_numpy())])
        g[f"online_against_{k}"] = r
    g["wrong_edges_against_fixed"] = S.cluster_ratio((D["fixed"] - D["wrong"]).to_numpy(float), D["fixed"].to_numpy(float), D.snapshot.to_numpy(), c["seed"], c["n_boot"], c["alpha"])
    return {"logical_error": {k: float(D[k].sum() / D.shots.sum()) for k in ("fixed", "on", "wrong", "one_best", "best_per_device")}, "gains": g,
            "hindsight_base": {"one": BASES[b.index(D[b].sum().idxmin())], **{d: BASES[b.index(k)] for d, k in dev_best.items()}},
            "gain_by_block": [float(1 - D[f"on_b{j}"].sum() / D[f"fixed_b{j}"].sum()) for j in J],
            "share_of_chains_better": float((D["on"] < D["fixed"]).sum() / (D["on"] != D["fixed"]).sum())}


# ---------------------------------------------------------------- Ramsey: negative control and per-qubit comparators
def ramsey_time_shuffle(c, theta, sessions):
    """Block order shuffled within each session: nothing is left to track, so adaptive predictors must lose their lead."""
    from . import ramsey as Q
    f, w, b, out = Q.grid(c), c["sweeps_per_block"], c["bayes_memory"], {}
    for q in c["test_qubits"]:
        y = Q.blocks(q, w).astype(float)
        cal = y[:c["calibration_sessions"]]
        P = Q.table(np.array(theta[str(q)]), f)
        rng, r = np.random.default_rng(c["seed"]), {}
        z = y[sessions]
        s = np.stack([v[rng.permutation(len(v))] for v in z])
        for n, d in (("real_order", z), ("shuffled", s)):
            r[n] = {"fixed": float(Q.bits(d, Q.fixed(d, w, cal), w).mean()),
                    "bayes_memory": float(Q.bits(d, Q.bayes(d, w, f, P, b["drift"], b["jump"], b["memory"], b["half"])[0], w).mean())}
        out[f"qubit_{q}"] = r
    return out
