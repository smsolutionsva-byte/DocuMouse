"""Attacks on the hidden-neighbour explanation for ibmq_lima (qubits 0 and 2), using the Phase 5 forecasts and code unchanged.

Window 4 (sweeps 5000-10000 of every session) was never used for any two-qubit analysis before Phase 6."""
from __future__ import annotations

import numpy as np

from ..phase5 import neighbour as N
from ..phase5 import pairs as P

P.WINDOWS.setdefault("4", (5000, 10000))
t = P.t


def forecast(job):
    P.forecast(job)
