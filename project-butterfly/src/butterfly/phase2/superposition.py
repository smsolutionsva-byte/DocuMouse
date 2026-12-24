"""Does physical telemetry predict what happens to atoms in a superposition, beyond the past outcomes?"""
from __future__ import annotations

import numpy as np

from . import atoms as A
from . import matched as M

FAMILIES = {"rigid": (A.RIGID_TRAIN, A.RIGID_TEST), "pointing": (A.POINT_TRAIN, A.POINT_TEST)}
EPS_GRID = np.round(np.arange(-.06, .0601, .005), 4)


def load_all(outcome=None):
    """All runs by family. `outcome(run, mode, sign)` replaces measured ratios in semi-synthetic checks."""
    out = {}
    for fam, (tr, te) in FAMILIES.items():
        d = {"train": [A.load(*r) for r in tr], "test": [A.load(*r) for r in te], "test_ids": te}
        if fam == "pointing":
            d["new"], d["new_ids"] = [A.load(*r) for r in A.POINT_NEW], A.POINT_NEW
            d["static"], d["static_ids"] = [A.load(*r) for r in A.STATIC], A.STATIC
        if outcome:
            for k in ("train", "test", "new", "static"):
                d[k] = [outcome(r, fam) for r in d.get(k, [])]
        out[fam] = d
    return out


def _phys_design(run, mode, lead, sign, eps, kflip):
    f = A.telemetry_features(run, lead, mode, sign, eps, kflip)
    c = 9 if lead is not None and lead <= 200 else 6        # extrapolated phase for short leads, held value for long ones
    up = (run["kdir"] > 0).astype(float)[:, None]
    b = np.hstack([np.ones((len(up), 1)), f[:, c + 1:c + 3]])
    return np.hstack([b * (1 - up), b * up])


def fit_physics(train, mode):
    """Known-physics baseline. Only conventions (two signs), mirror gain eps and offset/contrast are fitted."""
    y = np.concatenate([r["R"] for r in train])
    best = None
    for sign in (1., -1.):
        for kf in ((1., -1.) if mode == "pointing" else (1.,)):
            for eps in (EPS_GRID if mode == "pointing" else (0.,)):
                X = np.vstack([_phys_design(r, mode, None, sign, eps, kf) for r in train])
                w = np.linalg.solve(X.T @ X + 1e-6 * np.eye(X.shape[1]), X.T @ y)
                s = float(((X @ w - y) ** 2).mean())
                if best is None or s < best["mse"]:
                    best = {"mse": s, "sign": sign, "kflip": kf, "eps": float(eps), "w": w}
    best["contrast"] = float(2 * np.hypot(*best["w"][1:3]))
    best["train_skill"] = float(1 - best["mse"] / y.var())
    return best


def predict_physics(ph, run, mode, lead):
    return _phys_design(run, mode, lead, ph["sign"], ph["eps"], ph["kflip"]) @ ph["w"]


def records(runs, mode, ph, lead):
    return [(A.settings_features(r), A.history_features(r) if "H" not in r else r["H"],
             A.telemetry_features(r, lead, mode, ph["sign"], ph["eps"], ph["kflip"]), np.asarray(r["R"], float)) for r in runs]


def _cat(x):
    return np.concatenate(x)


def evaluate(data, lead, learner, cfg, groups=("test", "new"), arms=tuple(M.ARMS)):
    """Per-shot squared errors for every arm, by family and test group."""
    out = {}
    for fam, d in data.items():
        ph = d["physics"]
        tr = records(d["train"], fam, ph, lead)
        const = float(_cat([r[3] for r in tr]).mean())
        gs = [g for g in groups if d.get(g)]
        te = [records(d[g], fam, ph, lead) for g in gs]
        pred = M.fit_arms(tr, [r for t in te for r in t], learner, cfg["seed"], arms, cfg["n_sham"])
        k = 0
        for g, t in zip(gs, te):
            y = _cat([r[3] for r in t])
            p = {a: _cat(v[k:k + len(t)]) for a, v in pred.items()}
            p["physics"] = _cat([predict_physics(ph, r, fam, lead) for r in d[g]])
            p["constant"] = np.full(len(y), const)
            out[(fam, g)] = {"y": y, "pred": p, "len": [len(r[3]) for r in t], "loss": {a: (y - v) ** 2 for a, v in p.items()}}
            k += len(t)
    return out


def pool(ev, keys, worse, better, cfg, select=None):
    """Paired gain over several (family, group) cells; `select` picks runs inside a cell."""
    a, b, c, n = [], [], [], []
    for key in keys:
        e = ev[key]
        cut = np.cumsum([0] + e["len"])
        for i, m in enumerate(e["len"]):
            if select and not select(key, i):
                continue
            s = slice(cut[i], cut[i + 1])
            a.append(e["loss"][worse][s]), b.append(e["loss"][better][s]), c.append(e["loss"]["constant"][s]), n.append(m)
    return M.paired_gain(_cat(a), _cat(b), _cat(c), M.blocks(n, cfg["block"]), cfg["n_boot"], cfg["seed"], cfg["alpha"])


SEEN = [("rigid", "test"), ("pointing", "test")]


def prepare(data):
    for fam, d in data.items():
        d["physics"] = fit_physics(d["train"], fam)
        for k in ("train", "test", "new", "static"):
            for r in d.get(k, []):
                r["H"] = A.history_features(r)
    return data


def primary(data, cfg, log=print):
    ev = {}
    for name, lead in (("nowcast", None), ("early", cfg["early_ms"])):
        ev[name] = evaluate(data, lead, cfg["learner"], cfg)
        log(f"{name} evaluated")
    unseen = lambda key, i: key == ("pointing", "new") or (key == ("rigid", "test") and i == 1)  # noqa: E731
    t = {"H1_nowcast": pool(ev["nowcast"], SEEN, "history", "both", cfg),
         "H2_early_warning": pool(ev["early"], SEEN, "history", "both", cfg),
         "H3_unseen_conditions": pool(ev["nowcast"], [("rigid", "test"), ("pointing", "new")], "history", "both", cfg, unseen)}
    for v in t.values():
        v["mme"] = cfg["mme"]
    return t, ev


def skill_table(ev):
    out = {}
    for (fam, g), e in ev.items():
        c = e["loss"]["constant"].mean()
        out[f"{fam}/{g}"] = {a: float(1 - v.mean() / c) for a, v in e["loss"].items()} | {
            "n": len(e["y"]), "sd_outcome": float(e["y"].std()), "rmse_constant": float(np.sqrt(c))}
    return out


def atom_table(ev):
    """Translate to single-atom outcomes: how many of the ~1 bit per atom does each forecast remove?"""
    out = {}
    for (fam, g), e in ev.items():
        b = {a: float(M.atom_bits(e["y"], p).mean()) for a, p in e["pred"].items()}
        out[f"{fam}/{g}"] = {"log_loss_bits_per_atom": b, "bits_if_fraction_known_exactly": float(M.irreducible_atom_bits(e["y"]).mean())}
    return out


def secondary(data, ev, cfg, log=print):
    out = {"skill": {k: skill_table(v) for k, v in ev.items()}, "atom_bits": atom_table(ev["nowcast"]),
           "physics": {f: {k: v for k, v in d["physics"].items() if k != "w"} for f, d in data.items()}}
    c = {}
    for nm, (w, b) in {"telemetry_beats_history": ("history", "telemetry"), "history_adds_to_telemetry": ("telemetry", "both"),
                       "history_beats_nothing": ("neither", "history"), "learned_beats_physics": ("physics", "both")}.items():
        c[nm] = {k: pool(v, SEEN, w, b, cfg) for k, v in ev.items()}
    out["contrasts"] = c
    out["by_group"] = {k: {f"{f}/{g}": pool(v, [(f, g)], "history", "both", cfg) for f, g in v} for k, v in ev.items()}
    out["rigid_run34_vs_run16"] = {str(i): pool(ev["nowcast"], [("rigid", "test")], "history", "both", cfg, lambda k, j, i=i: j == i) for i in (0, 1)}
    curve = {}
    for lead in cfg["leads_ms"]:
        e = evaluate(data, lead, cfg["learner"], cfg, ("test",), ("history", "both"))
        curve[str(lead)] = {f: pool(e, [k], "history", "both", cfg) for f, k in (("rigid", SEEN[0]), ("pointing", SEEN[1]))} | {
            "skill": skill_table(e), "pooled": pool(e, SEEN, "history", "both", cfg)}
    out["lead_curve"] = curve
    log("lead curve done")
    out["other_learners"] = {}
    for l in cfg["other_learners"]:
        e = evaluate(data, None, l, cfg, ("test",), ("history", "both"))
        out["other_learners"][l] = {"pooled": pool(e, SEEN, "history", "both", cfg), "skill": skill_table(e)}
    out["amplitude_strata"] = strata(data, ev["nowcast"], cfg)
    out["uncertainty_forecast"] = uncertainty(data, ev["nowcast"], cfg)
    return out


def strata(data, ev, cfg):
    """Gain by rotation rate, marking rates never seen in training."""
    out = {}
    for fam, d in data.items():
        om = _cat([np.abs(A.inertial_estimate(r, None)["om_hold"]) for r in d["test"]])
        mx = max(np.abs(A.inertial_estimate(r, None)["om_hold"]).max() for r in d["train"])
        e = ev[(fam, "test")]
        ids = M.blocks(e["len"], cfg["block"])
        rows = []
        for lo, hi in ((0, 25), (25, 50), (50, 100), (100, 150), (150, 1e9)):
            m = (om >= lo) & (om < hi)
            if m.sum() < 40:
                continue
            _, b = np.unique(ids[m], return_inverse=True)
            rows.append({"mrad_s": [lo, hi], "n": int(m.sum()), "above_training_range": float((om[m] > mx).mean()),
                         "sd_outcome": float(e["y"][m].std()), **{a: float(1 - e["loss"][a][m].mean() / e["loss"]["constant"][m].mean())
                                                                 for a in ("history", "both", "physics")},
                         "gain": M.paired_gain(e["loss"]["history"][m], e["loss"]["both"][m], e["loss"]["constant"][m], b,
                                               cfg["n_boot"], cfg["seed"], cfg["alpha"])})
        out[fam] = {"max_training_rate": float(mx), "rows": rows}
    return out


def uncertainty(data, ev, cfg):
    """Can vibration foretell *how wrong* the known phase model will be? Spearman rho with a block bootstrap."""
    from scipy.stats import rankdata
    out = {}
    for fam, d in data.items():
        e = ev[(fam, "test")]
        res = np.sqrt(e["loss"]["physics"])
        prev = _cat([np.r_[np.nan, np.sqrt(x[:-1])] for x in np.split(e["loss"]["physics"], np.cumsum(e["len"])[:-1])])
        ids = M.blocks(e["len"], cfg["block"])
        rng = np.random.default_rng(cfg["seed"])
        t = {"vibration_during": _cat([r["win"][:, :, 3].mean(1) for r in d["test"]]),
             "vibration_100ms_before": _cat([r["pre"][:, -50:, 3].mean(1) for r in d["test"]]),
             "previous_shot_error (history)": prev}
        out[fam] = {}
        for k, v in t.items():
            ok = np.isfinite(v)
            a, b, g = rankdata(v[ok]), rankdata(res[ok]), ids[ok]
            by = [np.flatnonzero(g == u) for u in np.unique(g)]
            f = lambda ix: np.corrcoef(a[ix], b[ix])[0, 1]  # noqa: E731
            boot = [f(np.concatenate([by[j] for j in rng.integers(0, len(by), len(by))])) for _ in range(1000)]
            out[fam][k] = {"spearman": float(np.corrcoef(a, b)[0, 1]), "ci99": np.quantile(boot, [.005, .995]).tolist()}
    return out


def controls(data, cfg):
    """Negative controls: another run's sensor, and the only run in which the apparatus did not rotate."""
    out, sw = {}, {}
    for fam, d in data.items():
        t = d["test"]
        fake = []
        for i, r in enumerate(t):                       # telemetry comes from the next test run, outcomes stay
            o = t[(i + 1) % len(t)]
            n = min(len(r["R"]), len(o["R"]))
            fake.append({**{k: (v[:n] if isinstance(v, np.ndarray) else v) for k, v in r.items()}, "pre": o["pre"][:n], "win": o["win"][:n]})
        sw[fam] = {**d, "test": fake}
    e = evaluate(sw, None, cfg["learner"], cfg, ("test",), ("history", "both"))
    out["wrong_run_sensor"] = {"pooled": pool(e, SEEN, "history", "both", cfg), "skill": skill_table(e)}
    e = evaluate({"pointing": data["pointing"]}, None, cfg["learner"], cfg, ("static",))
    out["apparatus_at_rest"] = {"gain": pool(e, [("pointing", "static")], "history", "both", cfg), "skill": skill_table(e)}
    return out


def cold_start(data, cfg):
    """Train on the first n shots of a held-out run only; score the following shots. Same ridge learner everywhere."""
    out = {}
    H = cfg["cold_horizon"]
    for fam, d in data.items():
        rows = []
        runs = d["test"] + d.get("new", [])
        for n in cfg["cold_n"]:
            loss = {a: [] for a in ("history", "telemetry", "both", "transferred_physics", "constant")}
            size = []
            for i, r in enumerate(runs):
                if len(r["R"]) < n + H:
                    continue
                s, h, t, y = records([r], fam, d["physics"], None)[0]
                a, b = slice(0, n), slice(n, n + H)
                rng = np.random.default_rng([cfg["seed"], n, i])
                sh, st = M.sham(h, rng), M.sham(t, rng)
                for arm, X in (("history", np.hstack([s, h, st])), ("telemetry", np.hstack([s, sh, t])), ("both", np.hstack([s, h, t]))):
                    mu, sd = X[a].mean(0), X[a].std(0) + 1e-6
                    Z = np.clip((X - mu) / sd, -5, 5)
                    w = np.linalg.solve(Z[a].T @ Z[a] + cfg["cold_ridge"] * np.eye(X.shape[1]), Z[a].T @ (y[a] - y[a].mean()))
                    loss[arm].append((y[b] - y[a].mean() - Z[b] @ w) ** 2)
                loss["constant"].append((y[b] - y[a].mean()) ** 2)
                loss["transferred_physics"].append((y[b] - predict_physics(d["physics"], r, fam, None)[b]) ** 2)
                size.append(H)
            L = {k: _cat(v) for k, v in loss.items()}
            ids = M.blocks(size, cfg["block"])
            rows.append({"n_shots": n, "runs": len(size), "skill": {k: float(1 - v.mean() / L["constant"].mean()) for k, v in L.items()},
                         "both_vs_history": M.paired_gain(L["history"], L["both"], L["constant"], ids, cfg["n_boot"], cfg["seed"], cfg["alpha"])})
        out[fam] = rows
    return out


def semi_synthetic(coupled, cfg, log=print):
    """Real telemetry, simulated outcomes: does the pipeline find a true effect and ignore a null one?"""
    rng = np.random.default_rng([cfg["seed"], int(coupled)])
    data = prepare(load_all(lambda r, fam: A.simulate_outcome(r, fam, 1.0, rng, coupled=coupled)))
    t, ev = primary(data, cfg, log)
    return {"tests": M.verdicts(t, cfg["alpha"]), "skill": {k: skill_table(v) for k, v in ev.items()},
            "physics": {f: {k: v for k, v in d["physics"].items() if k != "w"} for f, d in data.items()}}
