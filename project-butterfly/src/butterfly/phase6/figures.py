"""Phase 6 figures, drawn from saved metrics only."""
from __future__ import annotations

import json

import matplotlib.pyplot as plt
import numpy as np

from ..phase2.figures import _handles
from ..reporting.figures import BLUE, INK2, ORANGE
from ..runinfo import ROOT

OUT = ROOT / "results/phase6"
CHIP = {"phoenix": "ibm_phoenix (development)", "fez": "ibm_fez (sealed until the rule was set)"}


def m(n):
    return json.loads((OUT / n / "metrics.json").read_text())


def fig_direction():
    """Edges: inferred from correlations between read qubits against a separate run with a prepared neighbour."""
    d, f = m("direct_check"), plt.figure(figsize=(9.6, 4.8))
    axs = f.subplots(1, 2)
    for a, c, lim in zip(axs, ("phoenix", "fez"), ((-8, 20), (-8, 20))):
        v = np.array(d[c]["same_edges"]["values"])
        a.axhline(0, color=INK2, lw=.8, zorder=1)
        a.axvline(0, color=INK2, lw=.8, zorder=1)
        a.plot(lim, lim, color=INK2, lw=1, ls="--", zorder=1)
        a.plot(v[:, 0], v[:, 1], color=BLUE, ls="", marker="o", markersize=8, markeredgecolor="white")
        a.set(xlim=lim, ylim=lim, aspect="equal", xlabel="Shift with the neighbour prepared by hand (kHz)", title=CHIP[c])
        if c == "fez":
            k = v[:, 0].argmin()
            a.annotate("The one coupling with\nthe opposite sign", v[k], xytext=(-1.2, -6.9), color=INK2, fontsize=9.5, arrowprops=dict(arrowstyle="-", color=INK2, lw=1))
    axs[0].set_ylabel("Shift inferred, neighbour never read (kHz)")
    return f


def fig_excitation():
    """Average excitation of qubits that were prepared in 0 and never read."""
    f, axs = plt.subplots(1, 2, figsize=(9.6, 3.6), sharey=True)
    for a, c in zip(axs, ("phoenix", "fez")):
        e = m(f"chip_{c}")["excitation_arm0"]
        rows = [("Neighbours of the\nsame unread qubit", e["unread"], BLUE)] + [(f"Scrambled partners {k + 1}", r, ORANGE) for k, r in enumerate(e["scrambled"])]
        a.axvline(0, color=INK2, lw=.8)
        for i, (_, r, col) in enumerate(rows):
            a.errorbar(100 * r["excited"], i, xerr=196 * r["se"], color=col, marker="o", markersize=7, elinewidth=2)
        a.set_yticks(range(len(rows)), [r[0] for r in rows])
        a.set(ylim=(len(rows) - .5, -.5), xlim=(-.8, 3.4), xlabel="Inferred excitation (%), 95 % interval", title=CHIP[c])
        a.grid(axis="y", visible=False)
    return f


def fig_reset():
    """Lima: could something that nobody resets do the same?"""
    f, axs = plt.subplots(1, 2, figsize=(9.6, 4), sharex=True)
    for a, n, t in zip(axs, ("lima_seen", "lima_window4"), ("Windows 1-3 (seen before)", "Window 4 (untouched before)")):
        d = m(n)["reset"]["by_lifetime"]
        x = [float(k) for k in d]
        for k, c in (("free", BLUE), ("never reset", ORANGE)):
            a.plot(x, [v[k] for v in d.values()], color=c, marker="o", markersize=5)
        a.axvline(83, color=INK2, lw=1, ls=":")
        a.annotate("T1 of qubit 1", (83, a.get_ylim()[0]), xytext=(4, 6), textcoords="offset points", color=INK2, fontsize=9)
        a.set(xscale="log", xlabel="Lifetime of the hidden object (µs)", title=t)
    axs[0].set_ylabel("Evidence explained (chi-square)")
    _handles(f, [("Free excitation at the start of a shot (allows a reset)", BLUE, "-"), ("Never reset", ORANGE, "-")], loc="outside lower center")
    return f


def fig_bit():
    d = m("hidden_bit")["bins_forecast_truth_n"]
    f, a = plt.subplots(figsize=(5.4, 4.8))
    x = np.array(d)
    a.plot([0, 1], [0, 1], color=INK2, lw=1, ls="--")
    a.plot(x[:, 0], x[:, 1], color=BLUE, marker="o", markersize=7)
    a.set(xlabel="Forecast: qubit 86 is excited", ylabel="Share of shots in which it was", title="A bit the method never saw (82,944 shots)", xlim=(0, 1), ylim=(0, 1))
    return f


def main(log=print):
    d = OUT / "figures"
    d.mkdir(parents=True, exist_ok=True)
    for n, g in (("p6_fig1_hidden_bit", fig_bit), ("p6_fig2_direction", fig_direction), ("p6_fig3_excitation", fig_excitation), ("p6_fig4_reset", fig_reset)):
        g().savefig(d / f"{n}.png")
        log(n)
