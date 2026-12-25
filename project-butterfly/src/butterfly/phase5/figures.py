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


def fig_shared():
    d = m("common")
    f, a = plt.subplots(figsize=(8, 2.9))
    for i, (k, v) in enumerate(d.items()):
        for dy, key, c in ((-.12, "share", BLUE), (.12, "share_control_next_sweep", ORANGE)):
            e = v[key]
            a.plot([100 * e["low95"], 100 * e["high95"]], [i + dy] * 2, color=c)
            a.plot(100 * e["estimate"], i + dy, color=c, **DOT)
    a.axvline(0, color=INK2, lw=1, zorder=1)
    a.set_yticks(range(len(d)), [f"Qubits {k.replace('-', ' and ')}" for k in d])
    a.set(ylim=(len(d) - .5, -.5), xlabel="Share of the dephasing that both qubits feel together (%, 95 % CI)", title="No sign of a disturbance common to the whole chip")
    a.grid(axis="y", visible=False)
    _handles(f, [("Same shot", BLUE, ""), ("Next sweep (control)", ORANGE, "")], loc="outside lower center")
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
    for n, g in (("p5_fig1_budget", fig_budget), ("p5_fig2_shared", fig_shared), ("p5_fig3_worlds", fig_worlds)):
        g().savefig(d / f"{n}.png")
        log(n)
