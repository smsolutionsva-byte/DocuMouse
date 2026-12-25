"""Phase 8 parts. C1-C4 follow PREREGISTRATION_PHASE8.md; everything else is labelled development or synthetic."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from . import checks, confirm, fake
from . import cowitness as W
from . import hidden as H
from . import idle as I
from . import mains as M

OUT = Path(__file__).resolve().parents[3] / "results" / "phase8"
SKIP = {"phoenix": [{26, 28}], "fez": []}           # pair around qubit 27, which really heats up during the wait (see results/phase8/cowitness_phoenix.json)


def _chip(c, **k):
    return H.Chip(c, **k)


def mechanisms(c, hum=True):
    s = _chip(c) if hum else _chip(c, lines=[None] * 9)
    N = H.normal(s, [p for p in s.pairs if {s.A[p[0]], s.A[p[1]]} not in SKIP[c]])
    sets = [[k] for k in range(6)] + [[0, 2], [0, 1], [1, 2], [0, 4], [0, 1, 2], [0, 1, 2, 4, 5]]
    per = np.array([(n[1][2] / n[0][2, 2], n[0][2, 2] ** -.5) for n in N])
    m = (per[:, 0] / per[:, 1] ** 2).sum() / (per[:, 1] ** -2).sum()
    return dict(pairs=len(N), chi2_zero=sum(n[2] for n in N), points=sum(n[3] for n in N), fits=[dict(terms=[H.NAMES[k] for k in ix], **H.solve(N, ix)) for ix in sets],
                scatter_joint_loss=float((((per[:, 0] - m) / per[:, 1]) ** 2).mean()), common_noise_per_pair_gain=float(sum(n[1][4] ** 2 / n[0][4, 4] for n in N)), lines=s.lines)


def distance(c):
    """Joint loss by graph distance; on the square lattice also by straight-line distance; and a control with shuffled partners' shots."""
    s = _chip(c)
    out = dict(graph=H.by_distance(s, SKIP[c]), triples=H.triples(s))
    if c == "phoenix":
        acc = {}
        n = len(s.A)
        for i in range(n):
            for j in range(i + 1, n):
                if {s.A[i], s.A[j]} in SKIP[c]:
                    continue
                r2 = (s.A[i] // 10 - s.A[j] // 10) ** 2 + (s.A[i] % 10 - s.A[j] % 10) ** 2
                if r2 > 40:
                    continue
                y, v = s.data(i, j)
                X = s.templates(i, j)[2]
                o = acc.setdefault(r2, [0., 0., 0])
                o[0] += float((X * y / v).sum())
                o[1] += float((X * X / v).sum())
                o[2] += 1
        out["straight"] = [dict(r=k ** .5, pairs=o[2], rate=o[0] / o[1], se=o[1] ** -.5) for k, o in sorted(acc.items())]
    return out


def course(c):
    """Time course of the two channels in units of u_i u_j, with the shapes that 1 % excitation would give."""
    s = _chip(c)
    edges, t = [0, 8, 16, 24, 32, 40, 52, 64, 80, 100, 130], s.t * 1e3
    a = np.zeros((2, len(t), 3))
    for i, j, b in s.pairs:
        if {s.A[i], s.A[j]} in SKIP[c]:
            continue
        y, v = s.data(i, j)
        g = np.concatenate([(s.u[i] * s.u[j].conj()).real, (s.u[i] * s.u[j]).real])
        X = sum(s.excited(i, j, q) for q in b)
        a += np.stack([g * y / v, g * g / v, g * X / v], 1).reshape(2, len(t), 3)
    rows = []
    for lo, hi in zip(edges, edges[1:]):
        w = (t >= lo) & (t < hi)
        if w.any():
            q = a[:, w].sum(1)
            rows.append(dict(t_us=float(t[w].mean()), difference=float(q[0, 0] / q[0, 1]), difference_se=float(q[0, 1] ** -.5), sum=float(q[1, 0] / q[1, 1]), sum_se=float(q[1, 1] ** -.5),
                             per_percent=[float(q[0, 2] / q[0, 1] / 100), float(q[1, 2] / q[1, 1] / 100)]))
    return rows


def cowitness(c):
    zz, di = W.witness(c, "zz"), W.witness(c, "direct", W.shifts(c, "direct"))
    good = lambda r: [x for x in r if x["se"] < .004]
    return dict(zz=zz, direct=di, pooled=dict(zz=W.pooled(good(zz)), direct=W.pooled(good(di)), wrong_partner=W.pooled(good(W.witness(c, "zz", partner=3)))), hours_apart=checks.changing_qubits(c))


def agreement(c):
    """Per unread qubit: excitation inferred from its neighbours (run revival), without and with the joint-loss term, against co-witness values (runs zz, direct)."""
    from scipy.stats import spearmanr
    s = _chip(c)
    raw, _ = H.per_qubit(s, False)
    new, rate = H.per_qubit(s, True)
    cw = {}
    for r in W.witness(c, "zz") + W.witness(c, "direct", W.shifts(c, "direct")):
        if r["se"] < .004:
            cw.setdefault(r["hidden"], []).append((r["start"], r["se"]))
    truth = {}
    for q, v in cw.items():
        v = np.array(v)
        truth[q] = (float(v[:, 0].mean()), float(max(np.sqrt((v[:, 1] ** 2).sum()) / len(v), v[:, 0].std(ddof=1) / len(v) ** .5 if len(v) > 1 else 0)))       # equal weights: runs differ by more than their errors
    out = dict(joint_rates=rate, qubits=[])
    ks = sorted(q for q in truth if q in raw and q in new)
    for q in ks:
        out["qubits"].append(dict(qubit=q, old=raw[q], new=new[q], cowitness=truth[q]))
    for name, z in (("old", raw), ("new", new)):
        x = np.array([(*z[q], *truth[q]) for q in ks])
        w = x[:, 1] ** -2
        r = spearmanr(x[:, 0], x[:, 2])
        e = (x[:, 0] - x[:, 2]) / np.hypot(x[:, 1], x[:, 3])
        allq = np.array(list(z.values()))
        wa = allq[:, 1] ** -2
        out[name] = dict(n=len(ks), inferred=float(x[:, 0] @ w / w.sum()), se=float(w.sum() ** -.5), cowitness_same_weights=float(x[:, 2] @ w / w.sum()), chi2=float((e ** 2).mean()), chi2_without_worst_two=float(np.sort(e ** 2)[:-2].mean()),
                         rank=float(r[0]), rank_p=float(r[1]), all_qubits=float(allq[:, 0] @ wa / wa.sum()), all_se=float(wa.sum() ** -.5), worst=[int(ks[i]) for i in np.argsort(-e ** 2)[:3]])
    return out


def mains(run):
    a = M.scan("phoenix", run)
    return dict(best=dict(f=a["f"], dead_us=a["dead_us"], score=a["score"]), curve=[float(x) for x in a["by_f"][::5]], lines=M.lines("phoenix", run))


def verdicts():
    g = lambda n: json.loads((OUT / f"{n}.json").read_text())
    k, m = g("confirm_kingston"), g("confirm_marrakesh")
    c3 = {c: bool(x["near"]["ci"][0] > 0 and abs(x["near_zero"]["L"]) < 3 * x["near_zero"]["se"]) for c, x in (("kingston", k), ("marrakesh", m))}
    c4 = {}
    for c, x in (("kingston", k), ("marrakesh", m)):
        o = {q["distance"]: q for q in x["others"]}
        c4[c] = dict(two_above_zero=bool(x["two"]["ci"][0] > 0), two_below_near=bool(x["two"]["rate"] < x["near"]["rate"]), five_in_se=o[5]["rate"] / o[5]["se"], six_in_se=o[6]["rate"] / o[6]["se"])
        c4[c]["passed"] = bool(c4[c]["two_above_zero"] and c4[c]["two_below_near"] and abs(c4[c]["five_in_se"]) < 3 and abs(c4[c]["six_in_se"]) < 3)
    a, b = g("confirm_C1"), g("confirm_C2")
    return {"C1": {"hits": a["hits"], "of": a["chunks"], "p": a["p"], "confirmed": a["confirmed"]}, "C2": {"share": b["pooled"]["share"], "ci": b["pooled"]["share_ci"], "confirmed": b["confirmed"]},
            "C3": {**c3, "confirmed": all(c3.values())}, "C4": {**c4, "confirmed": all(v["passed"] for v in c4.values())}}


PARTS = {
    "confirm_C1": confirm.mains_flat, "confirm_C2": confirm.witness_flat, "confirm_kingston": lambda: confirm.idle_chip("kingston"), "confirm_marrakesh": lambda: confirm.idle_chip("marrakesh"),
    "development_fez": lambda: confirm.idle_chip("fez"), "idle_fez": lambda: [r for x in confirm_runs() for r in I.table("fez", x)],
    "counterexamples": lambda: {"phoenix-like": fake.table(16., 14.), "fez-like": fake.table(8., 6.), "dark_fringe": [[abs(v) if isinstance(v, complex) else v for v in fake.dark_fringe(f, p)] for f, p in ((16., .0055), (8., .02))]},
    "mains_fit": checks.mains_fit, "hum_size": checks.hum_size, "hum_size_revival": lambda: checks.hum_size(run="revival"), "cost": checks.cost, "real_zz": checks.real_zz, "verdicts": verdicts,
    "raw_hum_phoenix": lambda: mechanisms("phoenix", hum=False)}
for _c in ("phoenix", "fez"):
    PARTS |= {f"mechanisms_{_c}": lambda c=_c: mechanisms(c), f"distance_{_c}": lambda c=_c: distance(c), f"course_{_c}": lambda c=_c: course(c), f"cowitness_{_c}": lambda c=_c: cowitness(c),
              f"agreement_{_c}": lambda c=_c: agreement(c), f"energy_{_c}": lambda c=_c: checks.energy(c), f"coupling_{_c}": lambda c=_c: checks.clock_coupling(c), f"previous_{_c}": lambda c=_c: checks.previous_circuit(c)}
PARTS |= {f"growth_{c}": lambda c=c: checks.growth(c) for c in ("fez", "kingston", "marrakesh")}
PARTS |= {f"mains_{r}": lambda r=r: mains(r) for r in ("revival", "zz", "direct", "flat")}


def confirm_runs():
    return ("distance", "excitation", "count")


def run(part):
    r = PARTS[part]()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{part}.json").write_text(json.dumps(r, indent=1, default=float))
    return r


def main(parts):
    for p in parts:
        run(p)
        print(p, "done", flush=True)
