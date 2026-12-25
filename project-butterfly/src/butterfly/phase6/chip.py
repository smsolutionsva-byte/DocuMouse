"""Second positive control: half of a processor is parked in 0, 1 or + and NEVER READ, the other half runs Ramsey clocks.

Data: Indahl 2026 (doi 10.5281/zenodo.25009164, CC BY 4.0), run "revival" on ibm_phoenix (square grid) and ibm_fez (heavy hexagon), and run "zz".
Convention: outcome z = +1 for bit 0; clock = SX, wait, H (X) or S-dagger H (Y). Raising a qubit by f turns <X> + i<Y> by exp(-2 pi i f t)."""
from __future__ import annotations

import json

import numpy as np

from ..runinfo import ROOT as R0

ROOT = R0 / "data/raw/readout2026"


def bits(z, name, n):
    return np.unpackbits(z[name][:, ::-1], axis=1, bitorder="little")[:, :n]


def load(chip):
    """Means and covariances of the read qubits for every arm, setting and delay; the coupling graph; lifetimes of the unread qubits."""
    r = json.loads((ROOT / f"job_revival_ibm_{chip}.json").read_text())
    p = json.loads((ROOT / f"props_revival_ibm_{chip}.json").read_text())
    z = np.load(ROOT / f"raw_revival_ibm_{chip}.npz")
    A, B = r["info"]["A"], r["info"]["B"]
    E = {tuple(sorted(g["qubits"])) for g in p["gates"] if len(g["qubits"]) == 2}
    nb = {a: sorted({x for e in E if a in e for x in e} - {a}) for a in A}
    t = sorted({m["tau"] for m in r["meta"]})
    mean, cov = {}, {}
    for arm in "01+":
        M, C = [], []
        for s in "XY":
            Z = [np.vstack([1. - 2 * bits(z, f"a_{i}", len(A)) for i, m in enumerate(r["meta"]) if (m["arm"], m["setting"], m["tau"]) == (arm, s, x)]) for x in t]
            M.append([q.mean(0) for q in Z])
            C.append([np.cov(q.T) for q in Z])
        mean[arm] = np.array(M[0]) + 1j * np.array(M[1])
        cov[arm] = np.array(C)
    q = [{d["name"]: d["value"] for d in x} for x in p["qubits"]]
    return {"t": np.array(t) * 1e-3, "A": A, "B": B, "nb": nb, "mean": mean, "cov": cov, "T1": {b: q[b].get("T1", 200.) * 1e-3 for b in B}, "shots": 2 * r["shots"],
            "stated": {tuple(e): next((d["value"] * 1e6 for g in p["general"] for d in [g] if g["name"] in (f"zz_{e[0]}{e[1]}", f"zz_{e[1]}{e[0]}")), None) for e in E}}


def clock(t, m):
    """Own Ramsey calibration of a read qubit (arm 0): m = c exp(-i phi - 2 pi i d t - t/T - (t/G)^2), smooth."""
    from scipy.optimize import least_squares
    f = lambda x: x[0] * np.exp(-1j * (x[1] + 2 * np.pi * x[2] * t) - np.abs(x[3]) * t - (x[4] * t) ** 2)
    g = np.arange(-60, 60.1, .5)
    d0 = g[np.argmax([abs((m * np.exp(2j * np.pi * a * t) * np.exp(-5 * t)).sum()) for a in g])]
    best = min((least_squares(lambda x: (lambda e: np.r_[e.real, e.imag])(f(x) - m), [.9, np.pi / 2, d, 3., 2.]) for d in (d0 - 2, d0, d0 + 2)), key=lambda r: r.cost)
    return f(best.x), best.x


def turn(w, t, k, p=.5):
    """E exp(-i w * time the unread qubit spent excited), started excited with probability p, decaying at rate k. w: any shape; result (..., time)."""
    s = k + 1j * np.asarray(w)[..., None]
    e = np.exp(-s * t)
    return 1 - p + p * (e + k * (1 - e) / s)


def deviations(D, shared=1):
    return [(i, j, sorted(set(D["nb"][a]) & set(D["nb"][c]))) for i, a in enumerate(D["A"]) for j, c in enumerate(D["A"]) if i < j and len(set(D["nb"][a]) & set(D["nb"][c])) >= shared]


class Map:
    """Shifts of all edges read qubit - unread qubit from the covariances between read qubits only."""

    def __init__(s, D, arm="+", p=.5):
        s.D, s.t, s.p = D, D["t"], p
        s.u = np.array([clock(D["t"], D["mean"]["0"][:, i])[0] for i in range(len(D["A"]))])
        s.pairs = deviations(D)
        c = D["cov"][arm]
        s.S = np.array([[c[0][:, i, j] + c[1][:, i, j], c[0][:, i, j] - c[1][:, i, j]] for i, j, _ in s.pairs])
        s.of = {i: [k for k, q in enumerate(s.pairs) if i in q[:2]] for i in range(len(D["A"]))}
        s.edges = [(i, b) for i, a in enumerate(D["A"]) for b in D["nb"][a]]
        s.m = D["mean"][arm]

    def single(s, f, i, x=None, b=None):
        g = np.ones((1 if x is None else len(x), len(s.t)), complex)
        for v in s.D["nb"][s.D["A"][i]]:
            w = np.array([f[i, v]]) if v != b or x is None else x
            g = g * turn(2 * np.pi * w, s.t, 1 / s.D["T1"][v], s.p)
        return g

    def pair(s, f, k, i=None, b=None, x=None):
        """Predicted (sum, difference) covariance for pair k while f[i, b] runs over x."""
        a, c, both = s.pairs[k]
        val = lambda q, v: x if (q, v) == (i, b) and x is not None else np.array([f[q, v]])
        P = [np.ones((1, len(s.t)), complex) for _ in range(2)]
        for v in sorted(set(s.D["nb"][s.D["A"][a]]) | set(s.D["nb"][s.D["A"][c]])):
            r = 1 / s.D["T1"][v]
            if v in both:
                P[0] = P[0] * turn(2 * np.pi * (val(a, v) - val(c, v)), s.t, r, s.p)
                P[1] = P[1] * turn(2 * np.pi * (val(a, v) + val(c, v)), s.t, r, s.p)
            else:
                q = a if v in s.D["nb"][s.D["A"][a]] else c
                h = turn(2 * np.pi * val(q, v), s.t, r, s.p)
                P[0], P[1] = P[0] * (h if q == a else h.conj()), P[1] * h
        ma = s.u[a] * s.single(f, a, x if i == a else None, b if i == a else None)
        mc = s.u[c] * s.single(f, c, x if i == c else None, b if i == c else None)
        return np.stack([(s.u[a] * s.u[c].conj() * P[0] - ma * mc.conj()).real, (s.u[a] * s.u[c] * P[1] - ma * mc).real], 1)

    def cost(s, f, i, b, x, means):
        y = sum(((s.pair(f, k, i, b, x) - s.S[k]) ** 2).sum((1, 2)) for k in s.of[i]) * s.D["shots"] / 2
        if means:
            y = y + (np.abs(s.u[i] * s.single(f, i, x, b) - s.m[:, i]) ** 2).sum(1) * s.D["shots"]
        return y

    def fit(s, seed, means=False, top=40., rounds=12, start=None):
        """Coordinate descent over all edges from a random start with random signs, or from one common shift for all edges."""
        rng = np.random.default_rng(seed)
        f = {e: float(rng.uniform(-top, top) / 2) if start is None else float(start) for e in s.edges}
        for r in range(rounds):
            old = dict(f)
            for q in rng.permutation(len(s.edges)):
                i, b = s.edges[q]
                x = np.arange(-top, top + .1, 1.) if r < 5 else f[i, b] + np.arange(-1, 1.01, .1)
                f[i, b] = float(x[s.cost(f, i, b, x, means).argmin()])
            if r > 6 and max(abs(old[e] - f[e]) for e in f) < .11:
                break
        {e: np.zeros(1) for e in s.edges}
        return s.total(f, means), f

    def total(s, f, means=False):
        c = sum(((s.pair(f, k)[0] - s.S[k]) ** 2).sum() for k in range(len(s.pairs))) * s.D["shots"] / 2
        if means:
            c += sum((np.abs(s.u[i] * s.single(f, i)[0] - s.m[:, i]) ** 2).sum() for i in range(len(s.u))) * s.D["shots"]
        return float(c)


def rare(D, f, p=.01, flip=1, seed=None):
    """How often are never-read qubits excited although they were prepared in 0? One number per pair of read qubits: slope and weight of the
    observed covariance (arm 0) on the covariance expected per unit excitation. seed: scrambled partners as a control."""
    M = Map(D, "0", p)
    f = {e: flip * v for e, v in f.items()}
    P = np.array([M.pair(f, k)[0] for k in range(len(M.pairs))]) / p
    if seed is None:
        S = M.S
    else:
        rng, c, own = np.random.default_rng(seed), D["cov"]["0"], {(i, j) for i, j, _ in M.pairs}
        S = []
        for i, j, _ in M.pairs:
            while True:
                q = int(rng.integers(len(D["A"])))
                if q != i and tuple(sorted((i, q))) not in own:
                    break
            S.append([c[0][:, i, q] + c[1][:, i, q], c[0][:, i, q] - c[1][:, i, q]])
        S = np.array(S)
    return (P * S).sum((1, 2)), (P * P).sum((1, 2))


def measured_total(D, i):
    """Ground truth, from the arm with every unread qubit prepared in 1: signed shift of read qubit i (relaxation of the unread qubits is ignored, early times weigh most)."""
    r = D["mean"]["1"][:, i] * D["mean"]["0"][:, i].conj()
    g = np.arange(-90, 90.05, .1)
    w = np.exp(-D["t"] / .05)
    c = np.array([(w * r * np.exp(2j * np.pi * x * D["t"])).sum().real for x in g]) / (w * abs(r)).sum()
    return float(g[c.argmax()]), float(c.max())


def per_unread(D, f, late=None):
    """Excitation of every never-read qubit on its own: weighted least squares over the pairs that share it. late: use only delays above/below."""
    M = Map(D, "0", .01)
    P = np.array([M.pair(f, k)[0] for k in range(len(M.pairs))]) / .01
    c = np.ones(len(D["t"]), bool) if late is None else (D["t"] > .076) == late
    out = {}
    for b in D["B"]:
        k = [q for q, x in enumerate(M.pairs) if x[2] == [b]] or [q for q, x in enumerate(M.pairs) if b in x[2]]
        if k:
            p, s = P[k][..., c], M.S[k][..., c]
            w = (p * p).sum()
            out[b] = (float((p * s).sum() / w), float((2 / D["shots"] / w) ** .5))
    return out


def direct(chip="fez"):
    """Outcome 1 of qubits that were prepared in 0 and read directly (run "zz", arm Z, hours later): share at short and at long delays."""
    r = json.loads((ROOT / f"job_zz_ibm_{chip}.json").read_text())
    z = np.load(ROOT / f"raw_zz_ibm_{chip}.npz")
    T = r["info"]["triples"]
    X = {}
    for i, m in enumerate(r["meta"]):
        if m["arm"] == "Z":
            X.setdefault(m["tau_us"], []).append(np.r_[bits(z, f"b1_{i}", len(T)).mean(0), bits(z, f"b2_{i}", len(T)).mean(0)])
    t = np.array(sorted(X))
    Y = np.array([np.mean(X[k], 0) for k in t])
    return {q: (float(Y[t < 30, k].mean()), float(Y[(t > 2) & (t < 150), k].mean()), float(Y[t > 200, k].mean())) for k, q in enumerate([x[0] for x in T] + [x[2] for x in T])}


def known_neighbour(chip):
    """Direction and size per edge when the neighbour was prepared in 1 or 0 by the experimenter (run "zz", arms O1 and Z; textbook gates)."""
    r = json.loads((ROOT / f"job_zz_ibm_{chip}.json").read_text())
    z = np.load(ROOT / f"raw_zz_ibm_{chip}.npz")
    T, S = r["info"]["triples"], {}
    for i, m in enumerate(r["meta"]):
        if m["arm"] in ("Z", "O1"):
            S.setdefault((m["arm"], m["tau_us"], m["setting"]), []).append(1 - 2 * bits(z, f"a_{i}", len(T)).mean(0))
    t = np.array(sorted({k[1] for k in S}))
    v = {a: np.array([np.mean(S[a, x, "X"], 0) + 1j * np.mean(S[a, x, "Y"], 0) for x in t]) for a in ("Z", "O1")}
    g, out = np.arange(-60, 60.01, .05), []
    for j, (b, a, _) in enumerate(T):
        ok = (abs(v["Z"][:, j]) > .15) & (abs(v["O1"][:, j]) > .15) & (t < 100)
        q = (v["O1"][:, j] * v["Z"][:, j].conj())[ok]
        if ok.sum() >= 4:
            c = np.array([(q * np.exp(2j * np.pi * s * t[ok] * 1e-3)).sum().real for s in g]) / abs(q).sum()
            if c.max() > .6:
                out.append((a, b, float(g[c.argmax()])))
    return out


def rivals(D, f, arm="0"):
    """One chip-wide amplitude each for three causes of a link between neighbours of the same unread qubit, fitted together and alone.
    hidden: excitation of the unread qubit (per unit). crosstalk: reading 1 on one qubit flips the other's outcome. phase: a common frequency noise (rad^2 at 30 us)."""
    M = Map(D, arm, .01)
    m, t = D["mean"][arm], D["t"]
    X = {"hidden": [], "crosstalk": [], "phase": []}
    for k, (i, j, _) in enumerate(M.pairs):
        X["hidden"].append(M.pair(f, k)[0] / .01)
        q = [-(a[:, i] * (1 - a[:, j] ** 2) + a[:, j] * (1 - a[:, i] ** 2)) for a in (m.real, m.imag)]
        X["crosstalk"].append([-(q[0] + q[1]), -(q[0] - q[1])])
        s = [M.u[i].imag * M.u[j].imag, M.u[i].real * M.u[j].real]
        X["phase"].append([(s[0] + s[1]) * (t / .03) ** 2, (s[0] - s[1]) * (t / .03) ** 2])
    X = {n: np.array(v) for n, v in X.items()}
    w = D["shots"] / 2
    one = {n: {"amplitude": float((v * M.S).sum() / (v * v).sum()), "chi2_gain": float((v * M.S).sum() ** 2 / (v * v).sum() * w)} for n, v in X.items()}
    A = np.array([v.ravel() for v in X.values()])
    G, b = A @ A.T, A @ M.S.ravel()
    s, e = np.linalg.solve(G, b), np.sqrt(np.diag(np.linalg.inv(G)) / w)
    return {"alone": one, "together": {n: {"amplitude": float(s[k]), "se": float(e[k])} for k, n in enumerate(X)},
            "false_excitation_per_1_percent_crosstalk": float(.01 * (X["hidden"] * X["crosstalk"]).sum() / (X["hidden"] ** 2).sum()),
            "false_excitation_per_0.001_rad2_shared_phase_noise": float(.001 * (X["hidden"] * X["phase"]).sum() / (X["hidden"] ** 2).sum())}


def pairwise_rivals(D, f):
    """Arm +: the unread-qubit model (one shift per edge) against links with their own free amplitudes for EVERY pair and basis, i.e. with more freedom."""
    M = Map(D)
    w, S = D["shots"] / 2, M.S
    out = {"no link": float((S ** 2).sum() * w), "unread qubits, one shift per edge": M.total(f), "parameters": {"unread": len(f), "constant": 2 * len(S), "phase": len(S)}}
    out["constant per pair and basis (crosstalk)"] = float(((S - S.mean(-1, keepdims=True)) ** 2).sum() * w)
    c = 0.
    for k, (i, j, _) in enumerate(M.pairs):
        a, b = M.u[i].imag * M.u[j].imag, M.u[i].real * M.u[j].real
        best = np.inf
        for p in (1, 2):
            x = np.array([a + b, a - b]) * D["t"] ** p
            best = min(best, ((S[k] - x * (x * S[k]).sum() / (x * x).sum()) ** 2).sum())
        c += best
    out["shared phase noise per pair"] = float(c * w)
    return out
