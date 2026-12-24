"""Rotation phase of a light-pulse atom interferometer, derived from geometry, and the origin of Phase 2's factor 1.99.

`exact_phase` does not use the published formulas. It places the falling cloud, the mirror and the accelerometer in an
inertial frame, evaluates the laser phase at the mid-point of the two arms at each of the three pulses, and subtracts the
accelerometer signal weighted with the interferometer response. No small-angle expansion is made.

Units: SI. Rates rad/s, angles rad, phase rad. z points from the cloud to the mirror (downwards).
"""
from __future__ import annotations

import io
import zipfile

import numpy as np
import pandas as pd
from scipy.optimize import least_squares

from ..phase2 import atoms as A

KB, M_RB = 1.380649e-23, 86.909 * 1.66053907e-27
Z_MOT, D_M, Z_ACC = 0.128, 0.007, 0.096         # Methods of the paper: cloud at release to mirror, mirror pivot, mirror to accelerometer
SESSION_2022 = [("20220902", r) for r in range(1, 24)]


def _rot(a):
    return np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])


def exact_phase(omega, theta, T, mirror=(0., 0., 0.), tof=A.TOF, z=Z_MOT, dm=D_M, acc=Z_ACC, pivot=0., n=401):
    """omega: device rate; theta: tilt at release; mirror: angle of the mirror relative to the device at the pulses;
    pivot: position of the released cloud along z relative to the rotation centre (must not matter)."""
    k, g = A.K_EFF, A.G
    t = tof + T * np.arange(3)
    ang = lambda s: theta + omega * s
    e = np.array([0., 1.])
    p0 = _rot(ang(0)) @ (e * pivot)
    v0 = omega * _rot(ang(0) + np.pi / 2) @ (e * pivot)
    r = [p0 + v0 * s + .5 * np.array([0., g]) * s * s for s in t]

    def laser(x, i):
        beam = _rot(ang(t[i])) @ e
        normal = _rot(ang(t[i]) + mirror[i]) @ e
        back = beam - 2 * (beam @ normal) * normal
        surface = _rot(ang(t[i])) @ (e * (pivot + z + dm)) - dm * normal
        return k / 2 * (beam - back) @ (x - surface), k / 2 * (beam - back)
    p1, k1 = laser(r[0], 0)
    recoil = 1.054571817e-34 * k1 / M_RB / 2                     # mean of the two arms
    f = p1 - 2 * laser(r[1] + recoil * T, 1)[0] + laser(r[2] + 2 * recoil * T, 2)[0]
    s = np.linspace(t[0], t[2], n)
    a = g * np.cos(ang(s)) + omega ** 2 * (pivot + z + acc)
    return f - k * np.trapezoid(a * (T - np.abs(s - t[1])), s)


def coefficients(T, eps=None, lead=0., **kw):
    """Coefficients of w^2 and of w * a_y (a_y = g sin of the mean tilt over the recorded window). eps=None: fixed mirror;
    otherwise the mirror turns by -(1 + eps) w T after each pulse, starting from the angle lead * w."""
    def F(w, th):
        m = np.zeros(3) if eps is None else -(1 + eps) * w * T * np.arange(3) + lead * w
        return exact_phase(w, th, T, m, **kw) - exact_phase(0., th, T, **kw)
    w, th, tm = .05, .1, (A.TOF + 2 * T) / 2
    b = (F(w, th - w * tm) - F(-w, th + w * tm)) / (2 * w * A.G * np.sin(th))
    return (F(w, -w * tm) + F(-w, w * tm)) / (2 * w * w), b


def mirror_only(T, w=.05, **kw):
    """Coefficient of (mirror rate)^2 for a device at rest and vertical."""
    f = [exact_phase(0., 0., T, s * w * T * np.arange(3), **kw) - exact_phase(0., 0., T, **kw) for s in (1, -1)]
    return sum(f) / (2 * w * w)


def envelope(temp_uK, T):
    """s in contrast = C0 exp(-(s w)^2)."""
    return np.sqrt(2 * KB * temp_uK * 1e-6 / M_RB) * A.K_EFF * T ** 2


# ---------------------------------------------------------------- logs
def _log(day, run, key, usecols=None):
    with zipfile.ZipFile(A.zip_path()) as z:
        n = next(x for x in z.namelist() if f"/{day}/Raman/Run {run:02d}/" in x and key in x)
        return pd.read_csv(io.BytesIO(z.read(n)), sep="\t", usecols=usecols).rename(columns={"#Iteration": "shot"})


def aligned(day, run):
    """Phase 2 windows with the second gyroscope axis, which the shot log holds but Phase 2 did not use."""
    r = A.load(day, run)
    L = _log(day, run, "RotationsData").drop_duplicates("shot").set_index("shot").reindex(r["shot"])
    w = r["win"]
    ay, az = w[:, :, 1].mean(1), w[:, :, 2].mean(1)
    d = pd.DataFrame({"wx": w[:, 10:, 0].mean(1) / 1e3, "wy": L.RotationRateY.to_numpy() / 1e3, "ay": ay, "az": az,
                      "ax": np.sqrt(np.clip(A.G ** 2 - ay ** 2 - az ** 2, 0, None)) * np.sign(ay), "phase": r["phase"], "R": r["R"]})
    return d[np.isfinite(d).all(axis=1)].reset_index(drop=True).astype(float)      # float32 would swallow finite-difference steps


def geometry(d):
    """Kinematics only, no outcomes: rate ratio of the axes and the horizontal gravity components."""
    big = np.abs(d.ay) > 1.5
    return {"rate_y_over_x": float((d.wx * d.wy).sum() / (d.wx ** 2).sum()),
            "ax_over_ay": float(np.median(np.abs(d.ax[big] / d.ay[big]))) if big.sum() > 20 else None}


def synchronous(d):
    """The logged rate of the second gyroscope is not sampled at the time of the shot (the logged first axis differs from the
    synchronous stream by 2-4 mrad/s as well). The rotation axis is fixed in these runs, so the second rate is the streamed
    first rate times their ratio. No outcome is used."""
    return d.assign(wy=geometry(d)["rate_y_over_x"] * d.wx)


def log_timing_error(day, run):
    """Scatter (mrad/s) between the logged and the streamed first axis."""
    r = A.load(day, run)
    L = _log(day, run, "RotationsData").drop_duplicates("shot").set_index("shot").reindex(r["shot"])
    return float(np.nanstd(L.RotationRateX.to_numpy() - r["win"][:, 10:, 0].astype(float).mean(1)))


def rigid_model(p, d, axes=2, T=.006):
    """p: offset, contrast, phase offset, temperature (uK), factor on the rotation-tilt term, centrifugal arm (m)."""
    K = A.K_EFF * T ** 2
    w2 = d.wx ** 2 + (d.wy ** 2 if axes == 2 else 0)
    cross = d.wx * d.ay + (d.wy * d.ax if axes == 2 else 0)
    ph = K * (p[4] * 2 * (T + A.TOF) * cross + p[5] * w2)
    return p[0] + p[1] * np.exp(-envelope(1., T) ** 2 * p[3] * w2) * np.cos(d.phase + ph + p[2])


def fit_rigid(d, axes=2, free=True, x0=None):
    """free=False keeps the factor at 1 and the arm at its derived value; only offset, contrast, phase offset and
    temperature are fitted."""
    arm = -coefficients(.006)[0] / (A.K_EFF * .006 ** 2)
    f = lambda q: rigid_model(np.r_[q, 1., arm] if not free else q, d, axes) - d.R
    starts = [x0] if x0 is not None else [[.48, .15, a, 4.] + ([m, m * arm] if free else []) for a in (-3, -1.5, 0, 1.5, 3) for m in ((1., 2.) if free else (1.,))]
    s = min((least_squares(f, x, x_scale=np.r_[.1, .1, 1, 4., 1., .2][:len(x)]) for x in starts), key=lambda s: s.cost)
    return s.x if free else np.r_[s.x, 1., arm]


def rt_window(day, run):
    """Compare the controller's own logged compensation phase, 2 pi N + RTPhase, with k_eff times the recorded vertical
    acceleration under a triangular response. Checks k_eff, T, the accelerometer scale and the time window at once."""
    r = A.load(day, run)
    L = _log(day, run, "RTData").drop_duplicates("shot").set_index("shot").reindex(r["shot"])
    P = 2 * np.pi * L.NFringe.to_numpy() + L.RTPhase.to_numpy()
    s = np.concatenate([r["pre"][:, :, 2], r["win"][:, :, 2]], 1)
    dt = A.BLOCK / A.FS
    n = round(r["T"] / dt)
    tri = np.convolve(np.ones(n), np.ones(n)) * dt ** 2
    m = r["kdir"] == -1
    best = None
    for i in range(A.PRE - 10, s.shape[1] - len(tri) + 1):
        x = A.K_EFF * (s[m][:, i:i + len(tri)] @ tri)
        c = np.polyfit(x, P[m], 1)
        e = P[m] - np.polyval(c, x)
        q = (float(np.median(np.abs(e - np.median(e)))), float((i - A.PRE + len(tri) / 2) * dt * 1e3), float(c[0]))
        best = q if best is None or q < best else best
    return {"mad_rad": best[0], "centre_ms_after_release": best[1], "expected_centre_ms": 1e3 * (A.TOF + r["T"]), "slope": best[2]}


# ---------------------------------------------------------------- 2022 session: resting device, stepped mirror
def scan(day, run):
    k = _log(day, run, "Avg01-Ratios-kD")
    with zipfile.ZipFile(A.zip_path()) as z:
        n = next(x for x in z.namelist() if f"/{day}/Raman/Run {run:02d}/Parameters.txt" in x)
        par = dict(l.split(":", 1) for l in z.read(n).decode("latin1").splitlines() if ":" in l)
    return {"T": float(par["Raman T"]), "rate": float(_log(day, run, "RotationsData").RotationRateX.iloc[0]) / 1e3,
            "phase": k.Phase.to_numpy(), "R": k.Ratio.to_numpy(), "run": run}


def session_model(p, S, Ts):
    """p = contrast scale, phase curvature scale, then offset/contrast/phase for every T. Scales are relative to theory."""
    out = []
    for s in S:
        j = 2 + 3 * Ts.index(s["T"])
        c = np.exp(-(p[0] * s["env"] * s["rate"]) ** 2)
        out.append(p[j] + p[j + 1] * c * np.cos(s["phase"] + p[1] * s["curv"] * s["rate"] ** 2 + p[j + 2]))
    return np.concatenate(out)


def fit_session(S, temp, sign, starts=None):
    Ts = sorted({s["T"] for s in S})
    for s in S:
        s["env"], s["curv"] = envelope(temp, s["T"]), sign * mirror_only(s["T"])
    y = np.concatenate([s["R"] for s in S])
    best = None
    for a in starts or (-2.5, -1.25, 0., 1.25, 2.5):
        for c in (.8, 1.2):
            x0 = np.r_[1., c, np.tile([.48, .14, a], len(Ts))]
            q = least_squares(lambda p: session_model(p, S, Ts) - y, x0, x_scale=np.r_[1, 1, np.tile([.1, .1, 1], len(Ts))])
            if best is None or q.cost < best.cost:
                best = q
    return best.x, 1 - 2 * best.cost / ((y - y.mean()) ** 2).sum()


def fringe_phases(S):
    """Contrast and phase of every scan with standard errors."""
    from scipy.optimize import curve_fit
    out = []
    for s in S:
        q, cv = curve_fit(lambda x, a, b, d: a + b * np.cos(x) + d * np.sin(x), s["phase"], s["R"], [.48, .1, 0.])
        C = float(np.hypot(q[1], q[2]))
        se = float(np.sqrt(cv[1, 1]))
        out.append({"run": s["run"], "T": s["T"], "rate": s["rate"], "contrast": C, "contrast_se": se, "phase": float(np.arctan2(-q[2], q[1])), "phase_se": se / max(C, 1e-6)})
    return pd.DataFrame(out)


def curvature_ratio(F, sign, alpha=.01):
    """Phase = offset(T) + ratio * derived coefficient(T) * rate^2, with an unknown run-to-run phase scatter (maximum
    likelihood) added to the fringe error. Runs without a fringe (contrast below five standard errors) are left out."""
    from scipy import stats
    d = F[F.contrast > 5 * F.contrast_se]
    Ts = sorted(d["T"].unique())
    x = np.array([sign * mirror_only(t) for t in d["T"]]) * d.rate.to_numpy() ** 2
    X = np.column_stack([x] + [(d["T"] == t).astype(float) for t in Ts])
    y = d.phase.to_numpy() - x
    for t in Ts:                                                                   # unwrap around the derivation
        k = (d["T"] == t).to_numpy()
        y[k] -= 2 * np.pi * np.round((y[k] - y[k][np.argmin(d.rate[k])]) / (2 * np.pi))
    best = None
    for tau in np.r_[0, np.geomspace(.003, 2, 80)]:
        v = d.phase_se.to_numpy() ** 2 + tau ** 2
        H = X.T @ (X / v[:, None])
        b = np.linalg.solve(H, X.T @ (y / v))
        r = y - X @ b
        ll = -.5 * (np.log(v).sum() + (r ** 2 / v).sum() + np.linalg.slogdet(H)[1])
        if best is None or ll > best[0]:
            best = ll, tau, b[0] + 1, np.sqrt(np.linalg.inv(H)[0, 0])
    q = stats.t(len(d) - X.shape[1]).isf(alpha / 2)
    return {"value": float(best[2]), "se": float(best[3]), "ci99": [float(best[2] - q * best[3]), float(best[2] + q * best[3])], "run_scatter_rad": float(best[1]),
            "log_likelihood": float(best[0]), "runs": len(d)}
