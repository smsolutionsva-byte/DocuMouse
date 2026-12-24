"""Runs every part of Experiment B and stores raw metrics."""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor

import numpy as np
import yaml
from scipy.stats import norm

from ..datasets import epfl
from ..datasets.registry import REGISTRY
from ..noise.processes import PROCESSES
from ..runinfo import ROOT, run
from ..statistics.inference import holm, wilson
from . import corruption as C


def _b1(a):
    return C.b1_predict(*a)


def b1(cfg, prof, log):
    jobs = [(p, k, prof["b1_n"], [cfg["seed"], i, j, r]) for i, p in enumerate(cfg["grid"]) for j, k in enumerate(PROCESSES)
            for r in range(prof["b1_reps"])]
    with ProcessPoolExecutor() as ex:
        raw = list(ex.map(_b1, jobs, chunksize=4))
    rows = []
    for i in range(0, len(raw), prof["b1_reps"]):
        g = raw[i:i + prof["b1_reps"]]
        row = {k: (float(np.mean([x[k] for x in g])) if isinstance(g[0][k], float) else g[0][k]) for k in g[0]}
        row["p"], row["process"] = g[0]["p"], g[0]["process"]
        row["advantage_se"] = float(np.sqrt(np.sum([x["advantage_se"] ** 2 for x in g])) / len(g))
        z = row["learned_minus_oracle_advantage"] / row["advantage_se"] if row["advantage_se"] > 1e-12 else 0.0
        row["p_learned_beats_oracle"] = float(norm.sf(z))
        rows.append(row)
    rej, adj = holm([r["p_learned_beats_oracle"] for r in rows], cfg["alpha"])
    iid = [r["constant"] - r["learned"] for r in rows if r["process"] == "iid"]
    mem = {k: max(r["constant"] - r["learned"] for r in rows if r["process"] == k) for k in PROCESSES if k != "iid"}
    return {"rows": rows, "B1a_iid_max_gain_bits": max(iid), "B1a_memory_max_gain_bits": mem,
            "B1b_violations": int(rej.sum()), "B1b_min_adjusted_p": float(adj.min())}


def _mc(a):
    return C.b2_monte_carlo(*a)


def b2(cfg, prof, log):
    kinds = ("iid", "spatial", "streaky", "gilbert_elliott")
    rows = [C.b2_exact(p, k, c) for p in cfg["grid"] for k in kinds for c in C.CODES if not (c == "uncoded" and k != "iid")]
    with ProcessPoolExecutor() as ex:
        mc = list(ex.map(_mc, [(r["p"], r["process"], r["code"], prof["mc_blocks"], [cfg["seed"], 9, i])
                               for i, r in enumerate(rows)], chunksize=4))
    n, bad = prof["mc_blocks"], 0
    z = norm.isf(0.0005 / len(rows))
    for r, (acc, ber) in zip(rows, mc):
        r["mc_accuracy"], r["mc_ber"] = acc, ber
        se = np.sqrt(max(r["acc_memory_aware"] * (1 - r["acc_memory_aware"]), 1 / n) / n)
        r["mc_z"] = float((acc - r["acc_memory_aware"]) / se)
        bad += abs(r["mc_z"]) > z
        # Fano-type check: accuracy a implies at least 1 - h(a) bits
        r["bound_ok"] = bool(1 - C.h2(max(r["acc_memory_aware"], .5)) <= r["mi_bits"] + 1e-9 and
                             r["mi_bits"] <= r["block_noise_capacity_bits"] + 1e-9)
    spread = {}
    for c in ("repetition5", "spread5"):
        for p in (.05, .1, .2, .35, .5):
            v = {r["process"]: r["mi_bits"] for r in rows if r["code"] == c and r["p"] == p}
            spread[f"{c}@{p}"] = v | {"range": max(v.values()) - min(v.values())}
    return {"rows": rows, "B2a_mi_by_process": spread, "B2b_mc_mismatches": int(bad),
            "B2b_bound_violations": sum(not r["bound_ok"] for r in rows)}


def b3(cfg, prof, log):
    from ..quantum import aer_lab as A
    rows = A.sweep(cfg["grid"])
    return {"rows": rows, "max_aer_vs_kraus": max(r["aer_vs_kraus_maxdiff"] for r in rows), "builtin_checks": A.builtin_checks(),
            "correlated_dephasing": A.correlated_dephasing(cfg["grid"])}


def _paired(f, alpha_z=2.5758):
    """f: (2, shots) failure masks [static, informed] -> paired relative reduction with a 99 % CI."""
    a, b = f.mean(1)
    d = f[0].astype(float) - f[1]
    se = d.std(ddof=1) / np.sqrt(d.size)
    return {"ler_static": float(a), "ler_informed": float(b), "shots": int(d.size), "relative_reduction": float(d.mean() / a) if a else 0.,
            "ci": [float((d.mean() + s * alpha_z * se) / a) if a else 0. for s in (-1, 1)]}


def codes(cfg, prof, log):
    from ..quantum import stim_lab as S
    rep = []
    for i, p in enumerate(cfg["grid"]):
        r = S.repetition_capacity(5, p, prof["stim_shots"], cfg["seed"] + i)
        f = C.binomial_failure(5, p)
        rep.append({"p": p, **r, "analytic_naive": f, "analytic_bias_aware": min(f, 1 - f), "ci99_naive": wilson(r["naive"] * prof["stim_shots"], prof["stim_shots"])})
    sl, slow = cfg["slow_noise"], []
    for d in sl["distances"]:
        for j, p in enumerate(sl["idle_p"]):
            mk = lambda q: S.surface_memory(d, 3 * d, (q / 3,) * 3, sl["gate_p"])  # noqa: E731
            mean, lo, hi = mk(p), mk(p * (1 - sl["contrast"])), mk(p * (1 + sl["contrast"]))
            m, mlo, mhi = S.matcher(mean), S.matcher(lo), S.matcher(hi)
            n, sd = prof["stim_shots"], cfg["seed"] + 100 * d + 10 * j
            const = S.failures(mean, [m], n, sd)[0].mean()
            f = np.concatenate([S.failures(lo, [m, mlo], n // 2, sd + 1), S.failures(hi, [m, mhi], n // 2, sd + 2)], 1)
            pr = _paired(f)
            slow.append({"distance": d, "mean_idle_p": p, "ler_constant_noise": float(const), "constant_ci": wilson(const * n, n),
                         "fluctuating_ci": wilson(f[0].sum(), n), "penalty_ratio": pr["ler_static"] / const if const else None, **pr})
        log(f"slow noise d={d} done")
    return {"repetition": rep, "B2c_slow_noise": slow}


def measured_rates():
    """Phase-resolved Q0 transition rates (1/s) saved by the EPFL authors: arrays of nominal values."""
    objs = epfl.load_pickles(epfl.raw_dir() / "Fig4FigS6FigS7" / "rates")
    return np.asarray(objs[0], float), objs


def _bridge(a):
    from ..quantum import stim_lab as S
    d, k, gam, mean_g, cfg, shots = a
    t = cfg["cycle_us"] * 1e-6
    mk = lambda g: S.surface_memory(d, cfg["rounds_per_d"] * d, S.pauli_twirl_relaxation(g, t), cfg["gate_p"])  # noqa: E731
    true, avg = mk(gam), mk(mean_g)
    return S.failures(true, [S.matcher(avg), S.matcher(true)], shots, 7_000_000 + 1000 * d + k)


def bridge(cfg, prof, log):
    from .bridge import relaxation_by_phase
    b = cfg["bridge"]
    ph, gam, info = relaxation_by_phase(b["phases"])
    out = {"phase": ph.tolist(), "gamma_total_per_s": gam.tolist(), "source": info, "distances": {}}
    with ProcessPoolExecutor() as ex:
        for d in b["distances"]:
            res = list(ex.map(_bridge, [(d, k, g, float(gam.mean()), b, prof["bridge_shots"]) for k, g in enumerate(gam)]))
            by = [_paired(f) for f in res]
            allr = _paired(np.concatenate(res, 1))
            quiet = np.argsort(gam)[: len(gam) // 2]
            allr["ler_quiet_half_only"] = float(np.mean([by[i]["ler_static"] for i in quiet]))
            allr["ler_worst_phase"] = max(x["ler_static"] for x in by)
            allr["ler_best_phase"] = min(x["ler_static"] for x in by)
            allr["meaningful"] = bool(allr["relative_reduction"] >= b["mme"] and allr["ci"][0] > 0)
            out["distances"][str(d)] = {"pooled": allr, "by_phase": by}
            log(f"bridge d={d}: {allr}")
    return out


PARTS = {"b1": b1, "b2": b2, "b3": b3, "codes": codes, "bridge": bridge}


def run_all(profile, part, log):
    c = yaml.safe_load((ROOT / "configs/corruption.yaml").read_text())
    prof = c["profiles"][profile]
    for name in (PARTS if part == "all" else part.split(",")):
        hybrid = name == "bridge"
        ds = {"epfl_kono2024": {k: REGISTRY["epfl_kono2024"][k] for k in ("doi", "license", "md5")}} if hybrid else {}
        lab = "HYBRID: simulated code driven by measured rates" if hybrid else "SYNTHETIC SIMULATION"
        with run(f"corruption{'' if profile == 'standard' else '_' + profile}/{name}", {**c, "profile": profile}, ds, lab) as r:
            r.metrics = PARTS[name](c, prof, log)
        log(f"corruption/{name} done")
