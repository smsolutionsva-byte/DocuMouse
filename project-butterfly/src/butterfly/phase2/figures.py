"""Phase 2 figures and tables, drawn from saved metrics only."""
from __future__ import annotations

import json

import matplotlib.pyplot as plt
import numpy as np

from ..reporting.figures import AQUA, AXIS, BLUE, DOT, INK, INK2, ORANGE, _ref
from ..runinfo import ROOT

OUT = ROOT / "results" / "phase2"


def metrics(n):
    return json.loads((OUT / n / "metrics.json").read_text())


def _bar(ax, y, r, c, k=100):
    ax.plot([k * r["ci_low"], k * r["ci_high"]], [y, y], color=c)
    ax.plot(k * r["gain"], y, color=c, marker="o", markersize=6)


def _handles(f, items, **kw):
    f.legend([plt.Line2D([], [], color=c, ls=ls, **(DOT if ls == "" else {})) for _, c, ls in items], [n for n, _, _ in items],
             **({"loc": "outside upper center", "ncols": len(items)} | kw))


def fig_atoms():
    m, fu, ct = metrics("atoms_main"), metrics("atoms_followup")["gain_against"], metrics("atoms_controls")
    h, p = fu["history"], fu["previous_shot_sensor"]
    rows = [("H1  during the interferometer", m["primary"]["H1_nowcast"], h["H1_nowcast"], p["H1_nowcast"]),
            ("H2  100 ms before release", m["primary"]["H2_early_warning"], h["H2_early_warning"], p["H2_early_warning"]),
            ("H3  unseen conditions, pooled", m["primary"]["H3_unseen_conditions"], h["H3_unseen_conditions"], p["H3_unseen_conditions"]),
            ("      twice the rotation", m["rigid_run34_vs_run16"]["1"], h["H3_double_rotation_only"], p["H3_double_rotation_only"]),
            ("      three months later", m["by_group"]["nowcast"]["pointing/new"], h["H3_three_months_later_only"], p["H3_three_months_later_only"]),
            ("Control: another run's sensor", ct["wrong_run_sensor"]["pooled"], None, None),
            ("Control: apparatus at rest", ct["apparatus_at_rest"]["gain"], h["apparatus_at_rest"], p["apparatus_at_rest"])]
    f, ax = plt.subplots(figsize=(7.6, 4.8))
    for i, (_, *r) in enumerate(rows):
        for d, x, c in zip((-.22, 0, .22), r, (BLUE, ORANGE, AQUA)):
            if x:
                _bar(ax, i + d, x, c)
    ax.axvline(0, color=AXIS, lw=1)
    _ref(ax, 5, "smallest meaningful effect, 5 %")
    ax.set_yticks(range(len(rows)), [r[0] for r in rows], ha="left")
    ax.tick_params(axis="y", pad=165, length=0)
    ax.invert_yaxis()
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Extra squared error removed by motion sensors, % of a constant forecast (99 % CI)")
    _handles(f, [("Preregistered sham", BLUE, ""), ("Raw-sensor sham (post hoc)", ORANGE, ""), ("Previous shot's sensor (post hoc)", AQUA, "")], loc="outside lower center")
    return f


def fig_lead():
    m, fu = metrics("atoms_main")["lead_curve"], metrics("atoms_followup")["published_form"]
    f, axs = plt.subplots(1, 2, figsize=(8, 3.6), sharey=True)
    L = [int(k) for k in m]
    for ax, fam, n in zip(axs, ("rigid", "pointing"), ("Mirror fixed to the apparatus", "Mirror counter-rotated")):
        s = [m[str(l)]["skill"][f"{fam}/test"] for l in L]
        ax.plot(L, [100 * v["both"] for v in s], color=BLUE, **DOT)
        ax.plot(L, [100 * v["history"] for v in s], color=ORANGE, **DOT)
        ax.plot(L, [100 * fu[fam]["skill"]["test"][str(l)] for l in L], color=AQUA, **DOT)
        ax.axhline(0, color=AXIS, lw=1)
        ax.set(title=n, xlabel="Last sensor reading, ms before release", ylim=(-20, 100))
        ax.invert_xaxis()
    axs[0].set_ylabel("Squared error removed (%)")
    axs[1].annotate("form off scale at\n400 and 800 ms", (600, -16), color=INK2, fontsize=8, ha="center", va="bottom")
    _handles(f, [("Sensors + history", BLUE, ""), ("History only", ORANGE, ""), ("Published phase form, fitted (post hoc)", AQUA, "")])
    return f


def fig_transfer():
    a, fu = metrics("atoms_main")["skill"]["nowcast"], metrics("atoms_followup")
    j, pf = fu["june_trained_on_june"]["skill"], fu["published_form"]["pointing"]["skill"]
    rows = [("Trained in March,\ntested in March", a["pointing/test"]["both"], a["pointing/test"]["history"], pf["test"]["nowcast"]),
            ("Trained in March,\ntested in June", a["pointing/new"]["both"], a["pointing/new"]["history"], pf["new"]["nowcast"]),
            ("Trained in June,\ntested in June (post hoc)", j["both"], j["history"], j["form"])]
    f, ax = plt.subplots(figsize=(7, 3))
    for i, (_, b, h, p) in enumerate(rows):
        ax.plot([100 * min(b, h, p), 100 * max(b, h, p)], [i, i], color=AXIS, lw=1.5, zorder=1)
        for v, c in ((b, BLUE), (h, ORANGE), (p, AQUA)):
            ax.plot(100 * v, i, color=c, **DOT)
            ax.annotate(f"{100 * v:.0f}", (100 * v, i), xytext=(0, 8), textcoords="offset points", ha="center", fontsize=8, color=INK)
    ax.axvline(0, color=AXIS, lw=1)
    ax.set_yticks(range(3), [r[0] for r in rows])
    ax.set_ylim(2.5, -.6)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Squared error removed relative to a constant forecast (%)")
    _handles(f, [("Sensors + history", BLUE, ""), ("History only", ORANGE, ""), ("Published phase form, fitted (post hoc)", AQUA, "")])
    return f


def fig_shock():
    m = metrics("shock_main")
    p = m["profile_by_ms"]
    k = 5
    g = lambda v: np.array(v).reshape(-1, k).mean(1)  # noqa: E731
    x = np.arange(1000 // k) * k + k / 2
    f, ax = plt.subplots(2, 1, figsize=(7, 5), sharex=True, height_ratios=[1, 2])
    ax[0].semilogy(x, 1e3 * g(p["envelope_v"]), color=INK2, lw=1.5)
    ax[0].set(title="Accelerometer (one separate 35 s recording, same trigger)", ylabel="mV RMS")
    ax[1].plot(x, 100 * g(p["measured"]), color=AXIS, lw=1.6)
    ax[1].plot(x, 100 * g(p["history"]), color=ORANGE, lw=1.8)
    ax[1].plot(x, 100 * g(p["both"]), color=BLUE, lw=1.8)
    ax[1].set(title="Chance that a held-out readout is not in the ground state", ylabel="%", xlabel="Time in the strike cycle (ms)", ylim=0)
    _handles(f, [("Measured (5 ms bins)", AXIS, "-"), ("History only", ORANGE, "-"), ("Sensor + history", BLUE, "-")], loc="outside lower center")
    return f


def fig_pairs():
    m, fu = metrics("pairs_phase1")["lag_curves"], metrics("pairs_followup")
    f, ax = plt.subplots(1, 2, figsize=(8.4, 3.6))
    l, c, ci = (np.array(m[k]) for k in ("lags", "cross", "cross_ci99"))
    s = np.abs(l) <= 12
    a = np.sqrt(np.array(m["auto_q0"]) * np.array(m["auto_q1"]))[:12]
    ax[0].fill_between(l[s], ci[0][s], ci[1][s], color=BLUE, alpha=.2, lw=0)
    ax[0].plot(l[s], c[s], color=BLUE)
    ax[0].plot(np.arange(1, 13), a, color=ORANGE, ls="", marker="o", markersize=5)
    ax[0].plot(-np.arange(1, 13), a, color=ORANGE, ls="", marker="o", markersize=5)
    ax[0].set(title="Run 751: coincidences by time offset", xlabel="Offset between qubits (ms)", ylabel="Rate / rate if independent", ylim=0)
    r = fu["preparation_files"]["Fig3d"]
    k = [int(x) for x in r["ratio_by_shot_lag"] if int(x) <= 100]
    v = [r["ratio_by_shot_lag"][str(x)] for x in k]
    ax[1].errorbar(range(len(k)), v, r["poisson_sd_of_ratio"] * np.sqrt(v), color=AQUA, fmt="o", markersize=6)
    ax[1].axhline(1, color=INK2, lw=1.2, ls=(0, (4, 2.7)))
    ax[1].set_xticks(range(len(k)), k)
    ax[1].set(title="Both qubits prepared in G: joint 'errors'", xlabel="Offset between qubits (shots)", ylim=0)
    ax[1].annotate("independent errors", (0, 1), xytext=(0, 4), textcoords="offset points", color=INK2, fontsize=8)
    f.legend([plt.Line2D([], [], color=BLUE), plt.Line2D([], [], color=ORANGE, ls="", marker="o"), plt.Line2D([], [], color=AQUA, ls="", marker="o")],
             ["Between the qubits (99 % CI)", "Each qubit with itself (geometric mean)", "Between the qubits (± 1 Poisson SD)"], loc="outside lower center", ncols=3)
    return f


NAMES = {"measurement_dominated": "Measurement errors dominate", "idle_dominated": "Idle errors dominate", "bit_flip_biased": "Bit flips dominate",
         "hot_spot": "Two bad qubits", "bursty": "Random bad shots", "scaled_x2": "Same mix, twice as strong"}


def fig_decoders():
    m = metrics("mismatch")["rows"]["5"]
    f, axs = plt.subplots(2, 3, figsize=(9, 5), sharex=True)
    ks = sorted({int(k.split("@")[1]) for k in next(iter(m.values())) if "@" in k})
    for ax, (k, n) in zip(axs.flat, NAMES.items()):
        r = m[k]
        for a, c in (("windowed", BLUE), ("flagged", AQUA)):
            y, e = (np.array([100 * r[f"{a}@{i}"][q] for i in ks]) for q in ("mean", "se"))
            ax.errorbar(np.arange(len(ks)), y, e, color=c, marker="o", markersize=5)
        ax.axhline(100 * r["static"]["mean"], color=ORANGE)
        ax.axhline(100 * r["informed"]["mean"], color=INK2, ls=(0, (4, 2.7)), lw=1.5)
        ax.set_title(n)
        ax.set_ylim(0, 1.45 * 100 * max(r["static"]["mean"], r["windowed@0"]["mean"]))
        ax.set_xticks(range(len(ks)), [f"{i:,}" for i in ks], rotation=45)
    for ax in axs[:, 0]:
        ax.set_ylabel("Logical failures (%)")
    f.supxlabel("Shots since the unannounced change", fontsize=9, color=INK2)
    _handles(f, [("Keeps old weights", ORANGE, "-"), ("Re-learns, not told", BLUE, "-"), ("Re-learns, told of the change", AQUA, "-"), ("Knows the new noise", INK2, "--")])
    return f


REG = {"stationary": "No change", "sudden_shock": "Sudden shocks", "frequency_change": "Noise frequency × 4", "amplitude_change": "Noise amplitude × 2.5",
       "irregular_interference": "Irregular bursts", "calibration_drift": "Hidden phase drift", "coupling_reversed": "Coupling reversed", "sensor_unrelated": "Unrelated sensor"}


def fig_regimes():
    m = metrics("regimes")
    f, ax = plt.subplots(figsize=(7.4, 4.4))
    for i, k in enumerate(REG):
        s = m[k]["skill"]
        ax.plot([100 * min(s["history"], s["both"]), 100 * s["oracle"]], [i, i], color=AXIS, lw=1.5, zorder=1)
        ax.plot(100 * s["oracle"], i, color=INK2, marker="|", markersize=14, markeredgewidth=2)
        for a, c in (("history", ORANGE), ("both", BLUE)):
            ax.plot(100 * s[a], i, color=c, **DOT)
    ax.axvline(0, color=AXIS, lw=1)
    ax.set_yticks(range(len(REG)), REG.values())
    ax.invert_yaxis()
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Log loss removed after the change (%), simulated data")
    f.legend([plt.Line2D([], [], color=ORANGE, ls="", **DOT), plt.Line2D([], [], color=BLUE, ls="", **DOT), plt.Line2D([], [], color=INK2, ls="", marker="|", markersize=12, markeredgewidth=2)],
             ["History only", "Sensor + history", "Best possible (true probability)"], loc="outside upper center", ncols=3)
    return f


def build(log=print):
    d = OUT / "figures"
    d.mkdir(parents=True, exist_ok=True)
    for i, fn in enumerate((fig_atoms, fig_lead, fig_transfer, fig_shock, fig_pairs, fig_decoders, fig_regimes), 1):
        try:
            f = fn()
        except FileNotFoundError as e:
            log(f"skipped {fn.__name__}: {e}")
            continue
        f.savefig(d / f"{i}_{fn.__name__[4:]}.png")
        plt.close(f)
    log(f"figures in {d}")
