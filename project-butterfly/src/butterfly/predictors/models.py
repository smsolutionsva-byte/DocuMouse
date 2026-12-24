"""Model zoo: deliberately small. Probabilities are never class-reweighted, so log loss is meaningful."""
from __future__ import annotations

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


def make(name: str, seed: int):
    if name == "logistic":
        return make_pipeline(StandardScaler(), LogisticRegression(max_iter=300))
    if name == "hgb":
        return HistGradientBoostingClassifier(learning_rate=0.06, max_iter=150, max_leaf_nodes=15, min_samples_leaf=400,
                                              l2_regularization=5.0, early_stopping=False, random_state=seed)
    if name == "forest":
        return RandomForestClassifier(n_estimators=60, max_depth=10, min_samples_leaf=200, max_samples=0.25,
                                      n_jobs=-1, random_state=seed)
    if name == "mlp":
        return make_pipeline(StandardScaler(), MLPClassifier((16,), alpha=1e-3, batch_size=4096, max_iter=6,
                                                             random_state=seed))
    raise ValueError(name)


def fit_predict(name, seed, Xtr, ytr, *Xs):
    m = make(name, seed).fit(Xtr, ytr)
    return [np.clip(m.predict_proba(X)[:, 1], 1e-7, 1 - 1e-7) for X in Xs]
