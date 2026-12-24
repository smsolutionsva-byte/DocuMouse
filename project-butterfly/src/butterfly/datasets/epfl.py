"""EPFL run 751: IQ quadratures -> G/E/F states, plus the telemetry-derived alignment offset."""
from __future__ import annotations

import pickle
from pathlib import Path

import numpy as np
import pandas as pd

from ..runinfo import data_dir

# constants copied from the authors' notebooks (Fig3d, Fig2)
NORMS = [2.3888843269295563, 2.7012968453752717]
MEANS_INIT = [np.array([[-4.16388513, -1.02348562], [2.71693933, -0.99878506], [8.56514429, 0.29776489]]),
              np.array([[-3.91007363, -1.05879372], [2.89114034, -0.96440955], [3.51423294, 3.20034988]])]
V_TO_MS2 = 1.0 / 10 / 0.02
MAX_SHIFT_MS = 500


def raw_dir() -> Path:
    return data_dir() / "raw" / "epfl_kono2024" / "Zenodo"


def orientation(g, e, f):
    """Axis signs that put G at lower I than E and F at higher Q than G, as in the authors' stored data.

    PCA axes have arbitrary sign and scikit-learn's convention has changed between versions. Without this step
    the classifier is mirrored relative to the stored quadratures (it was for Q0 until reproduction caught it).
    """
    return np.array([1.0 if g[:, 0].mean() < e[:, 0].mean() else -1.0,
                     1.0 if f[:, 1].mean() > g[:, 1].mean() else -1.0])


def classifiers(ref_dir: Path):
    """PCA + 3-component Gaussian mixture trained only on the separate G/E/F preparation files."""
    from sklearn.decomposition import PCA
    from sklearn.mixture import GaussianMixture
    refs = [np.load(ref_dir / f"{k}.npy") for k in (617, 618, 619)]
    out = []
    for i in range(2):
        xy = lambda c: np.stack([c.real, c.imag], 1)  # noqa: E731
        pca = PCA(2).fit(np.vstack([xy(refs[0][i]), xy(refs[1][i])]))
        parts = [pca.transform(xy(r[i])) / NORMS[i] for r in refs]
        sign = orientation(*parts)
        gm = GaussianMixture(3, covariance_type="full", means_init=MEANS_INIT[i], random_state=0)
        gm.fit(np.vstack(parts) * sign)
        gm.weights_ = np.full(3, 1 / 3)
        out.append((sign, gm))
    return out


def recover_offsets(r_c: np.ndarray) -> np.ndarray:
    """Alignment shift of each sequence (ms) = leading NaN count - MAX_SHIFT_MS. Uses padding only."""
    return np.array([int(np.argmax(~np.isnan(r_c[0, j]))) - MAX_SHIFT_MS for j in range(r_c.shape[1])])


def ingest(log=print) -> Path:
    raw, out = raw_dir(), data_dir() / "processed"
    out.mkdir(parents=True, exist_ok=True)
    rc = np.load(raw / "Fig3d/751r_c.npy", mmap_mode="r")
    im = np.load(raw / "Fig3d/751i.npy", mmap_mode="r")
    clf = classifiers(raw / "Fig3d")
    off = recover_offsets(rc)
    ns, nt = im.shape[1:]
    states = np.empty((2, ns, nt), np.uint8)
    for q in range(2):
        for a in range(0, ns, 200):  # small chunks keep RAM low
            b = min(a + 200, ns)
            re = np.stack([rc[q, j, off[j] + MAX_SHIFT_MS: off[j] + MAX_SHIFT_MS + nt] for j in range(a, b)])
            if np.isnan(re).any():
                raise ValueError("unexpected NaN inside a sequence")
            xy = np.stack([re.ravel(), np.asarray(im[q, a:b]).ravel()], 1)
            states[q, a:b] = clf[q][1].predict(xy).reshape(b - a, nt)
    pd.DataFrame({"seq": np.repeat(np.arange(ns, dtype=np.int16), nt),
                  "shot": np.tile(np.arange(nt, dtype=np.int16), ns),
                  "q0": states[0].ravel(), "q1": states[1].ravel()}).to_parquet(out / "epfl751_shots.parquet", index=False)
    pd.DataFrame({"seq": np.arange(ns, dtype=np.int16), "offset_ms": off}).to_parquet(
        out / "epfl751_telemetry.parquet", index=False)
    log(f"wrote {ns} sequences x {nt} shots x 2 qubits")
    return out


def load():
    """Returns (states uint8 (2, n_seq, n_shots), offset_ms (n_seq,))."""
    d = data_dir() / "processed"
    df = pd.read_parquet(d / "epfl751_shots.parquet", columns=["q0", "q1"])
    off = pd.read_parquet(d / "epfl751_telemetry.parquet")["offset_ms"].to_numpy()
    return np.stack([df["q0"].to_numpy().reshape(len(off), -1), df["q1"].to_numpy().reshape(len(off), -1)]), off


def load_vibration(step: int = 20):
    """Raw acceleration (m/s^2) of the ten released sequences, block-averaged from 200 kHz to 200/step kHz."""
    v = np.load(raw_dir() / "Fig3d/751v.npy", mmap_mode="r")
    out = np.stack([np.asarray(v[k]).reshape(-1, step).mean(1) for k in range(v.shape[0])]) * V_TO_MS2
    return out - np.median(out, 1, keepdims=True), 200_000 / step


class SafeUnpickler(pickle.Unpickler):
    """Only numpy array reconstruction and inert stand-ins for `uncertainties` objects are allowed."""

    def find_class(self, module, name):
        if module.split(".")[0] == "numpy" and name in {"_reconstruct", "ndarray", "dtype", "scalar", "_frombuffer"}:
            return super().find_class(module.replace("numpy.core", "numpy._core"), name)
        if module.split(".")[0] == "uncertainties":
            return _Stub
        raise pickle.UnpicklingError(f"blocked global {module}.{name}")


class _Stub:
    def __init__(self, *a, **k):
        self.state = a

    def __setstate__(self, s):
        self.state = s


def load_pickles(path: Path) -> list:
    out = []
    with open(path, "rb") as f:
        while True:
            try:
                out.append(SafeUnpickler(f).load())
            except EOFError:
                return out
