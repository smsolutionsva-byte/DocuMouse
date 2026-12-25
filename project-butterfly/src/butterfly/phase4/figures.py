"""Phase 4 figures, drawn from saved metrics only."""
from __future__ import annotations

import json

import matplotlib.pyplot as plt
import numpy as np

from ..phase2.figures import _handles
from ..reporting.figures import AQUA, AXIS, BLUE, INK2, ORANGE
from ..runinfo import ROOT

OUT = ROOT / "results" / "phase4"


def metrics(n, phase="phase4"):
    return json.loads((ROOT / "results" / phase / n / "metrics.json").read_text())


def fig_baseline():
    m, v = metrics("strong_baseline"), json.loads((ROOT / "results/phase3/verdicts.json").read_text())
    r1 = v["holm_family"]["R1_physics_vs_model_free"]
    p = m["pooled_like_R1"]
    f, a = plt.subplots(figsize=(8, 2.7))
    rows = [("Averaging or change-point detection\n(published in Phase 3)", r1["gain"], [r1["ci_low"], r1["ci_high"]], BLUE), (f"Hidden Markov model, {m['states']} states\n(added by the audit)", p["gain"], p["ci99"], ORANGE)]
    for i, (_, g, ci, c) in enumerate(rows):
        a.plot(100 * np.array(ci), [i, i], color=c)
        a.plot(100 * g, i, color=c, marker="o", markersize=7)
        a.annotate(f"{100 * g:.2f} %", (100 * g, i), xytext=(0, 9), textcoords="offset points", ha="center", color=INK2, fontsize=9)
    a.axvline(2, color=INK2, lw=1, ls="--", zorder=1)
    a.annotate("threshold set in advance", (2, 1.45), xytext=(4, 0), textcoords="offset points", color=INK2, fontsize=8.5)
    a.set_yticks(range(2), [r[0] for r in rows])
    a.set(xlim=(0, 3), ylim=(1.6, -.6), xlabel="Log loss removed by the physics-informed model (% of fixed calibration, 99 % CI)", title="Advantage over the best method without physics")
    a.grid(axis="y", visible=False)
    return f


def fig_design():
    from .design import gain_bits
    f, a = plt.subplots(figsize=(8, 4.2))
    t = np.geomspace(.3, 1e5, 200)
    for sd, c in ((.3, BLUE), (.1, ORANGE), (.03, AQUA)):
        y = np.array([gain_bits(sd, x) for x in t])
        a.plot(t, y, color=c)
        a.annotate(f"{sd} rad", (t[0], y[0]), xytext=(2, 6), textcoords="offset points", color=INK2, fontsize=9)
    q = [x for x in metrics("design")["simulation_check_synthetic"]]
    a.plot([x["correlation_shots"] for x in q], [x["bits"] for x in q], ls="", marker="o", markersize=7, color=INK2)
    a.axhline(1e-3, color=INK2, lw=1, ls="--", zorder=1)
    a.annotate("smallest effect of interest, 0.001 bit", (t[0], 1e-3), xytext=(2, 4), textcoords="offset points", color=INK2, fontsize=8.5)
    a.set(xscale="log", yscale="log", ylim=(5e-5, .12), xlabel="Correlation time of the phase noise (shots)", ylabel="Bits per shot beyond history", title="What a perfect sensor can add to the qubit's own past")
    _handles(f, [("Formula, by phase noise (RMS)", BLUE, "-"), ("Simulation (synthetic)", INK2, "")], loc="outside lower center")
    return f


def build(log=print):
    d = OUT / "figures"
    d.mkdir(parents=True, exist_ok=True)
    for n, g in (("p4_fig1_baseline", fig_baseline), ("p4_fig2_design", fig_design)):
        g().savefig(d / f"{n}.png")
        log(n)
