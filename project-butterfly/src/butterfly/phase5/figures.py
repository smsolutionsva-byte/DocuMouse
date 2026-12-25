"""Phase 5 figures, drawn from saved metrics only."""
from __future__ import annotations

import json

import matplotlib.pyplot as plt
import numpy as np

from ..phase2.figures import _handles
from ..reporting.figures import AQUA, BLUE, INK2, ORANGE
from ..runinfo import ROOT

OUT = ROOT / "results/phase5"
DOT = dict(ls="", marker="o", markersize=7)


def m(n):
    return json.loads((OUT / n / "metrics.json").read_text())


def fig_budget():
    """Bits per shot that remain, for ever better-informed observers."""
    q = {0: m("develop"), 2: m("test")["2"], 4: m("test")["4"]}
    f, a = plt.subplots(figsize=(8, 4.4))
    rows = [("Phase 3 tracker, every 19 ms", lambda d: d["loss"]["phase3"]["estimate"]), ("Shot-by-shot tracker", lambda d: d["loss"]["causal"]["estimate"]),
            ("Limit for any sensor of\nslow disturbances", lambda d: d["loss"]["causal"]["estimate"] * (1 - d["slow_sensor_ceiling"]["high95"])),
            ("Every phase kick known\n(model)", lambda d: d["known_kicks"]), ("Limit for any sensor at all,\nif quantum mechanics holds", lambda d: d["coherence_floor"]["estimate"])]
    for (k, d), c in zip(q.items(), (BLUE, ORANGE, AQUA)):
        a.plot([r[1](d) for r in rows], range(len(rows)), color=c, marker="o", markersize=7)
    a.set_yticks(range(len(rows)), [r[0] for r in rows])
    a.set(ylim=(len(rows) - .6, -.4), xlim=(0, 1), xlabel="Surprise left in each outcome (bits; a fair coin has 1)", title="What better information could still remove")
    a.grid(axis="y", visible=False)
    _handles(f, [(f"Qubit {k}", c, "-") for k, c in zip(q, (BLUE, ORANGE, AQUA))], loc="outside lower center")
    return f


def fig_map():
    """How well every pair of frequency shifts explains the link between qubits 0 and 2."""
    d = m("neighbour_pooled")["0-2"]
    g, R = np.array(d["grid"]), np.array(d["map"])
    pub = m("neighbour_pooled")["published_shift_kHz"]
    f, a = plt.subplots(figsize=(6.6, 5.6))
    k = (g >= 0) & (g <= 120)
    h = a.pcolormesh(g[k], g[k], R[np.ix_(k, k)].T, cmap="Blues", shading="nearest", vmin=3000, rasterized=True)
    a.plot(*pub, ls="", marker="+", markersize=17, markeredgewidth=2.4, color=ORANGE)
    a.annotate("Size predicted from IBM's\npublished chip data", pub, xytext=(62, 22), textcoords="data", color=INK2, fontsize=9.5, ha="left", bbox=dict(boxstyle="round,pad=.35", fc="white", ec="none"), arrowprops=dict(arrowstyle="-", color=INK2, lw=1))
    a.set(xlabel="Size of the shift of qubit 0 when the hidden qubit is excited (kHz)", ylabel="Size of the shift of qubit 2 (kHz)", title="Where the data put the hidden qubit (sizes of the shifts)")
    a.grid(visible=False)
    f.colorbar(h, ax=a, label="Evidence explained (chi-square)")
    return f


def fig_curve():
    d = m("neighbour_pooled")["0-2"]
    f, axs = plt.subplots(1, 3, figsize=(9.6, 3.4), sharey=True)
    t = np.arange(33) * 64 / 30
    for a, i, n in zip(axs, (0, 1, 2), ("Signal × signal", "Slope × slope", "Slope of 0 × signal of 2")):
        a.axhline(0, color=INK2, lw=1, zorder=1)
        a.plot(t, 100 * np.array(d["model_curve"][i]), color=ORANGE)
        x, y, e = ([r["idle_us"] for r in d["data_curve"]], *(np.array([r[k][i] for r in d["data_curve"]]) * 100 for k in ("strength", "se")))
        a.errorbar(x, y, yerr=e, color=BLUE, ls="", marker="o", markersize=5, elinewidth=1.2)
        a.set(xlabel="Waiting time in the shot (µs)", title=n)
    axs[0].set_ylabel("Strength of the link (%)")
    _handles(f, [("Data, ±1 standard error", BLUE, ""), ("Hidden qubit, published sizes, sign from the data", ORANGE, "-")], loc="outside lower center")
    return f


def fig_worlds():
    d = m("synthetic")["worlds"]
    n = {"telegraph": "Frequency jumps", "unmodelled slow": "Unmodelled slow disturbance", "fast": "New hidden value each shot",
         "deterministic, pseudorandom": "Predetermined, pseudorandom", "deterministic, chaotic": "Predetermined, chaotic"}
    f, a = plt.subplots(figsize=(8, 3.3))
    for i, k in enumerate(n):
        a.plot(d[k]["bound"], i, color=BLUE, **DOT)
        a.plot(d[k]["truth"], i, color=ORANGE, **DOT)
    a.set_yticks(range(len(n)), list(n.values()))
    a.set(ylim=(len(n) - .5, -.5), xlim=(-.03, 1), xlabel="Bits per shot left for someone who knows the hidden variable", title="Where the two-shot bound works and where it is blind (synthetic)")
    a.grid(axis="y", visible=False)
    _handles(f, [("Two-shot lower bound", BLUE, ""), ("Truth", ORANGE, "")], loc="outside lower center")
    return f


def main(log=print):
    d = OUT / "figures"
    d.mkdir(parents=True, exist_ok=True)
    for n, g in (("p5_fig1_budget", fig_budget), ("p5_fig2_map", fig_map), ("p5_fig3_curve", fig_curve), ("p5_fig4_worlds", fig_worlds)):
        g().savefig(d / f"{n}.png")
        log(n)
