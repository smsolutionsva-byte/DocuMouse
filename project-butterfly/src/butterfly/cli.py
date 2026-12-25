"""Command line entry point: `butterfly --help`."""
from __future__ import annotations

import argparse
import json
import sys
import time

import numpy as np

from .datasets.registry import REGISTRY
from .runinfo import ROOT, data_dir, dump_json, file_md5, run

T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:7.1f}s]", *a, flush=True)


def _ds(*names):
    return {n: {k: REGISTRY[n].get(k) for k in ("doi", "license", "md5", "authentic")} for n in names}


def cmd_data(a):
    if a.action == "list":
        for k, v in REGISTRY.items():
            print(f"\n{k}")
            print(json.dumps(v, indent=2))
    elif a.action == "fetch":
        from .datasets import fetch
        fetch.fetch_epfl(log=log)
        fetch.fetch_qrng(log=log)
    elif a.action == "verify":
        base, ok = data_dir() / "raw", True
        lock = json.loads((ROOT / "configs/checksums.json").read_text())
        for f, md5 in lock.items():
            good = (base / f).exists() and file_md5(base / f) == md5
            ok &= good
            print("ok " if good else "BAD", f)
        sys.exit(0 if ok else 1)
    elif a.action == "lock":
        base = data_dir() / "raw"
        dump_json({p.relative_to(base).as_posix(): file_md5(p) for p in sorted(base.rglob("*")) if p.is_file()},
                  ROOT / "configs/checksums.json")
    elif a.action == "ingest":
        from .datasets.epfl import ingest
        ingest(log)


def cmd_reproduce(a):
    from .experiments.reproduce import reproduce
    with run("reproduction", {}, _ds("epfl_kono2024"), "REPRODUCED PRIOR RESEARCH (real hardware data)") as r:
        r.metrics = reproduce()


def _env_data(a, cfg):
    from .experiments import env
    if a.synthetic:
        y, off = env.synthetic(cfg["n_seq"] if cfg["n_seq"] < 1000 else 600, seed=cfg["seed"], coupled=a.synthetic != "null")
        return y, off, "SYNTHETIC"
    from .datasets.epfl import load
    s, off = load()
    y = (s > 0).astype(np.uint8)
    if cfg["n_seq"] < len(off):  # smoke profile: evenly spaced sequences, chronological order kept
        ix = np.linspace(0, len(off) - 1, cfg["n_seq"]).astype(int)
        y, off = y[:, ix], off[ix]
    return y, off, "REAL HARDWARE DATA (EPFL run 751)"


def cmd_environmental(a):
    from .experiments import env, env_secondary as sec
    cfg = env.config(a.profile)
    if cfg["n_seq"] < 1000:
        cfg["gap"], cfg["block"] = 2, 3
    y, off, label = _env_data(a, cfg)
    name = "environmental" + (f"_synthetic_{a.synthetic}" if a.synthetic else "") + ("" if a.profile == "standard" else f"_{a.profile}")
    parts = a.part.split(",") if a.part != "all" else ["main", "light", "nc1", "nc3", "nc3b", "nc3c", "clock", "s1", "sessions", "exploratory"]
    if cfg["n_seq"] < 1000 and "s1" in parts:
        parts.remove("s1")  # S1 pairs raw traces with sequences 0-9, which a subsample does not keep in place
        log("s1 skipped: needs the full data set")
    if a.synthetic:
        parts = [p for p in parts if p in ("main", "light")]
    for part in parts:
        with run(f"{name}/{part}", cfg, _ds("epfl_kono2024") if not a.synthetic else {}, label) as r:
            if part == "main":
                m = env.run_tasks(y, off, cfg, cfg["seed"], log)
                r.metrics = {"split": m["split"], "tasks": m["results"], "primary": env.primary(m["losses"], cfg)}
                r.metrics["S2_history_beyond_telemetry"] = {
                    "A1": env.contrast(m["losses"], ["A1_q0", "A1_q1"], "telemetry", "combined", cfg),
                    "A2": env.contrast(m["losses"], ["A2_joint"], "telemetry", "combined", cfg)}
                r.metrics["telemetry_vs_history"] = {
                    "A1": env.contrast(m["losses"], ["A1_q0", "A1_q1"], "history", "telemetry", cfg),
                    "A2": env.contrast(m["losses"], ["A2_joint"], "history", "telemetry", cfg)}
                np.savez_compressed(r.dir / "per_sequence_losses.npz", **{
                    f"{t}|{k}": v for t, d in m["losses"].items() for k, v in d["per_seq"].items()})
            elif part == "light":
                r.metrics = sec.light(y, off, cfg, cfg["n_perm"])
            elif part == "nc1":
                r.metrics = sec.nc1_permuted(y, off, cfg, log)
            elif part == "nc3":
                r.metrics = sec.nc3_wrong_period(y, off, cfg, log)
            elif part == "nc3b":
                r.meta["label"] += " - POST HOC control"
                r.metrics = sec.nc3b_unrelated_sensor(y, off, cfg, log)
            elif part == "nc3c":
                r.meta["label"] += " - POST HOC diagnostic"
                r.metrics = sec.nc3c_wrong_period_telemetry_only(y, off, cfg, log)
            elif part == "clock":
                r.meta["label"] += " - POST HOC diagnostic"
                r.metrics = sec.clock_coherence(y, off, cfg)
            elif part == "s1":
                r.metrics = sec.s1_waveform(y, off, cfg)
            elif part == "sessions":
                r.metrics = {"NC4": sec.nc4_pulse_tube_off(cfg), "S4_other_session": sec.s4_other_session(y, off, cfg)}
            elif part == "exploratory":
                from .experiments import env_exploratory
                r.meta["label"] += " - EXPLORATORY, post hoc"
                r.metrics = env_exploratory.analyse(y, off, cfg)
        log(f"{name}/{part} done")


def cmd_corruption(a):
    from .experiments.run_corruption import run_all
    run_all(a.profile, a.part, log)


def cmd_qrng(a):
    from .experiments.qrng import analyse
    with run("qrng", {"seed": 7}, _ds("ibm_qrng_root2023"), "REAL HARDWARE BITS (no telemetry) + software PRNG controls") as r:
        r.metrics = analyse(log)


def cmd_phase2(a):
    from .phase2 import run as p2
    if a.part == "fetch":
        from .datasets import fetch
        fetch.fetch_phase2(log)
    elif a.part == "verify":
        lock = json.loads((ROOT / "configs/checksums_phase2.json").read_text())
        bad = [f for f, m in lock.items() if not (data_dir() / "raw" / f).exists() or file_md5(data_dir() / "raw" / f) != m]
        print("all files match" if not bad else f"BAD or missing: {bad}")
        sys.exit(bool(bad))
    elif a.part == "report":
        from .phase2 import figures
        figures.build(log)
    else:
        p2.run_parts(a.part, log)


def cmd_phase4(a):
    from .phase4 import run as p4
    if a.part == "fetch":
        p4.fetch(log)
    elif a.part == "report":
        from .phase4 import figures
        figures.build(log)
    else:
        p4.main(a.part.split(","))


def cmd_phase5(a):
    from .phase5 import run as p5
    if a.part == "report":
        from .phase5 import figures
        figures.main()
    else:
        p5.main(a.part.split(","))


def cmd_phase6(a):
    from .phase6 import run as p6
    if a.part == "report":
        from .phase6 import figures
        figures.main()
    elif a.part == "fetch":
        from .phase6 import fetch
        fetch.fetch()
    else:
        p6.main(a.part.split(","))


def cmd_phase7(a):
    from .phase7 import run as p7
    if a.part == "report":
        from .phase7 import figures
        figures.main()
    elif a.part == "fetch":
        from .phase7 import fetch
        fetch.fetch()
    else:
        p7.main(a.part.split(","))


def cmd_phase8(a):
    from .phase8 import run as p8
    if a.part == "report":
        from .phase8 import figures
        figures.main()
    elif a.part.startswith("fetch"):
        from .phase8 import fetch
        fetch.fetch("confirmation" if a.part.endswith("confirmation") else "development")
    else:
        p8.main(list(p8.PARTS) if a.part == "all" else a.part.split(","))


def cmd_phase3(a):
    from .phase3 import run as p3
    if a.part == "fetch":
        from .datasets import fetch
        fetch.fetch_phase3(log)
    elif a.part == "verify":
        lock = json.loads((ROOT / "configs/checksums_phase3.json").read_text())
        bad = [f for f, m in lock.items() if not (data_dir() / "raw" / f).exists() or file_md5(data_dir() / "raw" / f) != m]
        print("all files match" if not bad else f"BAD or missing: {bad}")
        sys.exit(bool(bad))
    elif a.part == "report":
        from .phase3 import figures
        figures.build(log)
    else:
        for part in p3.PARTS if a.part == "all" else [x for x in a.part.split(",") if x != "verdicts"]:
            p3.execute(part, log)
        if a.part == "all" or "verdicts" in a.part:
            p3.verdicts()


def cmd_report(a):
    from .reporting import figures, tables
    figures.build(log)
    tables.build(log)


def cmd_check(a):
    """Re-run the seeded smoke profile twice and compare metrics bit for bit."""
    from .experiments import env
    cfg = env.config("smoke") | {"gap": 2, "block": 3}
    y, off = env.synthetic(60, 2500, seed=1)
    a_, b_ = (json.dumps(env.primary(env.run_tasks(y, off, cfg | {"train_stride": 1}, 0, lambda *_: None)["losses"], cfg),
                         default=float) for _ in range(2))
    print("deterministic" if a_ == b_ else "NOT deterministic")
    sys.exit(0 if a_ == b_ else 1)


def main(argv=None):
    p = argparse.ArgumentParser(prog="butterfly", description=__doc__)
    s = p.add_subparsers(required=True)
    q = s.add_parser("data", help="inspect, download, verify and ingest datasets")
    q.add_argument("action", choices=["list", "fetch", "verify", "ingest", "lock"])
    q.set_defaults(f=cmd_data)
    s.add_parser("reproduce", help="reproduce published EPFL numbers").set_defaults(f=cmd_reproduce)
    q = s.add_parser("environmental", help="Experiment A: baselines, telemetry models, controls")
    q.add_argument("--profile", default="standard", choices=["smoke", "standard", "extended"])
    q.add_argument("--part", default="all", help="comma list of main,light,nc1,nc3,nc3b,nc3c,clock,s1,sessions,exploratory")
    q.add_argument("--synthetic", choices=["coupled", "null"], help="use labelled synthetic data instead")
    q.set_defaults(f=cmd_environmental)
    q = s.add_parser("corruption", help="Experiment B: synthetic noise laboratory")
    q.add_argument("--profile", default="standard", choices=["smoke", "standard", "extended"])
    q.add_argument("--part", default="all", help="comma list of b1,b2,b3,codes,bridge")
    q.set_defaults(f=cmd_corruption)
    s.add_parser("qrng", help="S7: history-only predictability of IBM QRNG bits").set_defaults(f=cmd_qrng)
    q = s.add_parser("phase2", help="Phase 2: superposition telemetry, early warning, two-qubit residual, unknown noise")
    q.add_argument("part", help="fetch, verify, report, all, verdicts, or a comma list of parts (see phase2/run.py)")
    q.set_defaults(f=cmd_phase2)
    q = s.add_parser("phase3", help="Phase 3: rotation-phase derivation, adaptive prediction, decoding baselines, audit")
    q.add_argument("part", help="fetch, verify, report, all, verdicts, or a comma list of parts (see phase3/run.py)")
    q.set_defaults(f=cmd_phase3)
    q = s.add_parser("phase4", help="Phase 4: independent audit and the design of a decisive experiment")
    q.add_argument("part", help="fetch, report, all, or a comma list of parts (see phase4/run.py)")
    q.set_defaults(f=cmd_phase4)
    q = s.add_parser("phase6", help="Phase 6: trying to break the hidden-qubit explanation")
    q.add_argument("part", help="comma-separated parts, see src/butterfly/phase6/run.py, or fetch, or report")
    q.set_defaults(f=cmd_phase6)
    q = s.add_parser("phase7", help="Phase 7: how few measurements reveal a hidden qubit?")
    q.add_argument("part", help="comma-separated parts, see src/butterfly/phase7/run.py, or fetch, or report")
    q.set_defaults(f=cmd_phase7)
    q = s.add_parser("phase8", help="Phase 8: what does the estimator actually measure?")
    q.add_argument("part", help="comma-separated parts, see src/butterfly/phase8/run.py, or all, fetch, fetch_confirmation, report")
    q.set_defaults(f=cmd_phase8)
    q = s.add_parser("phase5", help="Phase 5: what could any sensor have told us?")
    q.add_argument("part", help="report, or a comma list of calibrate, synthetic, develop, test, common, leftover, posthoc, replicate, pairs_explore, pairs_frozen, neighbour_synthetic, neighbour_explore, neighbour_frozen, neighbour_pooled, neighbour_checks, neighbour_sign")
    q.set_defaults(f=cmd_phase5)
    s.add_parser("report", help="rebuild figures and tables from saved metrics").set_defaults(f=cmd_report)
    s.add_parser("check", help="determinism check on synthetic data").set_defaults(f=cmd_check)
    a = p.parse_args(argv)
    a.f(a)


if __name__ == "__main__":
    main()
