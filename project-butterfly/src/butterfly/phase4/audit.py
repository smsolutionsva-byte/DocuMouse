"""Checks an outside reviewer would ask for. Everything here uses data that earlier phases had scored: these are attempts
to break old conclusions, not new confirmations."""
from __future__ import annotations

import json
import zipfile

import h5py
import numpy as np

from ..runinfo import ROOT, data_dir

R3 = ROOT / "results/phase3"
IDLE_BASES = (0, 1)                 # X and Y; Z holds no phase information


# ---------------------------------------------------------------- Ramsey data, read from the raw file
def raw(qubit, sessions, sweeps=2):
    """(sessions, blocks, 66) ones per block of `sweeps` shots, X columns first, and the idle times in ms."""
    with h5py.File(data_dir() / "raw/npl_ramsey2026/raw_measurements.h5") as f:
        o = f["measurements/outcomes"]
        q = list(f["coordinates/qubit"][:]).index(qubit)
        t = f["coordinates/idle_time_us"][:] / 1e3
        x = np.stack([np.concatenate([o[s, :, b, q, :] for b in IDLE_BASES]) for s in sessions])
    n = x.shape[-1] // sweeps
    return x[..., :n * sweeps].reshape(*x.shape[:2], n, sweeps).sum(-1).transpose(0, 2, 1).astype(np.int16), t


def loss_bits(y, p, n=2):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log2(p) + (n - y) * np.log2(1 - p)) / n


def interleaving(c):
    """The archive does not say that the 99 circuits were interleaved shot by shot. If they were not, 'earlier block' would mean
    nothing. Test: two circuits at the same shot index share the fast frequency jumps only if they were taken together."""
    out = {}
    for q in (2, 4):
        with h5py.File(data_dir() / "raw/npl_ramsey2026/raw_measurements.h5") as f:
            o = f["measurements/outcomes"]
            k = list(f["coordinates/qubit"][:]).index(q)
            x = o[50, :, 1, k, :].astype(float)
        x -= x.mean(1, keepdims=True)
        i, j = np.triu_indices(33, 1)

        def corr(lag):
            y = np.roll(x, -lag, 1)
            r = (x[i] * y[j]).mean(1) / (x[i].std(1) * y[j].std(1))
            return float(np.sqrt(max(np.mean(r ** 2) - 1 / x.shape[1], 0)))
        out[f"qubit_{q}"] = {str(l): corr(l) for l in (0, 1, 3, 10, 30, 100, 1000, 10000)}
    return out


# ---------------------------------------------------------------- the 0.84-bit statement
def _fringe(th, t, f):
    """f in kHz, t in ms; th[0] is the logarithm of the coherence time in us."""
    lnT2, V, ax, ay, ph = th
    e = V / 2 * np.exp(-1e3 * t / np.exp(lnT2))
    a = 2 * np.pi * np.outer(f, t) + ph
    return np.hstack([ax + e * np.sin(a), ay + e * np.cos(a)])


def second_filter(y, t, th, c, keep=False):
    """A second implementation of the memoryless frequency filter, written from the description in REPORT_PHASE3.md only."""
    f = np.arange(-234., 235.)
    P = np.clip(_fringe(th, t, f), 1e-4, 1 - 1e-4)
    A, B = np.log(P).T, np.log1p(-P).T
    d, jump = c["drift"], c["jump"]
    w = np.full((len(y), len(f)), 1 / len(f))
    out = np.empty(y.shape)
    ker = np.exp(-.5 * (np.arange(-3, 4) / d) ** 2)
    ker /= ker.sum()
    for b in range(y.shape[1]):
        z = sum(k * np.roll(w, s, 1) for k, s in zip(ker, range(-3, 4)) if k > 1e-12)
        w = (1 - jump) * z / z.sum(1, keepdims=True) + jump / len(f)
        out[:, b] = w @ P
        l = y[:, b] @ A + (2 - y[:, b]) @ B
        w = w * np.exp(l - l.max(1, keepdims=True))
        w /= w.sum(1, keepdims=True)
    return out


def entropy_claim(c):
    """What a log loss of 0.84 bit does and does not say."""
    from ..phase3 import ramsey as Q      # only for the published best model, whose statement is under examination
    cfg = c["ramsey"]
    m3 = json.loads((R3 / "ramsey_main/metrics.json").read_text())
    ses, out = list(range(8, 100, 10)), {}
    for q in (2, 4):
        th = np.array(m3["theta"][str(q)])
        y, t = raw(q, ses)
        mine = loss_bits(y, second_filter(y, t, th, cfg["bayes"]))
        f = Q.grid(cfg)
        b = cfg["bayes_memory"]
        p = Q.bayes(y.astype(float), 2, f, Q.table(th, f), b["drift"], b["jump"], b["memory"], b["half"])[0]
        L = loss_bits(y, p)
        per = L.mean((0, 1))
        guess = np.maximum(p, 1 - p)
        hit = np.where(p > .5, y, 2 - y) / 2
        # reliability of the forecast in ten bins
        k = np.digitize(p.ravel(), np.linspace(.05, .95, 19))
        n = np.bincount(k, minlength=20)
        ok = n > 1000
        gap = np.abs(np.bincount(k, p.ravel(), 20)[ok] / n[ok] - np.bincount(k, y.ravel() / 2, 20)[ok] / n[ok])
        i = int(np.argmin(per))
        out[f"qubit_{q}"] = {
            "sessions": ses, "log_loss_best_model": float(L.mean()), "log_loss_second_implementation_plain_filter": float(mine.mean()),
            "published_plain_filter_same_sessions": float(np.mean([m3[f"qubit_{q}"]["per_session"]["bayes"][s - 5] for s in ses])),
            "best_circuit": {"basis": "XY"[i // 33], "idle_us": float(1e3 * t[i % 33]), "bits": float(per[i])}, "worst_circuit_bits": float(per.max()),
            "circuits_below_0.7_bit": int((per < .7).sum()), "most_confident_1_percent": {"bits": float(np.sort(L.ravel()[np.argsort(-guess.ravel(), kind="stable")[:L.size // 100]]).mean()),
                                                                                         "share_guessed_right": float(hit.ravel()[np.argsort(-guess.ravel(), kind="stable")[:L.size // 100]].mean())},
            "share_guessed_right": float(hit.mean()), "average_min_entropy_against_this_model": float(-np.log2(hit.mean())),
            "largest_calibration_gap": float(gap.max())}
    return out


# ---------------------------------------------------------------- a stronger model-free opponent
class HMM:
    """Hidden states with free outcome probabilities for each of the 66 circuits; nothing about fringes is built in.
    Trained by Baum-Welch on earlier sessions; many models can be trained side by side (first axis)."""

    def __init__(self, y, K, seed, iters=25):
        """y: (models, chains, blocks, circuits)"""
        M, C, T, D = y.shape
        rng = np.random.default_rng(seed)
        i = rng.integers(0, T // 50, (M, K))
        s = y[:, 0, :T // 50 * 50].reshape(M, -1, 50, D).mean(2) / 2
        self.E = np.clip(np.take_along_axis(s, i[..., None], 1), .05, .95) * .7 + .15 + rng.normal(0, .02, (M, K, D))
        self.A = np.full((M, K, K), .05 / max(K - 1, 1))
        self.A[:, np.arange(K), np.arange(K)] = .95 if K > 1 else 1.
        self.pi = np.full((M, K), 1 / K)
        for _ in range(iters):
            self._step(y)

    def _lik(self, y):
        E = np.clip(self.E, 1e-3, 1 - 1e-3)
        l = np.einsum("mctd,mkd->mctk", y, np.log(E), optimize=True) + np.einsum("mctd,mkd->mctk", 2. - y, np.log1p(-E), optimize=True)
        return np.exp(l - l.max(-1, keepdims=True))

    def _forward(self, B):
        a = np.empty(B.shape)
        prior = np.broadcast_to(self.pi[:, None], B[:, :, 0].shape)
        P = np.empty(B.shape)
        for t in range(B.shape[2]):
            P[:, :, t] = prior
            w = prior * B[:, :, t]
            a[:, :, t] = w / w.sum(-1, keepdims=True)
            prior = a[:, :, t] @ self.A
        return a, P

    def _step(self, y):
        B = self._lik(y)
        a, P = self._forward(B)
        g = np.empty(a.shape)
        g[:, :, -1] = a[:, :, -1]
        X = np.zeros(self.A.shape)
        At = self.A.transpose(0, 2, 1)
        for t in range(a.shape[2] - 2, -1, -1):
            r = g[:, :, t + 1] / np.maximum(P[:, :, t + 1], 1e-300)
            g[:, :, t] = a[:, :, t] * (r @ At)
            X += np.einsum("mci,mcj->mij", a[:, :, t], r)
        X = X * self.A + 1e-3
        self.A = X / X.sum(-1, keepdims=True)
        n = g.sum((1, 2))
        self.E = (np.einsum("mctk,mctd->mkd", g, y, optimize=True) + 5.) / (2 * n[..., None] + 10.)
        self.pi = n / n.sum(-1, keepdims=True)

    def predict(self, y):
        return np.einsum("mctk,mkd->mctd", self._forward(self._lik(y))[1], np.clip(self.E, 1e-3, 1 - 1e-3), optimize=True)


def _hmm(job):
    q, K, ses, seed = job
    y0, _ = raw(q, [s - 1 for s in ses])
    y1, _ = raw(q, ses)
    h = HMM(y0[:, None].astype(float), K, seed)
    return loss_bits(y1, h.predict(y1[:, None].astype(float))[:, 0]).mean((1, 2))


def strong_baseline(c):
    """R1 said 'better than the best model-free method', but only two simple ones were in the race. The number of states is
    chosen on qubit 0; each test session is predicted by a model trained on the session before it."""
    from concurrent.futures import ProcessPoolExecutor
    m3 = json.loads((R3 / "ramsey_main/metrics.json").read_text())
    ses, dev_ses, grid = list(range(5, 100)), [9, 29, 49, 69, 89], (2, 4, 8, 16, 32, 64)
    part = [ses[i:i + 5] for i in range(0, 95, 5)]
    with ProcessPoolExecutor(3) as ex:
        dev = dict(zip(grid, (float(v.mean()) for v in ex.map(_hmm, [(0, K, dev_ses, c["seed"]) for K in grid]))))
        K = min(dev, key=dev.get)
        res = {q: np.concatenate(list(ex.map(_hmm, [(q, K, s, c["seed"]) for s in part]))) for q in (2, 4)}
    out, D = {"development_qubit_0": {str(k): v for k, v in dev.items()}, "states": K, "sessions": len(ses)}, []
    for q, v in res.items():
        s = {k: np.array(x) for k, x in m3[f"qubit_{q}"]["per_session"].items()}
        d = v - s["bayes_memory"]
        D.append(d)
        g = d.reshape(-1, 5).mean(1) / s["fixed"].mean()                      # five-session clusters, as in R1
        out[f"qubit_{q}"] = {"hmm": float(v.mean()), **{k: float(s[k].mean()) for k in ("fixed", "online", "change_point", "bayes_memory")},
                             "physics_gain_over_hmm": float(g.mean()), "se": float(g.std(ddof=1) / np.sqrt(len(g))), "sessions_physics_better": int((d > 0).sum()),
                             "hmm_per_session": v}
    f = np.mean([m3[f"qubit_{q}"]["bits_per_outcome"]["fixed"] for q in (2, 4)])
    g = np.mean(D, 0).reshape(-1, 5).mean(1) / f
    from scipy.stats import t
    h = t(len(g) - 1).isf(.005) * g.std(ddof=1) / np.sqrt(len(g))
    out["pooled_like_R1"] = {"gain": float(g.mean()), "ci99": [float(g.mean() - h), float(g.mean() + h)], "threshold_of_R1": .02}
    return out


# ---------------------------------------------------------------- decoder baseline left out of D1
def _pij(job):
    import stim
    from beliefmatching import BeliefMatching
    name, it = job
    with zipfile.ZipFile(data_dir() / "raw/google_qec2022/google_qec3v5_experiment_data.zip") as z:
        dem = {k: stim.DetectorErrorModel(z.read(f"{name}/pij_from_{k}.dem").decode()) for k in ("even_for_odd", "odd_for_even")}
        n = dem["even_for_odd"].num_detectors
        a = np.frombuffer(z.read(f"{name}/detection_events.b8"), np.uint8).reshape(-1, (n + 7) // 8)
        det = np.unpackbits(a, axis=1, bitorder="little")[:, :n]
        g = lambda f: np.frombuffer(z.read(f"{name}/{f}.01"), np.uint8)[::2] & 1
        y, pub = g("obs_flips_actual"), g("obs_flips_predicted_by_belief_matching")
    p = np.empty(len(y), np.uint8)
    p[1::2] = BeliefMatching(dem["even_for_odd"], max_bp_iters=it).decode_batch(det[1::2])[:, 0]
    p[::2] = BeliefMatching(dem["odd_for_even"], max_bp_iters=it).decode_batch(det[::2])[:, 0]
    return name, {"pij_prior_ours": float((p != y).mean()), "published": float((pub != y).mean()), "agree_with_published": float((p == pub).mean())}


def decoder_baseline(c):
    """The archive ships two kinds of prior: a circuit noise model (used as 'supplied prior' in D1) and p_ij models fitted to the other
    half of the same shots. The second is stronger and was not named in D1."""
    from concurrent.futures import ProcessPoolExecutor
    m = json.loads((R3 / "google_decoding/metrics.json").read_text())["experiments"]
    with ProcessPoolExecutor(2) as ex:
        r = dict(ex.map(_pij, [(n, 20) for n in sorted(m, key=lambda n: "_d3_" in n)]))
    for n, x in r.items():
        x |= {k: m[n]["logical_error"][k] for k in ("belief_prior", "belief_adaptive")}
    return {"experiments": r, "mean": {k: float(np.mean([x[k] for x in r.values()])) for k in next(iter(r.values()))}}


# ---------------------------------------------------------------- rotation phase from the rotating frame
def rotating_frame(c):
    """Second derivation. Phase 3 worked in the inertial frame. Here the apparatus is the frame: the atom obeys Coriolis,
    centrifugal and (turning) gravity terms, and the phase is k times (z1 - 2 z2 + z3) along the fixed beam axis."""
    from scipy.integrate import solve_ivp
    k, g, T, t0, arm = 4 * np.pi / 780.241e-9, 9.81, .006, .020, c["arm_m"]

    def phase(w, tilt, compensate):
        w = np.array([*w, 0.])
        r0 = np.array([0., 0., -arm])
        up = np.array([np.sin(tilt[0]), np.sin(tilt[1]), 0.])
        up[2] = np.sqrt(1 - up @ up)

        def rhs(t, s):
            r, v, u = s[:3], s[3:6], s[6:]
            return np.r_[v, -g * u - 2 * np.cross(w, v) - np.cross(w, np.cross(w, r)), -np.cross(w, u)]
        # released at rest in the laboratory: velocity -w x r in the apparatus; tilt is the value at release
        s = solve_ivp(rhs, (0, t0 + 2 * T), np.r_[r0, -np.cross(w, r0), up], dense_output=True, rtol=1e-12, atol=1e-15, max_step=1e-3).sol
        z = s(t0 + T * np.arange(3))[2]
        x = z[0] - 2 * z[1] + z[2]
        if compensate:                                       # the controller adds back the accelerometer reading g u_z, triangle-weighted
            t = np.linspace(0, 2 * T, 2001)
            x += np.trapezoid(np.minimum(t, 2 * T - t) * g * s(t0 + t)[8], t)
        return k * x

    def cross_term(axis, compensate):
        w, th = .05, .1
        W, Z = np.zeros(2), np.zeros(2)
        W[axis], Z[1 - axis] = w, th
        return float(sum(a * b * phase(a * W, b * Z, compensate) for a in (1, -1) for b in (1, -1)) / 4 / (w * g * np.sin(th)))
    unit = k * T ** 2 * (T + t0)
    return {"axis_x": cross_term(0, True), "axis_y": cross_term(1, True), "published_formula": 2 * unit, "phase3_inertial_frame": 30.149964588,
            "multiple_of_k_T2_T_plus_t0": {"with_accelerometer_subtraction": abs(cross_term(0, True)) / unit, "without_it_tilt_at_release": abs(cross_term(0, False)) / unit}}


def axis_evidence(c):
    """How much independent support is there for 1.003? In the synchronous analysis the second axis is a multiple of the first,
    so its factor is close to an algebraic rescaling of the one-axis factor. Only the separately logged axis is new evidence."""
    m = json.loads((R3 / "interferometer_dev/metrics.json").read_text())
    one, two = m["all_runs_one_axis"]["rotation_tilt_factor"]["value"], m["all_runs_two_axes"]["rotation_tilt_factor"]["value"]
    exp = m["factor_expected_from_missing_axis"]
    return {"one_axis_factor": one, "divided_by_kinematic_ratio": one / exp, "reported_two_axis_factor": two,
            "logged_axis_factor": m["fits"]["two_axes_as_logged_free"]["rotation_tilt_factor"],
            "if_gyroscope_scale_were_wrong_by_2": {"rotation_tilt": 2., "rotation_squared": 4., "temperature": 4.},
            "observed": {"rotation_tilt": one, "rotation_squared": m["all_runs_one_axis"]["centrifugal_arm_m"]["value"] / m["derived"]["rigid_arm_m"],
                         "rotation_squared_ci99": [v / m["derived"]["rigid_arm_m"] for v in m["all_runs_one_axis"]["centrifugal_arm_m"]["ci99"]],
                         "temperature_ratio": m["all_runs_one_axis"]["temperature_uK"]["value"] / m["all_runs_two_axes"]["temperature_uK"]["value"]}}


def concurrency(c):
    """Hyperparameters were chosen on qubit 0 in the same sessions in which qubits 2 and 4 were tested. Do the qubits share changes?"""
    m = json.loads((R3 / "ramsey_main/metrics.json").read_text())
    a, b = (np.array(m[f"qubit_{q}"]["per_session"]["bayes_memory"]) for q in (2, 4))
    gain = {q: np.subtract(m[f"qubit_{q}"]["per_session"]["change_point"], m[f"qubit_{q}"]["per_session"]["bayes_memory"]) for q in (2, 4)}
    y = {q: raw(q, [50])[0][0].astype(float) for q in (0, 2, 4)}
    r = {}
    for i, j in ((0, 2), (0, 4), (2, 4)):
        u, v = (y[k] - y[k].mean(0) for k in (i, j))
        cc = (u.T @ v) / len(u) / np.outer(u.std(0), v.std(0))
        r[f"{i}-{j}"] = float(np.sqrt(max((cc ** 2).mean() - 1 / len(u), 0)))
    z = {q: (g - g.mean()) / g.std() for q, g in gain.items()}
    return {"same_block_correlation_rms": r, "session_loss_correlation_q2_q4": float(np.corrcoef(a, b)[0, 1]),
            "autocorrelation_of_gain": {str(q): [float((v[l:] * v[:-l]).mean()) for l in (1, 5, 10)] for q, v in z.items()}}




# ---------------------------------------------------------------- what a certified statement looks like
def bell_example(c):
    """CHSH value of the public Munich atom-atom data, to contrast a device-independent bound with our 0.84 bit."""
    import csv
    import io

    from scipy.stats import binom

    from .design import guess_limit
    out = {}
    for f in ("Bell_2016-04-15", "Bell_2016-06-14"):
        with zipfile.ZipFile(data_dir() / f"raw/bell_munich2017/{f}.zip") as z:
            n = [x for x in z.namelist() if x.endswith("pairs.csv")][0]
            r = list(csv.reader(io.StringIO(z.read(n).decode()), delimiter="\t"))[1:]
        r = [x for x in r if len(x) > 5]
        out[f] = {}
        for state in ("Psi-", "Psi+"):
            v = np.array([[int(k) for k in x[2:6]] for x in r if x[1] == state])
            E, n = np.zeros((2, 2)), np.zeros((2, 2), int)
            for a in (0, 1):
                for b in (0, 1):
                    q = v[(v[:, 0] == a) & (v[:, 2] == b)]
                    n[a, b], E[a, b] = len(q), np.mean(1 - 2. * (q[:, 1] ^ q[:, 3]))
            odd = min(((a, b) for a in (0, 1) for b in (0, 1)), key=lambda k: E[k] * np.sign(E.sum()))     # the setting pair with the opposite sign
            sign = np.full((2, 2), np.sign(E.sum()))
            sign[odd] *= -1
            S = float((sign * E).sum())
            wins = int(sum((np.where((v[:, 1] ^ v[:, 3]) == 0, 1, -1) == sign[v[:, 0], v[:, 2]])))
            out[f][state] = {"events": len(v), "S": S, "se": float(np.sqrt(((1 - E ** 2) / n).sum())), "correlations": E, "sign_pattern_chosen_from_data": True,
                             "win_rate": wins / len(v), "p_value_against_local_models_uniform_settings": float(binom.sf(wins - 1, len(v), .75)),
                             "guess_limit_at_point_estimate": {"quantum": float(guess_limit(S)), "no_signalling_only": float(guess_limit(S, False))}}
    return out
