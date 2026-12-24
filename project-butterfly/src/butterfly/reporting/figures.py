"""Figures from saved metrics only: no experiment is re-run here."""
from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from ..runinfo import ROOT  # noqa: E402

BLUE, ORANGE, AQUA, YELLOW, MAGENTA = "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
PERIOD = 714.4833
plt.rcParams.update({
    "font.family": "sans-serif", "font.size": 9, "axes.titlesize": 10, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "axes.titlecolor": INK, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID, "grid.linewidth": .8,
    "axes.axisbelow": True, "lines.linewidth": 2, "lines.solid_capstyle": "round", "legend.frameon": False, "legend.labelcolor": INK,
    "figure.constrained_layout.use": True, "savefig.dpi": 200, "pdf.fonttype": 42})
DOT = dict(marker="o", markersize=8, markeredgecolor="white", markeredgewidth=1.5)


def metrics(name):
    return json.loads((ROOT / "results" / name / "metrics.json").read_text())


def _ref(ax, v, text, axis="x"):
    """Dashed reference line, named in the margin."""
    if axis == "x":
        ax.axvline(v, color=INK2, lw=1.5, ls=(0, (4, 2.7)), zorder=1)
        ax.annotate(text, (v, 1), xycoords=("data", "axes fraction"), xytext=(0, 3), textcoords="offset points", ha="center",
                    color=INK2, fontsize=8)
    else:
        ax.axhline(v, color=INK2, lw=1.5, ls=(0, (4, 2.7)), zorder=1)
        ax.annotate(text, (1, v), xycoords=("axes fraction", "data"), xytext=(-2, 3), textcoords="offset points", ha="right",
                    color=INK2, fontsize=8)


def fig_phase():
    r, m = metrics("reproduction")["reproduced"], metrics("environmental/light")
    f, ax = plt.subplots(2, 1, figsize=(6.6, 5), sharex=True, height_ratios=[1, 1.5])
    v = np.array(r["vibration_rms_by_phase"])
    x = (np.arange(len(v)) + .5) * PERIOD / len(v)
    ax[0].plot(x, v / np.median(v), color=INK2, lw=1.5)
    ax[0].set(title="Vibration at the cryostat, folded on the pulse-tube cycle", ylabel="RMS / median")
    for p, c, n in zip(m["profiles"], (BLUE, ORANGE), ("Q0", "Q1")):
        ax[1].plot((np.arange(len(p)) + .5) * PERIOD / len(p), 100 * np.array(p), color=c, label=n, lw=1.6)
    ax[1].set(title="Chance that a single readout is not in the ground state", ylabel="%", xlabel="Pulse-tube phase (ms)", ylim=0)
    ax[1].legend()
    return f


MODELS = [("physical_phase_model", "Phase profile (telemetry)"), ("telemetry:logistic", "Telemetry, logistic"),
          ("telemetry:hgb", "Telemetry, boosting"), ("qubit_only_tracker", "Phase tracker (qubits only)"),
          ("history:logistic", "History, logistic"), ("history:hgb", "History, boosting"),
          ("combined:logistic", "Both, logistic"), ("combined:hgb", "Both, boosting")]


def fig_skill():
    t = metrics("environmental/main")["tasks"]
    f, axs = plt.subplots(1, 3, figsize=(9, 3.6), sharey=True)
    for ax, (k, n) in zip(axs, (("A1_q0", "Next shot, Q0"), ("A1_q1", "Next shot, Q1"), ("A2_joint", "Joint event in next 50 ms"))):
        for i, (m, _) in enumerate(MODELS):
            c = ORANGE if "tele" in m or "phys" in m else BLUE if "hist" in m or "track" in m else AQUA
            ax.plot(100 * t[k]["test"][m]["skill"], i, color=c, **DOT)
            if m in t[k]["selected_on_validation"].values():
                ax.annotate("selected", (100 * t[k]["test"][m]["skill"], i), xytext=(-8, 0), textcoords="offset points", ha="right", va="center",
                            fontsize=7.5, color=INK2)
        lo, hi = ax.get_xlim()
        ax.set_xlim(lo - .45 * (hi - lo), hi)
        ax.set(title=n, xlabel="Log loss removed (%)")
        ax.grid(axis="y", visible=False)
    axs[0].set_yticks(range(len(MODELS)), [n for _, n in MODELS])
    axs[0].invert_yaxis()
    h = [plt.Line2D([], [], color=c, ls="", **DOT) for c in (ORANGE, BLUE, AQUA)]
    f.legend(h, ["Vibration telemetry", "Qubit history", "Both"], loc="outside upper center", ncols=3)
    return f


def fig_effects():
    m, n1, n3, nb = (metrics("environmental/" + k) for k in ("main", "nc1", "nc3", "nc3b"))
    s2, tv = m["S2_history_beyond_telemetry"], m["telemetry_vs_history"]
    A1, A2 = "next shot", "joint event"
    rows = [("P1  telemetry added to history, " + A1, m["primary"]["P1_outcome"], BLUE),
            ("P2  telemetry added to history, " + A2, m["primary"]["P2_error_events"], BLUE),
            ("S2  history added to telemetry, " + A1, s2["A1"], ORANGE), ("S2  history added to telemetry, " + A2, s2["A2"], ORANGE),
            ("Telemetry instead of history, " + A1, tv["A1"], ORANGE), ("Telemetry instead of history, " + A2, tv["A2"], ORANGE),
            ("NC1  permuted telemetry, " + A1, n1["primary"]["P1_outcome"], INK2), ("NC1  permuted telemetry, " + A2, n1["primary"]["P2_error_events"], INK2),
            ("NC3  wrong clock (failed control), " + A1, n3["primary"]["P1_outcome"], INK2),
            ("NC3  wrong clock (failed control), " + A2, n3["primary"]["P2_error_events"], INK2),
            ("NC3b  unrelated sensor (post hoc), " + A1, nb["primary"]["P1_outcome"], INK2),
            ("NC3b  unrelated sensor (post hoc), " + A2, nb["primary"]["P2_error_events"], INK2)]
    f, ax = plt.subplots(figsize=(7.6, 4.6))
    for i, (_, r, c) in enumerate(rows):
        e, lo, hi = (100 * r[k] for k in ("relative_to_constant", "relative_ci_low", "relative_ci_high"))
        ax.plot([lo, hi], [i, i], color=c)
        ax.plot(e, i, color=c, marker="o", markersize=5)
    ax.set_xlim(right=1.95)
    ax.axvline(0, color=AXIS, lw=1)
    _ref(ax, 1, "smallest meaningful effect, 1 %")
    ax.set_yticks(range(len(rows)), [r[0] for r in rows])
    ax.invert_yaxis()
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Extra log loss removed, % of the constant-rate loss (99 % CI)")
    h = [plt.Line2D([], [], color=c, **DOT) for c in (BLUE, ORANGE, INK2)]
    f.legend(h, ["Primary test", "Secondary", "Negative control"], loc="outside lower center", ncols=3)
    return f


def fig_when():
    m = metrics("environmental/light")
    f, ax = plt.subplots(1, 2, figsize=(9, 3.4))
    r = m["S6_cold_start"]
    e = [x["from"] for x in r] + [r[-1]["to"]]
    for k, c, n in (("telemetry_skill", ORANGE, "Vibration phase"), ("tracker_skill", BLUE, "Qubit-only tracker")):
        ax[0].stairs([100 * x[k] for x in r], e, color=c, lw=2, label=n, baseline=None)
    ax[0].set(title="Telemetry only leads at the start", xlabel="Shots already seen in the sequence (1 per ms)", ylabel="Log loss removed (%)")
    ax[0].legend(loc="lower right")
    j = m["S5_jitter"]
    ax[1].plot(range(len(j)), [100 * x["skill"] for x in j], color=ORANGE, **DOT)
    ax[1].set_xticks(range(len(j)), [str(x["sigma_ms"]) for x in j])
    ax[1].axhline(0, color=AXIS, lw=1)
    ax[1].set(title="Clock error destroys telemetry skill", xlabel="Added timing error, SD (ms)", ylabel="Log loss removed (%)")
    return f


def fig_controls():
    m, n1, n3, nb, s = (metrics(f"environmental/{k}") for k in ("light", "nc1", "nc3", "nc3b", "sessions"))
    rows = [("PC  real phase", m["PC_telemetry_vs_constant"]["skill"]), ("S4  Q0 profile on Q1", m["S4_profile_q0_on_q1_skill"]),
            ("S4  Q1 profile on Q0", m["S4_profile_q1_on_q0_skill"]), ("S4  other recording, tube on", s["S4_other_session"]["562_tube_on"]["mean_skill"]),
            ("NC1  phases permuted, refit (Q0)", n1["telemetry_skill"]["A1_q0"]), ("NC1  phases permuted, refit (Q1)", n1["telemetry_skill"]["A1_q1"]),
            ("NC3  wrong clock, refit (Q0)  FAILED", n3["telemetry_skill"]["A1_q0"]), ("NC3  wrong clock, refit (Q1)  FAILED", n3["telemetry_skill"]["A1_q1"]),
            ("NC3b  unrelated sensor, refit (Q0)", nb["telemetry_skill"]["A1_q0"]), ("NC3b  unrelated sensor, refit (Q1)", nb["telemetry_skill"]["A1_q1"]),
            ("NC2  random phase shift", m["NC2_random_shift"]["skill"]), ("S4  other recording, tube off", s["S4_other_session"]["567_tube_off"]["mean_skill"])]
    f, ax = plt.subplots(figsize=(7, 4.2))
    v = [100 * r[1] for r in rows]
    ax.barh(range(len(rows)), v, height=.55, color=[BLUE] * 4 + [INK2] * 8)
    for i, x in enumerate(v):
        ax.annotate(f"{x:.1f}" if abs(x) >= .1 else f"{x:.3f}", (x, i), xytext=(4 if x >= 0 else -4, 0), textcoords="offset points",
                    ha="left" if x >= 0 else "right", va="center", color=INK)
    ax.axvline(0, color=AXIS, lw=1)
    ax.set_yticks(range(len(rows)), [r[0] for r in rows])
    ax.invert_yaxis()
    ax.grid(axis="y", visible=False)
    ax.margins(x=.12)
    ax.set_xlabel("Log loss removed by telemetry alone (%)")
    f.legend([plt.Rectangle((0, 0), 1, 1, color=c) for c in (BLUE, INK2)], ["Should be positive", "Should be zero or negative"],
             loc="outside lower center", ncols=2)
    return f


def fig_reliability():
    t = metrics("environmental/main")["tasks"]
    f, axs = plt.subplots(1, 3, figsize=(9, 3.4))
    for ax, (k, n) in zip(axs, (("A1_q0", "Next shot, Q0"), ("A1_q1", "Next shot, Q1"), ("A2_joint", "Joint event in next 50 ms"))):
        rel = t[k]["reliability"]
        pos = [x[c] for r in rel.values() for x in r for c in ("p", "y") if x[c] > 0]
        lim = [min(pos) * .7, max(pos) * 1.3]
        ax.plot(lim, lim, color=AXIS, lw=1)
        for fam, c, lab in (("history", BLUE, "Qubit history"), ("telemetry", ORANGE, "Telemetry"), ("combined", AQUA, "Both")):
            r = [x for x in rel[fam] if x["y"] > 0 and x["p"] > 0]
            ax.plot([x["p"] for x in r], [x["y"] for x in r], color=c, label=lab, ls="", marker="o", markersize=6, markeredgecolor="white")
        ax.set(xscale="log", yscale="log", xlim=lim, ylim=lim, title=n, xlabel="Predicted probability")
    axs[0].set_ylabel("Observed frequency")
    axs[0].legend(loc="upper left")
    return f


def fig_exploratory():
    m = metrics("environmental/exploratory")
    f, ax = plt.subplots(1, 2, figsize=(9, 3.4))
    r = m["residual_correlation"]
    l = {int(k): v for k, v in r["lagged_joint_rate"].items()}
    k = sorted(l)
    ax[0].plot(k, [1e4 * l[i] for i in k], color=BLUE)
    _ref(ax[0], 1e4 * r["joint_rate_expected_from_phase_only"], "phase alone, lag 0", "y")
    ax[0].set(title="Both qubits excited, by time offset", xlabel="Q1 readout minus Q0 readout (ms)", ylabel="Joint rate (per 10,000 shots)", ylim=0)
    e = 100 * np.array(m["drift"]["event_rate"])
    x = (np.arange(len(e)) + .5) * m["drift"]["block"]
    for i, (c, n) in enumerate(((BLUE, "Q0"), (ORANGE, "Q1"))):
        ax[1].plot(x, e[:, i], color=c, label=n)
    ax[1].set(title="Excitation rate drifts across the run", xlabel="Sequence number", ylabel="Not in ground state (%)", ylim=0)
    ax[1].legend(loc="lower left")
    return f


PROC = [("iid", "Independent", BLUE), ("spatial", "Shared cause", ORANGE), ("streaky", "Streaky", AQUA), ("gilbert_elliott", "Gilbert–Elliott", YELLOW),
        ("periodic", "Periodic", MAGENTA), ("drifting", "Drifting", "#008a17")]


def _syn(f):
    f.text(.995, .005, "simulated", ha="right", va="bottom", fontsize=8, color=INK2)
    return f


def fig_b1():
    rows = metrics("corruption/b1")["rows"]
    f, ax = plt.subplots(1, 2, figsize=(9, 3.6))
    hi = 0
    for k, n, c in PROC:
        r = sorted((x for x in rows if x["process"] == k), key=lambda x: x["p"])
        if not r:
            continue
        ax[0].plot([100 * x["p"] for x in r], [x["constant"] - x["learned"] for x in r], color=c, label=n)
        ax[1].plot([x["oracle"] for x in r], [x["learned"] for x in r], color=c, ls="", marker="o", markersize=6, markeredgecolor="white", label=n)
        hi = max(hi, *(x["learned"] for x in r))
    ax[1].plot([0, hi], [0, hi], color=AXIS, lw=1, zorder=1)
    ax[0].set(title="Memory makes corruption predictable", xlabel="Mean corruption (%)", ylabel="Gain over constant rate (bits per bit)")
    ax[1].set(title="No learner beats the exact filter", xlabel="Exact Bayes filter loss (bits)", ylabel="Learned loss (bits)")
    f.legend(*ax[0].get_legend_handles_labels(), loc="outside upper center", ncols=6)
    return _syn(f)


def fig_b2():
    rows = metrics("corruption/b2")["rows"]
    f, axs = plt.subplots(1, 2, figsize=(9, 3.6), sharey=True)
    for ax, (code, n) in zip(axs, (("repetition5", "Repetition code"), ("spread5", "Difference (spread) code"))):
        for k, lab, c in PROC[:4]:
            r = sorted((x for x in rows if x["process"] == k and x["code"] == code), key=lambda x: x["p"])
            ax.plot([100 * x["p"] for x in r], [x["mi_bits"] for x in r], color=c, label=lab)
        ax.set(title=n, xlabel="Mean corruption (%)")
    axs[0].set_ylabel("Recoverable information (bits)")
    f.legend(*axs[0].get_legend_handles_labels(), loc="outside upper center", ncols=4)
    return _syn(f)


def fig_b3():
    rows = metrics("corruption/b3")["rows"]
    names = {"bit_flip": "Bit flip", "phase_flip": "Phase flip", "pauli_xyz": "Pauli XYZ", "depolarizing": "Depolarising",
             "amplitude_damping": "Amplitude damping", "phase_damping": "Phase damping", "thermal": "Thermal relaxation", "coherent_x": "Coherent X rotation"}
    f, axs = plt.subplots(2, 4, figsize=(9.6, 4.6), sharex=True, sharey=True)
    for ax, (k, n) in zip(axs.flat, names.items()):
        r = sorted((x for x in rows if x["channel"] == k and x["state"] == "zero"), key=lambda x: x["strength"])
        x = [100 * v["strength"] for v in r]
        ax.plot(x, [v["mi_Z"] for v in r], color=BLUE, lw=4.5, label="Classical bit sent in Z")
        ax.plot(x, [v["mi_X"] for v in r], color=ORANGE, lw=2.4, label="Classical bit sent in X")
        ax.plot(x, [max(v["coherent_information"], 0) for v in r], color=INK, lw=1.4, ls=(0, (3, 2)), label="Quantum: coherent information")
        ax.set_title(n)
    f.supxlabel("Channel strength (%)", color=INK2, fontsize=9)
    f.supylabel("Bits or qubits per use", color=INK2, fontsize=9)
    h, l = axs.flat[0].get_legend_handles_labels()
    f.legend(h, l, loc="outside upper center", ncols=3)
    return _syn(f)


def fig_codes():
    s, b = metrics("corruption/codes")["B2c_slow_noise"], metrics("corruption/bridge")
    f, ax = plt.subplots(1, 2, figsize=(9, 3.6))
    d5 = [r for r in s if r["distance"] == 5]
    x = [100 * r["mean_idle_p"] for r in d5]
    for k, c, n in (("ler_constant_noise", BLUE, "Constant noise"), ("ler_static", ORANGE, "Fluctuating, same mean"),
                    ("ler_informed", AQUA, "Fluctuating, decoder told")):
        ax[0].plot(x, [r[k] for r in d5], color=c, label=n, marker="o", markersize=6, markeredgecolor="white")
    ax[0].set(yscale="log", title="Simulated: slow noise hurts a d=5 code", xlabel="Mean idle error (%)", ylabel="Logical error per shot")
    ax[0].legend(loc="lower right")
    by = b["distances"]["5"]["by_phase"]
    ph = np.array(b["phase"]) * PERIOD
    for k, c, n in (("ler_static", ORANGE, "Average-rate decoder"), ("ler_informed", AQUA, "Decoder told the phase")):
        ax[1].plot(ph, [1e3 * r[k] for r in by], color=c, label=n, lw=4 if k == "ler_static" else 1.4)
    ax[1].set(title="Hybrid: measured rates, simulated d=5 code", xlabel="Pulse-tube phase (ms)", ylabel="Logical errors per 1,000 shots", ylim=0)
    ax[1].legend(loc="lower right")
    return f


def fig_qrng():
    q = metrics("qrng")
    rows = sorted((r for r in q["rows"] if r["authentic_quantum"]), key=lambda r: r["gain_vs_bias_bits"])
    f, ax = plt.subplots(1, 2, figsize=(9, 3.6), width_ratios=[1.5, 1])
    for i, r in enumerate(rows):
        ax[0].plot([i, i], [1e3 * v for v in r["ci"]], color=ORANGE if r["fdr_significant"] else BLUE, lw=1.5)
        ax[0].plot(i, 1e3 * r["gain_vs_bias_bits"], color=ORANGE if r["fdr_significant"] else BLUE, marker="o", markersize=5)
        if r["fdr_significant"]:
            ax[0].annotate(f"{r['source']} {r['algorithm'].replace('_' + r['source'], '').replace('_', ' ')}", (i, 1e3 * r["gain_vs_bias_bits"]), xytext=(-7, 0),
                           textcoords="offset points", ha="right", va="center", color=INK, fontsize=8)
    ax[0].set_yscale("symlog", linthresh=1)
    ax[0].set_yticks([0, .5, 1, 2, 4], ["0", "0.5", "1", "2", "4"])
    ax[0].axhline(0, color=AXIS, lw=1)
    ax[0].set(title="IBM random bits: gain from past bits", xlabel="Device and circuit, sorted", ylabel="Gain over bias (millibits per bit, symlog)")
    ax[0].grid(axis="x", visible=False)
    s = q["exploratory_shot_structure"]
    k = sorted(s)
    for i, n in enumerate(k):
        ax[1].plot(s[n]["max_abs_within"], i, color=ORANGE, **DOT)
        ax[1].plot(s[n]["max_abs_next"], i, color=BLUE, **DOT)
    ax[1].set_yticks(range(len(k)), [n.split("/")[0] for n in k])
    ax[1].grid(axis="y", visible=False)
    ax[1].set(title="Type 3 bits: where correlation sits", xlabel="Largest |correlation|")
    ax[1].legend([plt.Line2D([], [], color=c, ls="", **DOT) for c in (ORANGE, BLUE)], ["Within a 4-bit group", "Next group"], loc="lower right")
    return f


FIGURES = {"fig1_phase_profile": fig_phase, "fig2_model_skill": fig_skill, "fig3_effects": fig_effects, "fig4_when_telemetry_helps": fig_when,
           "fig5_controls": fig_controls, "fig6_reliability": fig_reliability, "fig7_exploratory": fig_exploratory, "fig8_qrng": fig_qrng,
           "fig9_b1_prediction": fig_b1, "fig10_b2_classical": fig_b2, "fig11_b3_quantum": fig_b3, "fig12_codes": fig_codes}


def build(log=print):
    out = ROOT / "results" / "figures"
    out.mkdir(parents=True, exist_ok=True)
    for n, fn in FIGURES.items():
        try:
            f = fn()
        except FileNotFoundError as e:
            log(f"{n}: skipped, missing {e.filename}")
            continue
        f.savefig(out / f"{n}.png")
        f.savefig(out / f"{n}.pdf", metadata={"CreationDate": None})
        plt.close(f)
        log(n)
