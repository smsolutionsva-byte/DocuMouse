"""Probabilistic forecast metrics. Accuracy alone is never reported."""
from __future__ import annotations

import numpy as np

from ..statistics.information import h2, log_loss_bits


def summary(y, p, base_rate_train: float) -> dict:
    y, p = np.asarray(y), np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    from sklearn.metrics import roc_auc_score
    order = np.argsort(p)
    bins = np.array_split(order, 15)
    ece = sum(abs(y[b].mean() - p[b].mean()) * len(b) for b in bins if len(b)) / len(y)
    pred = p > base_rate_train  # threshold at the training base rate, for balanced accuracy only
    tpr = pred[y > 0].mean() if (y > 0).any() else np.nan
    tnr = (~pred[y == 0]).mean() if (y == 0).any() else np.nan
    base = float(log_loss_bits(y, base_rate_train).mean())
    ll = float(log_loss_bits(y, p).mean())
    return {"n": int(len(y)), "events": int(y.sum()), "log_loss_bits": ll, "constant_log_loss_bits": base,
            "skill": 1 - ll / base, "gain_bits_per_shot": base - ll, "brier": float(((p - y) ** 2).mean()),
            "ece": float(ece), "balanced_accuracy": float((tpr + tnr) / 2),
            "auc": float(roc_auc_score(y, p)) if 0 < y.sum() < len(y) else None,
            "base_entropy_bits": h2(float(y.mean()))}


def reliability(y, p, nbins: int = 15) -> list[dict]:
    order = np.argsort(p)
    return [{"p": float(np.mean(p[b])), "y": float(np.mean(y[b])), "n": len(b)}
            for b in np.array_split(order, nbins) if len(b)]
