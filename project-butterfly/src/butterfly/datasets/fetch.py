"""Integrity-checked downloads. Large archives are read member-by-member with HTTP range requests."""
from __future__ import annotations

import fnmatch
import io
import os
import struct
import time
import urllib.request
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ..runinfo import data_dir, file_md5
from .registry import REGISTRY

EPFL_MEMBERS = [
    "Zenodo/Fig3d/751r_c.npy", "Zenodo/Fig3d/751i.npy", "Zenodo/Fig3d/751v.npy", "Zenodo/Fig3d/61[789].npy",
    "Zenodo/Fig2/56[27]_?.npy", "Zenodo/Fig2/*,*_r.npy", "Zenodo/Fig2/77[456].npy",
    "Zenodo/Fig3aceFig5Fig7FigS11/data/statistics_wrapped_period", "Zenodo/Fig3aceFig5Fig7FigS11/data/error_mat",
    "Zenodo/Fig4FigS6FigS7/rates",
]


def _range(url: str, a: int, b: int, tries: int = 6) -> bytes:
    err = None
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={"Range": f"bytes={a}-{b}"})
            with urllib.request.urlopen(req, timeout=60) as r:
                if r.status != 206:
                    raise OSError(f"server ignored Range (status {r.status})")
                d = r.read()
            if len(d) == b - a + 1:
                return d
            err = OSError("short read")
        except OSError as e:
            err = e
        time.sleep(2 ** k)
    raise RuntimeError(f"range request failed: {err}")


class _Tail(io.RawIOBase):
    """Seekable view of a remote file that caches its last MiB (enough for a zip directory)."""

    def __init__(self, url, size):
        self.url, self.size, self.pos = url, size, 0
        self.start = max(0, size - (1 << 20))
        self.buf = _range(url, self.start, size - 1)

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, o, w=0):
        self.pos = {0: o, 1: self.pos + o, 2: self.size + o}[w]
        return self.pos

    def readinto(self, b):
        if self.pos >= self.size:
            return 0
        k = self.pos - self.start
        d = self.buf[k:k + len(b)] if k >= 0 else _range(self.url, self.pos, min(self.size, self.pos + len(b)) - 1)
        b[:len(d)] = d
        self.pos += len(d)
        return len(d)


def fetch_epfl(patterns=None, workers: int = 8, log=print) -> Path:
    """Download selected members; finished files are skipped, so the command is resumable."""
    meta = REGISTRY["epfl_kono2024"]
    out = data_dir() / "raw" / "epfl_kono2024"
    url, chunk = meta["url"], 4 << 20
    with zipfile.ZipFile(_Tail(url, meta["bytes"])) as z, ThreadPoolExecutor(workers) as ex:
        for i in z.infolist():
            if i.is_dir() or ".ipynb_checkpoints" in i.filename or not any(
                    fnmatch.fnmatchcase(i.filename, p) for p in (patterns or EPFL_MEMBERS)):
                continue
            dst = (out / i.filename).resolve()
            if not dst.is_relative_to(out.resolve()):
                raise ValueError(f"unsafe member path {i.filename}")
            if dst.exists() and dst.stat().st_size == i.file_size:
                continue
            head = _range(url, i.header_offset, i.header_offset + 29)
            a = i.header_offset + 30 + sum(struct.unpack("<HH", head[26:30]))
            e = a + i.compress_size
            raw = b"".join(ex.map(lambda s: _range(url, s, min(e, s + chunk) - 1), range(a, e, chunk)))
            data = zlib.decompress(raw, -15) if i.compress_type == zipfile.ZIP_DEFLATED else raw
            if zlib.crc32(data) != i.CRC:
                raise OSError(f"CRC mismatch: {i.filename}")
            dst.parent.mkdir(parents=True, exist_ok=True)
            tmp = dst.with_name(dst.name + ".part")
            tmp.write_bytes(data)
            os.replace(tmp, dst)
            log(f"ok {i.filename} ({i.file_size / 1e6:.1f} MB, CRC verified)")
    return out


def fetch_qrng(log=print) -> Path:
    meta = REGISTRY["ibm_qrng_root2023"]
    dst = data_dir() / "raw" / "ibm_qrng_root2023" / meta["file"]
    if not dst.exists():
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst.with_name(dst.name + ".part")
        urllib.request.urlretrieve(meta["url"], tmp)
        if file_md5(tmp) != meta["md5"]:
            raise OSError("MD5 mismatch for QRNG archive")
        os.replace(tmp, dst)
        log(f"ok {dst.name} (MD5 verified)")
    return dst


def verify_full_archive(path: Path) -> bool:
    return file_md5(path) == REGISTRY["epfl_kono2024"]["md5"]
