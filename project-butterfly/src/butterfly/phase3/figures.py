"""Phase 3 figures, drawn from saved metrics only."""
from __future__ import annotations

import json

import matplotlib.pyplot as plt
import numpy as np

from ..phase2.figures import _handles
from ..reporting.figures import AQUA, AXIS, BLUE, DOT, INK2, ORANGE
from ..runinfo import ROOT

OUT = ROOT / "results" / "phase3"


def metrics(n):
    return json.loads((OUT / n / "metrics.json").read_text())


def fig_factor():
    m, d = metrics("interferometer_dev"), metrics("interferometer_2022")
    f, (a, b) = plt.subplots(1, 2, figsize=(9, 3.9), width_ratios=(1, 1.25))
    keys = [("rotation_tilt_factor", 1., "Rotation × tilt"), ("centrifugal_arm_m", m["derived"]["rigid_arm_m"], "Rotation² (lever arm)"),
            ("temperature_uK", m["all_runs_two_axes"]["temperature_uK"]["value"], "Contrast loss (temperature)")]
    for dy, fit, c in ((-.13, "all_runs_one_axis", ORANGE), (.13, "all_runs_two_axes", BLUE)):
        for i, (k, ref, _) in enumerate(keys):
            r = m[fit][k]
            a.plot(np.array(r["ci99"]) / ref, [i + dy] * 2, color=c)
            a.plot(r["value"] / ref, i + dy, color=c, marker="o", markersize=6)
    for x in (1, 2):
        a.axvline(x, color=AXIS, lw=1, zorder=0)
    a.set_yticks(range(3), [k[2] for k in keys])
    a.set(xlim=(.6, 2.6), ylim=(2.5, -.5), xlabel="Fitted size / derived size (99 % CI)", title="2023, mirror fixed to the apparatus")
    a.grid(axis="y", visible=False)
    x = np.linspace(0, .17, 100)
    from . import interferometer as I
    r = d["phase_curvature_ratio"]
    for T, c in ((.005, BLUE), (.007, ORANGE), (.010, AQUA)):
        q = [s for s in d["runs"] if s["T"] == T and s["contrast"] > 5 * s["contrast_se"]]
        k = I.mirror_only(T) * d["sign"]
        w, y = np.array([s["rate"] for s in q]), np.array([s["phase"] for s in q])
        y0 = np.mean(y - r["value"] * k * w ** 2)
        top = w.max() * 1.04
        g = x[x <= top]
        b.plot(1e3 * g, k * g ** 2, color=c, ls=(0, (4, 3)), lw=1.2)
        b.plot(1e3 * g, r["value"] * k * g ** 2, color=c)
        b.plot(1e3 * w, y - y0, color=c, ls="", **DOT)
        b.annotate(f"T = {1e3 * T:.0f} ms", (1e3 * top, r["value"] * k * top ** 2), xytext=(-4, 5), textcoords="offset points", color=INK2, fontsize=9, ha="right")
    b.set(xlabel="Mirror turning rate (mrad/s)", ylabel="Fringe phase (rad)", title="2022, apparatus at rest, mirror turned", ylim=(-.2, 3.9))
    _handles(f, [("One gyroscope axis (Phase 2)", ORANGE, ""), ("Both axes", BLUE, "")], loc="outside upper left")
    b.legend([plt.Line2D([], [], color=INK2), plt.Line2D([], [], color=INK2, ls=(0, (4, 3)), lw=1.2)], ["fitted, ratio 1.12", "derived, published arms"], loc="upper left")
    return f


NAMES = {"fixed": "Fixed calibration", "periodic": "Recalibrated every 9.4 s", "online": "Online average", "change_point": "Change-point detection",
         "bayes": "Physics-informed Bayes", "bayes_memory": "… with memory", "bayes_memory_guarded": "… guarded by experts"}


def fig_ramsey():
    m = metrics("ramsey_main")
    f, (a, b) = plt.subplots(1, 2, figsize=(9.2, 3.9), width_ratios=(1.15, 1))
    for dy, q, c in ((-.13, 2, BLUE), (.13, 4, ORANGE)):
        s = m[f"qubit_{q}"]["per_session"]
        for i, k in enumerate(NAMES):
            v = np.array(s[k])
            a.plot(np.quantile(v, [.05, .95]), [i + dy] * 2, color=c)
            a.plot(v.mean(), i + dy, color=c, marker="o", markersize=6)
    a.set_yticks(range(len(NAMES)), NAMES.values())
    a.invert_yaxis()
    a.grid(axis="y", visible=False)
    a.set(xlabel="Log loss, bits per outcome (mean; line: 5–95 % of sessions)", title="95 unseen sessions per qubit")
    z = np.load(OUT / "ramsey_main" / "q2_mode.npz")["mode"][40, :160]
    b.plot(np.arange(len(z)) * .188, z, color=BLUE, lw=.8, marker="o", markersize=2.5)
    b.set(xlabel="Time (s)", ylabel="Tracked frequency offset (kHz)", title="Qubit 2, 30 s of one session")
    _handles(f, [("Qubit 2", BLUE, ""), ("Qubit 4", ORANGE, "")], loc="outside upper left")
    return f


def fig_atoms():
    m = metrics("fringes_dev")["march_then_june_one_stream"]
    f, ax = plt.subplots(figsize=(8.4, 3.8))
    show = (("frozen", "Fixed March model", ORANGE), ("periodic", "Refitted every 240 shots", AQUA), ("bank_with_restart", "Physics bank with restart", BLUE))
    for k, _, c in show:
        y = 100 * np.array(m["rolling"][k])
        ax.plot(100 * np.arange(len(y)) + 50, np.maximum(y, -100), color=c, marker="o", markersize=4)
    ax.axhline(0, color=AXIS, lw=1)
    ax.axvline(3339, color=AXIS, lw=1, ls=(0, (4, 3)))
    ax.annotate("three months later\n(apparatus changed)", (3339, -60), xytext=(-7, 0), textcoords="offset points", color=INK2, fontsize=9, va="top", ha="right")
    ax.set(xlabel="Shot, in time order", ylabel="Squared error removed (%)", ylim=(-105, 100), title="Atom interferometer replayed without look-ahead (exploratory)")
    _handles(f, [(n, c, "-") for _, n, c in show])
    return f


def fig_decoding():
    m = metrics("google_decoding")
    E = dict(sorted(m["experiments"].items()))
    f, ax = plt.subplots(figsize=(8.4, 4.4))
    arms = (("published_correlated_matching", "Correlated matching (published)", INK2), ("published_belief_matching", "Belief matching (published)", ORANGE),
            ("belief_adaptive", "Belief matching, adaptive prior (ours)", BLUE), ("published_tensor_network_contraction", "Tensor network (published)", AQUA))
    lab = []
    for i, (n, e) in enumerate(E.items()):
        L = e["logical_error"]
        p = n.split("_")
        lab.append(f"distance {p[3][1]}, patch {p[-2]},{p[-1]}, {p[2][1]} basis")
        for j, (k, _, c) in enumerate(arms):
            ax.plot(100 * (L[k] / L["belief_prior"] - 1), i + .13 * (j - 1.5), color=c, ls="", **DOT)
    ax.axvline(0, color=AXIS, lw=1)
    ax.set_yticks(range(len(lab)), lab)
    ax.invert_yaxis()
    ax.set(xlabel="Change in logical errors relative to belief matching with the supplied prior (%)")
    f.legend([plt.Line2D([], [], color=c, ls="", **DOT) for _, _, c in arms], [n for _, n, _ in arms], loc="outside upper center", ncols=2)
    return f


FIGS = {"p3_fig1_coefficient": fig_factor, "p3_fig2_adaptive_qubits": fig_ramsey, "p3_fig3_atoms_stream": fig_atoms, "p3_fig4_decoding": fig_decoding}


def build(log=print):
    (OUT / "figures").mkdir(parents=True, exist_ok=True)
    for n, fn in FIGS.items():
        f = fn()
        f.savefig(OUT / "figures" / f"{n}.png")
        plt.close(f)
        log(n)
