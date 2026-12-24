"""Cold-atom interferometer shots with synchronous inertial telemetry (d'Armagnac de Castanet et al. 2024).

Every shot puts a cloud of 87Rb atoms into a superposition of two internal/momentum states, recombines it and
measures the *fraction* R of atoms found in F=2. R is an ensemble average, not a single projective outcome.
Telemetry (gyroscope 1 kHz, accelerometers 2.5 kHz) is recorded continuously in the same data stream.
"""
from __future__ import annotations

import io
import re
import zipfile

import numpy as np
import pandas as pd

from ..runinfo import data_dir

FS = 2500.0
BLOCK = 5                      # samples per stored telemetry block (2 ms)
PRE = 500                      # stored blocks before atom release (1 s)
G = 9.806
K_EFF = 4 * np.pi / 780.241e-9
V_REC = 1.054571817e-34 * K_EFF / (86.909 * 1.66053907e-27)
TOF = 0.020
Z_CA, Z_MA, D_M = 0.204, 0.108, 0.007   # lever arms (m) quoted in the paper; Z_MA = Z_CA - 0.096
TEMP = 4e-6
RIGID_TRAIN = [("20230510", 14), ("20230510", 15)]
RIGID_TEST = [("20230510", 16), ("20230511", 34)]
POINT_TRAIN = [("20230315", r) for r in range(17, 30)]
POINT_TEST = [("20230317", r) for r in range(11, 21)] + [("20230320", r) for r in (22, 23, 24, 25)]
POINT_NEW = [("20230612", r) for r in range(16, 20)]
STATIC = [("20230320", 21)]    # apparatus not rotating


def zip_path():
    return data_dir() / "raw" / "jarlaud2024" / "Raw_Data.zip"


def cache_dir():
    return data_dir() / "processed" / "jarlaud2024"


def _blocks(x):
    """(n, m*BLOCK, 3) -> (n, m, 4): block means of gyro, acc Y, acc Z and block sd of acc Z."""
    n, m = x.shape[0], x.shape[1] // BLOCK
    y = x[:, :m * BLOCK].reshape(n, m, BLOCK, 3)
    return np.concatenate([y.mean(2), y[..., 2:].std(2)], 2).astype(np.float32)


def ingest_run(day: str, run: int) -> dict:
    """Align stream windows with logged shots by the shared interferometer counter (NInterf = #Iteration)."""
    with zipfile.ZipFile(zip_path()) as z:
        names = z.namelist()
        root = next(n for n in names if f"/{day}/Raman/Run {run:02d}/Parameters.txt" in n).rsplit("/", 1)[0]
        stream = next(n for n in names if f"/{day}/Streaming/Run{run:02d}_1.csv" in n)
        par = dict(l.split(":", 1) for l in z.read(f"{root}/Parameters.txt").decode("latin1").splitlines() if ":" in l)
        s = pd.read_csv(io.BytesIO(z.read(stream)), sep=";")
        frames = []
        for d, f in ((-1, "kD"), (1, "kU")):
            m = [n for n in names if n.startswith(root + "/") and re.search(rf"-Avg01-Ratios-{f}\.txt$", n)]
            if m:
                t = pd.read_csv(io.BytesIO(z.read(m[0])), sep="\t")
                frames.append(t.rename(columns={"#Iteration": "shot"}).assign(kdir=d))
    shots = pd.concat(frames).sort_values("shot").reset_index(drop=True)
    n = s["NInterf"].to_numpy()
    x = s[["rotrateX", "acc Y", "acc Z"]].interpolate(limit=5).to_numpy(np.float64)
    a = np.r_[0, np.flatnonzero(np.diff(n)) + 1]
    ids = n[a]
    keep = ids > 0
    a, ids = a[keep], ids[keep]
    first = np.flatnonzero(ids == 1)
    a, ids = a[first[-1]:], ids[first[-1]:]       # earlier windows carry a stale counter
    start = {}
    for i, k in zip(a, ids):
        start.setdefault(int(k), int(i))          # repeats occur only after the last shot
    t_int = float(par["Raman T"])
    w = int(round((TOF + 2 * t_int) * FS / BLOCK)) * BLOCK
    ok = np.array([(k in start) and start[k] >= PRE * BLOCK and start[k] + w <= len(x) for k in shots["shot"]])
    shots = shots[ok].reset_index(drop=True)
    st = np.array([start[k] for k in shots["shot"]])
    pre = _blocks(np.stack([x[i - PRE * BLOCK:i] for i in st]))
    win = _blocks(np.stack([x[i:i + w] for i in st]))
    good = np.isfinite(pre).all((1, 2)) & np.isfinite(win).all((1, 2)) & np.isfinite(shots["Ratio"].to_numpy())
    return {"R": shots["Ratio"].to_numpy()[good], "phase": shots["Phase"].to_numpy()[good],
            "kdir": shots["kdir"].to_numpy()[good], "shot": shots["shot"].to_numpy()[good], "pre": pre[good],
            "win": win[good], "T": t_int, "dropped": int((~ok).sum() + (~good).sum())}


def load(day, run) -> dict:
    p = cache_dir() / f"{day}_{run:02d}.npz"
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(p, **ingest_run(day, run))
    with np.load(p) as z:
        return {k: (z[k] if z[k].ndim else z[k].item()) for k in z.files}


# ---------------------------------------------------------------- physics
def tilt_rate_sign(runs) -> float:
    """Convention check from telemetry alone: does acc Y rise (+1) or fall (-1) when the gyroscope is positive?"""
    num = 0.0
    for r in runs:
        d = r["pre"][:, -50:, 1].mean(1) - r["pre"][:, -150:-100, 1].mean(1)
        num += float((d * r["pre"][:, -150:, 0].mean(1)).sum())
    return float(np.sign(num))


def contrast_factor(omega, t_int):
    s = np.sqrt(2 * 1.380649e-23 * TEMP / (86.909 * 1.66053907e-27)) * K_EFF * t_int ** 2
    return np.exp(-(s * omega) ** 2)


def phase_rigid(omega, sin_t, t_int, sign=1.0):
    """Eq. (3) of the paper; omega in rad/s, `sign` relates the accelerometer axis to the paper's tilt axis."""
    return K_EFF * t_int ** 2 * (Z_CA * omega ** 2 + 2 * omega * G * sign * sin_t * (t_int + TOF))


def phase_pointing(omega, sin_t, t_int, sign=1.0, eps=0.0):
    """Eq. (4): mirror counter-rotates at Om = -(1 + eps) omega."""
    s, c = sign * sin_t, np.sqrt(np.clip(1 - sin_t ** 2, 0, 1))
    om, g, d = -(1 + eps) * omega, -G, -eps * omega
    return K_EFF * t_int ** 2 * (-2 * g * s * (t_int + TOF) * d - g * s * om * t_int + Z_CA * omega ** 2
                                 - (2 * Z_MA + D_M + 3 * t_int * (g * c * TOF - V_REC)) * om ** 2
                                 - 3 * g * c * TOF * t_int * d ** 2)


# ---------------------------------------------------------------- features
def inertial_estimate(run, lead_ms):
    """Rotation rate and tilt during the interferometer, seen from telemetry that ends `lead_ms` before release.

    lead_ms=None uses the synchronous window itself. Returns a dict of (n,) arrays; `hold` keeps the last value and
    `lin` extrapolates it linearly to the middle of the interferometer.
    """
    t_int = run["T"]
    if lead_ms is None:
        w = run["win"]
        a = int(round(TOF * FS / BLOCK))
        om = w[:, a:, 0].mean(1)
        ay = w[:, :, 1].mean(1)
        half = (w.shape[1] - a) // 2
        sl = (w[:, a + half:, 0].mean(1) - w[:, a:a + half, 0].mean(1)) / (half * BLOCK / FS)
        return {"om_hold": om, "om_lin": om, "ay_hold": ay, "ay_lin": ay, "slope": sl, "vib": w[:, :, 3].mean(1),
                "az": w[:, :, 2].mean(1), "act": run["pre"][:, -250:, 0].std(1)}
    e = PRE - int(round(lead_ms / 1e3 * FS / BLOCK))
    p = run["pre"][:, :e]
    ahead = lead_ms / 1e3 + TOF + t_int
    tt = (np.arange(-50, 0) + .5) * BLOCK / FS
    lin = lambda c: np.polynomial.polynomial.polyfit(tt, p[:, -50:, c].T, 1)  # noqa: E731
    (o0, o1), (y0, y1) = lin(0), lin(1)
    return {"om_hold": p[:, -10:, 0].mean(1), "om_lin": o0 + o1 * ahead, "ay_hold": p[:, -50:, 1].mean(1),
            "ay_lin": y0 + y1 * ahead, "slope": o1, "vib": p[:, -50:, 3].mean(1), "az": p[:, -50:, 2].mean(1),
            "act": p[:, -100:, 0].std(1)}


def telemetry_features(run, lead_ms, mode, sign, eps=0.0, kflip=1.0):
    """Inertial readings plus the published phase model evaluated on them (12 columns)."""
    e = inertial_estimate(run, lead_ms)
    cols = [e["om_hold"], e["slope"], e["ay_hold"], e["az"], e["vib"], e["act"]]
    for k in ("hold", "lin"):
        om = e[f"om_{k}"] / 1e3
        st = np.clip(e[f"ay_{k}"] / G, -.99, .99)
        if mode == "rigid":
            c, ph = contrast_factor(om, run["T"]), phase_rigid(om, st, run["T"], sign)
        else:
            c, ph = np.ones_like(om), phase_pointing(om, st, run["T"], sign, eps)
        ph = run["phase"] + np.where(run["kdir"] > 0, kflip, 1.0) * ph
        cols += [c, c * np.cos(ph), c * np.sin(ph)]
    return np.stack(cols, 1).astype(np.float64)


def settings_features(run):
    """Programmed laser phase and beam direction: known to both sides before the shot."""
    return np.stack([np.cos(run["phase"]), np.sin(run["phase"]), run["kdir"]], 1).astype(np.float64)


def history_features(run):
    """Strictly causal functions of earlier population ratios (12 columns), including a rolling fringe fit."""
    r, k = np.asarray(run["R"], float), run["kdir"]
    n, m0 = len(r), 0.5
    basis = np.stack([np.ones(n), np.cos(run["phase"]), np.sin(run["phase"])], 1)
    f = np.full((n, 12), m0)
    for i in range(n):
        for j in range(5):
            if i > j:
                f[i, j] = r[i - 1 - j]
        for j, w in ((5, 5), (6, 10), (7, 30)):
            if i:
                f[i, j] = r[max(0, i - w):i].mean()
        f[i, 8] = r[max(0, i - 10):i].std() if i > 1 else 0
        f[i, 9] = r[max(0, i - 30):i].std() if i > 1 else 0
        same = np.flatnonzero(k[:i] == k[i])
        for j, w in ((10, 20), (11, 60)):
            q = same[-w:]
            if len(q) >= 5:                         # ridge-stabilised local fringe fit, extrapolated to this phase
                a = basis[q]
                b = np.linalg.solve(a.T @ a + np.diag([1e-3, 1., 1.]), a.T @ (r[q] - m0))
                f[i, j] = m0 + basis[i] @ b
    return f


def simulate_outcome(run, mode, sign, rng, contrast=.35, noise=.04, eps=-0.01, coupled=True):
    """SEMI-SYNTHETIC: population ratios from the phase model driven by *recorded telemetry* (method checks only)."""
    e = inertial_estimate(run, None)
    om, st = e["om_hold"] / 1e3, np.clip(e["ay_hold"] / G, -.99, .99)
    if not coupled:
        om, st = np.zeros_like(om), np.zeros_like(st)
    if mode == "rigid":
        c, ph = contrast_factor(om, run["T"]), phase_rigid(om, st, run["T"], sign) + np.pi / 2
    else:
        c, ph = 1.0, phase_pointing(om, st, run["T"], sign, eps)
    p = .5 - contrast / 2 * c * np.cos(run["phase"] + ph)
    return {**run, "R": np.clip(p + noise * rng.standard_normal(len(p)), 0, 1)}
