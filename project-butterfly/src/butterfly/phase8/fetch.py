"""Phase 8 data: idle runs of the archive already used in Phases 6 and 7 (same reader, range requests, CRC checked by zipfile).

"development" holds ibm_fez only. "confirmation" holds ibm_kingston and ibm_marrakesh and is fetched after the preregistration is pushed."""
from __future__ import annotations

from ..phase6 import fetch as F

IDLE = ("count", "distance", "excitation")
SETS = {"development": ("fez",), "confirmation": ("kingston", "marrakesh")}


def fetch(which="development", log=print):
    raw = [f"*/raw_{r}_ibm_{c}.npz" for r in IDLE for c in SETS[which]]
    meta = [f"*/{k}_{r}_ibm_{c}.json" for k in ("job", "props") for r in IDLE for c in SETS[which]]
    old = F.SETS
    try:
        F.SETS = [(old[1][0], "readout2026", None, raw), (old[2][0], "readout2026", None, meta)]
        F.fetch(log)
    finally:
        F.SETS = old
