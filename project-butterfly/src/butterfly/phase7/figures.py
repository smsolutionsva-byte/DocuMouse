"""Phase 7 figures, drawn from saved numbers only."""
from __future__ import annotations

import json

import matplotlib.pyplot as plt
import numpy as np

from ..phase2.figures import _handles
from ..reporting.figures import AQUA, BLUE, INK2, ORANGE
from .run import OUT, R6

CHIP = {"phoenix": "ibm_phoenix", "fez": "ibm_fez"}


def g(n):
    return json.loads((OUT / f"{n}.json").read_text())


def fig_precision():
    """Real shots: precision of the chip average against shots used."""
    f, axs = plt.subplots(1, 2, figsize=(9.6, 4.2), sharex=True)
    for a, c in zip(axs, CHIP):
        r = g(f"rescore_{c}")
        o = json.loads((R6.OUT / f"chip_{c}/metrics.json").read_text())["excitation_arm0"]["unread"]["se"]
        p = [r[f"best_{n}"] for n in (1, 2)] + [r["four"]] + [r[f"best_{n}"] for n in (8, 16, 38)] + [r["all"]]
        x = np.array([v["shots"] for v in p])
        a.plot(x, [100 * v["se"] for v in p], color=BLUE, marker="o", markersize=7)
        a.plot(x, 100 * o * np.sqrt(76000 / x), color=ORANGE, ls="--", lw=1.5)
        a.plot(76000, 100 * o, color=ORANGE, marker="o", markersize=8, ls="")
        a.set(xscale="log", yscale="log", xlabel="Shots used", title=CHIP[c] + (" (development)" if c == "phoenix" else " (rule fixed before)"))
        t = [.05, .1, .2, .5] if c == "phoenix" else [.1, .2, .5, 1, 2]
        a.set_yticks(t, [f"{v:g}" for v in t])
        a.minorticks_off()
    axs[0].set_ylabel("Standard error of the excitation (points)")
    _handles(f, [("Best circuits first, optimal weights", BLUE, "-"), ("Phase 6 method, scaled from its one real point", ORANGE, "--")], loc="outside lower center")
    return f


def fig_ladder():
    """Shots to find 1 % excitation of one hidden qubit: median over the never-read qubits."""
    f, axs = plt.subplots(1, 2, figsize=(9.6, 3.7), sharey=True)
    names = ["Phase 6 schedule and method", "Best wait and axis per reader\n(projected, not yet run)", "Limit for those readers", "Reading the qubit directly", "Counting limit (any method)"]
    for a, c in zip(axs, CHIP):
        r = g(f"projected_{c}")["0.01"]
        v = [r[k] for k in ("phase6", "tuned", "bound", "direct", "counting")]
        for i, (x, col) in enumerate(zip(v, (ORANGE, BLUE, INK2, AQUA, INK2))):
            a.plot(x, i, color=col, marker="o", markersize=9, ls="")
            s = f"{x:,.0f}" if x < 1e4 else f"{x / 1e3:,.0f} k" if x < 1e6 else f"{x / 1e6:.1f} M"
            a.annotate(s, (x, i), xytext=(9, 0), textcoords="offset points", va="center", color=INK2, fontsize=10)
        a.set(xscale="log", xlim=(100, 6e7), ylim=(4.6, -.6), xlabel="Shots (3 sigma, 90 % power)", title=CHIP[c])
        a.set_yticks(range(5), names)
        a.grid(axis="y", visible=False)
    return f


def fig_readers():
    """Strength predicted from one half of the shots against the other half."""
    f, axs = plt.subplots(1, 2, figsize=(9.6, 5.6))
    for a, c in zip(axs, CHIP):
        r = g(f"readers_direct_{c}")
        l = (.004, 30)
        a.plot(l, l, color=INK2, lw=1, ls="--")
        a.plot(r["predicted_strength"], r["measured_strength"], color=BLUE, marker="o", markersize=7, markeredgecolor="white", ls="")
        a.set(xscale="log", yscale="log", xlim=l, ylim=l, aspect="equal", xlabel="Predicted strength x (copy 0)", title=f"{CHIP[c]}, median ratio {r['median_ratio']:.2f}")
        a.set_xticks([.01, .1, 1, 10], ["0.01", "0.1", "1", "10"])
        a.set_yticks([.01, .1, 1, 10], ["0.01", "0.1", "1", "10"])
        a.minorticks_off()
    axs[0].set_ylabel("Measured strength x (copy 1)")
    return f


def fig_adaptive():
    f, axs = plt.subplots(1, 2, figsize=(9.6, 3.4), sharey=True)
    names = {"uniform": "All waits equally often", "fixed": "One wait, best for the prior", "adaptive": "Bayes chooses the next wait", "oracle": "Best wait known beforehand"}
    for a, d in zip(axs, (3, 4)):
        v = [x for x in g(f"adaptive_{d}")["rows"] if x["p"] == .01]
        for i, x in enumerate(v):
            a.errorbar(x["mean"] / 1000, i, xerr=1.96 * x["se"] / 1000, color=BLUE, marker="o", markersize=8, elinewidth=2)
            a.plot(x["median"] / 1000, i, color=ORANGE, marker="o", markersize=8, ls="")
        a.set_yticks(range(4), [names[x["policy"]] for x in v])
        a.set(ylim=(3.6, -.6), xlabel="Thousand shots until detection", title=f"{d} readers, 1 % excitation (simulated)")
        a.set_xlim(left=0)
        a.grid(axis="y", visible=False)
    _handles(f, [("Mean, 95 % interval", BLUE, "-"), ("Median", ORANGE, "")], loc="outside lower center")
    return f


def main():
    (OUT / "figures").mkdir(parents=True, exist_ok=True)
    for n, fn in {"precision": fig_precision, "ladder": fig_ladder, "readers": fig_readers, "adaptive": fig_adaptive}.items():
        f = fn()
        f.savefig(OUT / f"figures/{n}.png", dpi=170)
        plt.close(f)
        print("figure", n)
