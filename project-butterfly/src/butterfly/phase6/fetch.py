"""Phase 6 data. Only the needed members of the two Zenodo archives are read, by HTTP range requests; zipfile checks every CRC."""
from __future__ import annotations

import shutil
import urllib.request
import zipfile
from fnmatch import fnmatch

from ..runinfo import ROOT

RAW = ROOT / "data/raw"
SETS = [
    ("https://zenodo.org/api/records/24527678/files/nelyasi/residual-zz-quantum-battery-v1.0.0.zip/content", "phoenix2026", "data/",
     ["data/phoenix-2026-11-22-matched-feedback/*/shots.json", "data/phoenix-2026-11-22-matched-feedback/*/*/shots.json", "data/phoenix-2026-11-17-single-cycle/calibration.json"]),
    ("https://zenodo.org/api/records/25009164/files/A_Readout_Is_Not_an_Idle_raw_v6.zip/content", "readout2026", None, ["*/raw_revival_*.npz", "*/raw_zz_*.npz"]),
    ("https://zenodo.org/api/records/25009164/files/A_Readout_Is_Not_an_Idle_code_and_results_v7.zip/content", "readout2026", None,
     ["*/job_revival_*.json", "*/props_revival_*.json", "*/job_zz_*.json", "*/props_zz_*.json"])]


class Remote:
    """Read-only seekable view of a file on a server that supports ranges."""

    def __init__(s, url):
        s.url, s.p = url, 0
        s.n = int(urllib.request.urlopen(urllib.request.Request(url, headers={"Range": "bytes=0-0"}), timeout=60).headers["Content-Range"].split("/")[1])

    def seekable(s):
        return True

    def tell(s):
        return s.p

    def seek(s, o, w=0):
        s.p = {0: o, 1: s.p + o, 2: s.n + o}[w]
        return s.p

    def read(s, k=-1):
        k = min(s.n - s.p, k if k >= 0 else s.n)
        if k <= 0:
            return b""
        b = urllib.request.urlopen(urllib.request.Request(s.url, headers={"Range": f"bytes={s.p}-{s.p + k - 1}"}), timeout=180).read()
        s.p += len(b)
        return b


def fetch(log=print):
    for url, name, keep, want in SETS:
        with zipfile.ZipFile(Remote(url)) as z:
            for i in z.infolist():
                hit = [p for p in want if fnmatch(i.filename, "*" + p)]
                if i.is_dir() or not hit:
                    continue
                dst = RAW / name / (i.filename[i.filename.index(keep):] if keep else i.filename.split("/")[-1])
                if not dst.resolve().is_relative_to((RAW / name).resolve()):
                    raise ValueError(f"unsafe member path {i.filename}")
                if dst.exists() and dst.stat().st_size == i.file_size:
                    continue
                dst.parent.mkdir(parents=True, exist_ok=True)
                part = dst.with_name(dst.name + ".part")
                with z.open(i) as a, open(part, "wb") as b:
                    shutil.copyfileobj(a, b, 1 << 22)
                part.replace(dst)
                log(f"ok {dst.relative_to(RAW)}")
