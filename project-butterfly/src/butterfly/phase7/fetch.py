"""Phase 7 data: the runs "direct" of the archive already used in Phase 6 (same reader, range requests, CRC checked by zipfile)."""
from __future__ import annotations

from ..phase6 import fetch as F

RUNS = ["*/raw_direct_*.npz"], ["*/job_direct_*.json", "*/props_direct_ibm_fez.json", "*/props_direct_ibm_phoenix.json"]


def fetch(log=print):
    old = F.SETS
    try:
        F.SETS = old + [(old[1][0], "readout2026", None, RUNS[0]), (old[2][0], "readout2026", None, RUNS[1])]
        F.fetch(log)
    finally:
        F.SETS = old
