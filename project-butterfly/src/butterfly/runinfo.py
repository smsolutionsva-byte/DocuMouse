"""Provenance capture: every run directory is self-describing."""
from __future__ import annotations

import contextlib
import hashlib
import importlib.metadata as md
import json
import os
import platform
import subprocess
import time
import traceback
import warnings
from pathlib import Path

import numpy as np
import psutil

ROOT = Path(__file__).resolve().parents[2]
PACKAGES = ["numpy", "scipy", "pandas", "pyarrow", "scikit-learn", "matplotlib", "stim",
            "pymatching", "qiskit", "qiskit-aer"]


def data_dir() -> Path:
    return Path(os.environ.get("BUTTERFLY_DATA", ROOT / "data"))


def _git(*args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        return "unavailable"


def _versions() -> dict:
    out = {"python": platform.python_version()}
    for p in PACKAGES:
        try:
            out[p] = md.version(p)
        except md.PackageNotFoundError:
            out[p] = None
    return out


class NpEncoder(json.JSONEncoder):
    def default(self, o):
        if isinstance(o, np.generic):
            return o.item()
        if isinstance(o, np.ndarray):
            return o.tolist()
        return super().default(o)


def dump_json(obj, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1, cls=NpEncoder) + "\n")


def file_md5(path: Path) -> str:
    h = hashlib.md5()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


class Run:
    """Collects metrics plus provenance and writes them even when the run fails."""

    def __init__(self, name: str, config: dict, datasets: dict | None = None, label: str = ""):
        self.dir = ROOT / "results" / name
        self.dir.mkdir(parents=True, exist_ok=True)
        self.metrics: dict = {}
        self.meta = {
            "name": name, "label": label, "config": config, "datasets": datasets or {},
            "git_commit": _git("rev-parse", "HEAD"),
            "git_dirty_source": bool(_git("status", "--porcelain", "--", "src", "configs")),
            "versions": _versions(),
            "hardware": {"platform": platform.platform(), "machine": platform.machine(),
                         "cpus": os.cpu_count(), "ram_gb": round(psutil.virtual_memory().total / 1e9, 1)},
        }


@contextlib.contextmanager
def run(name: str, config: dict, datasets: dict | None = None, label: str = ""):
    r = Run(name, config, datasets, label)
    t0, failure = time.time(), None
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("default")
        try:
            yield r
        except BaseException:
            failure = traceback.format_exc()
            raise
        finally:
            r.meta["runtime_s"] = round(time.time() - t0, 2)
            info = psutil.Process().memory_info()
            r.meta["peak_rss_mb"] = round(getattr(info, "peak_wset", _peak_rss()) / 1e6, 1)
            r.meta["warnings"] = sorted({f"{w.category.__name__}: {w.message}"[:300] for w in caught})
            r.meta["failure"] = failure
            dump_json(r.meta, r.dir / "run.json")
            dump_json(r.metrics, r.dir / "metrics.json")


def _peak_rss() -> int:
    try:
        import resource  # not available on Windows
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024
    except ImportError:
        return psutil.Process().memory_info().rss
