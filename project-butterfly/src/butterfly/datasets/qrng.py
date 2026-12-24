"""IBM QRNG bit files (Root & Becker 2023): (group, algorithm) -> uint8 array (n_files, 8192).

Type 3 files hold 32,768 bits; the first 8,192 are used so that every group has equal statistical power.
"""
from __future__ import annotations

import re
import zipfile
from collections import defaultdict

import numpy as np

from .fetch import fetch_qrng

DEVICES = {"Belem", "Jakarta", "Lagos", "Lima", "Manila", "Nairobi", "Oslo", "Perth", "Quito"}


def load(n_files: int = 128) -> dict:
    groups = defaultdict(dict)
    with zipfile.ZipFile(fetch_qrng()) as z:
        for name in z.namelist():
            m = re.fullmatch(r"S_2023_trials/(\w+)/([\w.]+)/[\w.]+?_(\d+)\.txt", name)
            if not m or m[1] not in DEVICES | {"PRNGs"}:
                continue
            groups[(m[1], m[2])][int(m[3])] = name
        out = {}
        for key, files in sorted(groups.items()):
            rows = []
            for k in sorted(files)[:n_files]:
                b = np.frombuffer(z.read(files[k]).strip(), np.uint8) - 48
                if len(b) >= 8192 and b.max() <= 1:
                    rows.append(b[:8192])
            if len(rows) >= 64:
                out[key] = np.stack(rows)
    return out
