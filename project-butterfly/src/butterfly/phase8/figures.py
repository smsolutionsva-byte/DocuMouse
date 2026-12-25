"""Phase 8 figures, drawn from saved numbers only."""
from __future__ import annotations

import json

import matplotlib.pyplot as plt
import numpy as np

from ..phase2.figures import _handles
from ..reporting.figures import AQUA, BLUE, INK2, ORANGE
from .run import OUT


def g(n):
    return json.loads((OUT / f"{n}.json").read_text())


def fig_agreement():
    """The same qubits: inferred from neighbours without and with the joint-loss term, and co-witnessed."""
    f, axs = plt.subplots(1, 2, figsize=(9.6, 3.3), sharey=True)
    names = ["Phase 6/7 model: only\nexcitation allowed", "Joint loss of the clocks\nallowed too", "Qubit read and\nwatched directly"]
    for a, c in zip(axs, ("phoenix", "fez")):
        r = g(f"agreement_{c}")
        v = [(r["old"]["inferred"], r["old"]["se"]), (r["new"]["inferred"], r["new"]["se"]), (r["new"]["cowitness_same_weights"], None)]
        for i, ((x, e), col) in enumerate(zip(v, (ORANGE, BLUE, AQUA))):
            if e:
                a.plot([100 * (x - 2 * e), 100 * (x + 2 * e)], [i, i], color=col, lw=2.5)
            a.plot(100 * x, i, color=col, marker="o", markersize=10, ls="")
            a.annotate(f"{100 * x:.2f} %", (100 * x, i), xytext=(4, 11), textcoords="offset points", ha="left", color=INK2, fontsize=10)
        a.axvline(0, color=INK2, lw=1)
        a.set(ylim=(2.5, -.7), xlabel="Excited at the start (%), bar = 2 standard errors", title=f"ibm_{c}, {r['old']['n']} qubits")
        a.set_yticks(range(3), names)
        a.grid(axis="y", visible=False)
    return f


def fig_course():
    """Phoenix: the two channels against the wait, with the shape of the best excitation-only fit and of the joint-loss fit."""
    r = g("course_phoenix")
    m = {tuple(x["terms"]): x["value"] for x in g("mechanisms_phoenix")["fits"]}
    p, lam = m[("excited at start",)]["excited at start"][0], m[("joint loss ~ t",)]["joint loss ~ t"][0]
    r = [x for x in r if x["t_us"] < 100]
    t = np.array([x["t_us"] for x in r])
    f, axs = plt.subplots(1, 2, figsize=(9.6, 4.), sharey=True)
    for a, k, i, ti in zip(axs, ("difference", "sum"), (0, 1), ("Phase difference of two clocks", "Phase sum of two clocks")):
        y, e = np.array([x[k] for x in r]), np.array([x[k + "_se"] for x in r])
        a.errorbar(t, 100 * y, 100 * e, color=INK2, marker="o", markersize=7, ls="", lw=1.5)
        a.plot(t, [1e4 * p * x["per_percent"][i] for x in r], color=ORANGE, ls="--", lw=2)
        a.plot(t, 100 * lam * t * 1e-3, color=BLUE, lw=2)
        a.axhline(0, color=INK2, lw=.8)
        a.set(xlabel="Wait (µs)", title=ti)
    axs[0].set_ylabel("Extra correlation (% of the clocks' product)")
    _handles(f, [("Joint loss, one number for all pairs", BLUE, "-"), ("Hidden qubit excited, best fit", ORANGE, "--")], loc="outside lower center")
    return f


def fig_distance():
    """Joint loss per ms against the distance of the two clocks."""
    f, a = plt.subplots(figsize=(7.6, 4.4))
    for c, col, mk, off in (("fez", BLUE, "o", -.12), ("kingston", ORANGE, "s", 0), ("marrakesh", AQUA, "^", .12)):
        r = g("development_fez" if c == "fez" else f"confirm_{c}")
        q = [(1, r["near"]["rate"], r["near"]["ci"])] + [(2, r["two"]["rate"], r["two"]["ci"])] + [(o["distance"], o["rate"], o["ci"]) for o in r["others"]]
        x, y, ci = np.array([v[0] for v in q]) + off, np.array([v[1] for v in q]), np.array([v[2] for v in q])
        a.vlines(x, ci[:, 0], ci[:, 1], color=col, lw=2)
        a.plot(x, y, color=col, marker=mk, markersize=8, ls="", label=f"ibm_{c}" + (" (development)" if c == "fez" else " (rule fixed before)"))
    a.axhline(0, color=INK2, lw=1)
    a.set(xlabel="Steps between the two clocks on the chip (1 = coupled)", ylabel="Joint loss (events per ms)")
    a.legend(frameon=False)
    return f


def fig_growth():
    """EXPLORATORY: joint loss of coupled clocks and of clocks two steps apart against the wait."""
    f, axs = plt.subplots(1, 3, figsize=(9.6, 3.6), sharey=True)
    for a, c in zip(axs, ("fez", "kingston", "marrakesh")):
        r = g(f"growth_{c}")
        for d, col, mk in (("1", BLUE, "o"), ("2", ORANGE, "s")):
            q = r[d]
            t = np.array(q["waits_us"])
            a.errorbar(t, 100 * np.array(q["L"]), 100 * np.array(q["se"]), color=col, marker=mk, markersize=7, ls="", lw=1.5)
            x = np.array([1.5, t.max()])
            a.plot(x, 100 * (q["offset"] + q["slope"] * x * 1e-3), color=col, lw=1.8)
        a.set(xlabel="Wait (µs)", title=f"ibm_{c}")
    axs[0].set_ylabel("Joint loss (%)")
    _handles(f, [("Coupled clocks, known ZZ removed", BLUE, "-"), ("Clocks two steps apart", ORANGE, "-")], loc="outside lower center")
    return f


def fig_mains():
    """Run flat: spectrum of each chunk with the frequency computed from the circuit list alone."""
    from . import mains as M
    P, L = M.spectra("phoenix", "flat"), g("confirm_C1")["lines"]
    f, axs = plt.subplots(5, 1, figsize=(8.4, 6.2), sharex=True, sharey=True)
    for i, (a, p, q) in enumerate(zip(axs, P, L)):
        x = np.arange(len(p)) / M.NFFT
        w = x > .0125
        a.plot(x[w], p[w], color=BLUE, lw=1.3)
        a.plot(q["predicted"], -14, color=ORANGE, marker="^", markersize=9, ls="", clip_on=False)
        a.annotate(f"chunk {i + 1}", (.02, .72), xycoords="axes fraction", color=INK2, fontsize=10)
        a.set_yticks([0, 100])
        a.set_ylim(-28, 165)
    axs[-1].set_xlabel("Cycles per shot")
    axs[2].set_ylabel("Power above noise (standard deviations)")
    _handles(f, [("Measured", BLUE, "-"), ("Predicted before the data were opened (60 Hz)", ORANGE, "")], loc="outside lower center")
    f.legends[-1].legend_handles[1].set_marker("^") if f.legends else None
    return f


def fig_counterexamples():
    """SYNTHETIC: excitation reported for processes without any."""
    f, axs = plt.subplots(1, 2, figsize=(9.6, 3.6), sharey=True)
    names = ["Joint loss, 0.7 per ms", "ZZ of 1 kHz between the clocks", "Shared frequency noise, 1 kHz"]
    for a, k in zip(axs, ("phoenix-like", "fez-like")):
        r = [x for x in g("counterexamples")[k]["rows"] if x["process"].startswith("NO")]
        for i, x in enumerate(r):
            a.plot([100 * x["repaired"], 100 * x["all_waits"]], [i, i], color=INK2, lw=1)
            a.plot(100 * x["all_waits"], i, color=ORANGE, marker="o", markersize=10, ls="")
            a.plot(100 * x["repaired"], i, color=BLUE, marker="s", markersize=8, ls="")
        a.axvline(0, color=INK2, lw=1)
        a.set(ylim=(2.6, -.6), xlabel="Reported excitation (%); truth is 0", title=f"Synthetic, {k} (shifts {g('counterexamples')[k]['shifts'][0]:g} and {g('counterexamples')[k]['shifts'][1]:g} kHz)")
        a.set_yticks(range(3), names)
        a.grid(axis="y", visible=False)
    _handles(f, [("Only excitation allowed", ORANGE, "-"), ("Joint loss and shared noise allowed too", BLUE, "-")], loc="outside lower center")
    return f


def main():
    d = OUT / "figures"
    d.mkdir(parents=True, exist_ok=True)
    for n, x in (("agreement", fig_agreement), ("course", fig_course), ("distance", fig_distance), ("growth", fig_growth), ("mains", fig_mains), ("counterexamples", fig_counterexamples)):
        f = x()
        f.savefig(d / f"{n}.png", dpi=160, bbox_inches="tight")
        plt.close(f)
