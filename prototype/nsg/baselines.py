"""Baselines that a reader would ask about: a generic anomaly detector and a learned predictor.

Both emit the same detection table as ``detect.detect`` so ``evaluate.score`` applies unchanged.
Both are fitted on a *clean* recording (a generous advantage: our detector bank needs no fit).

iforest   Isolation Forest per node on [V, I, P, and their one-step differences, rolling std].
          Score threshold = a high quantile of the clean-recording scores.
linear    Ridge regression predicts each field from the other fields of the same node and the
          field's own previous value; a sample is flagged when the residual exceeds k robust sigmas.
"""
from __future__ import annotations

from typing import Dict, List

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.linear_model import Ridge

from .detect import _runs

FIELDS = ["voltage", "current", "active_power"]


def _feat(al: pd.DataFrame, node: str) -> pd.DataFrame:
    x = al[node][FIELDS].astype(float).ffill().bfill()
    f = x.copy()
    for c in FIELDS:
        f[c + "_d"] = x[c].diff().fillna(0.0)
        f[c + "_sd"] = x[c].rolling(5, min_periods=1).std().fillna(0.0)
    return f


def _emit(al, node, mask, name, field="") -> List[dict]:
    out = []
    for a, b in _runs(np.asarray(mask), max_hole=1):
        out.append({"start": al.index[a], "end": al.index[b], "node": node, "field": field,
                    "detector": name, "cause": "unknown"})
    return out


class IsolationBaseline:
    def __init__(self, quantile: float = 0.995, seed: int = 0):
        self.q, self.seed, self.m, self.thr = quantile, seed, {}, {}

    def fit(self, clean: pd.DataFrame) -> "IsolationBaseline":
        for n in clean.columns.get_level_values("node").unique():
            F = _feat(clean, n)
            m = IsolationForest(n_estimators=200, random_state=self.seed).fit(F.values)
            self.m[n] = m
            self.thr[n] = float(np.quantile(-m.score_samples(F.values), self.q))
        return self

    def detect(self, al: pd.DataFrame) -> pd.DataFrame:
        rows = []
        for n in self.m:
            s = -self.m[n].score_samples(_feat(al, n).values)
            rows += _emit(al, n, s > self.thr[n], "iforest")
        return pd.DataFrame(rows, columns=["start", "end", "node", "field", "detector", "cause"])


class LinearBaseline:
    def __init__(self, k: float = 6.0, alpha: float = 1.0):
        self.k, self.alpha, self.m, self.sig = k, alpha, {}, {}

    @staticmethod
    def _xy(al, n, f):
        x = al[n][FIELDS].astype(float).ffill().bfill()
        others = [c for c in FIELDS if c != f]
        X = pd.concat([x[others], x[f].shift(1).rename("prev")], axis=1).bfill()
        return X.values, x[f].values

    def fit(self, clean: pd.DataFrame) -> "LinearBaseline":
        for n in clean.columns.get_level_values("node").unique():
            for f in FIELDS:
                X, y = self._xy(clean, n, f)
                m = Ridge(alpha=self.alpha).fit(X, y)
                r = y - m.predict(X)
                self.m[(n, f)] = m
                self.sig[(n, f)] = 1.4826 * np.median(np.abs(r - np.median(r))) + 1e-6
        return self

    def detect(self, al: pd.DataFrame) -> pd.DataFrame:
        rows = []
        for (n, f), m in self.m.items():
            X, y = self._xy(al, n, f)
            rows += _emit(al, n, np.abs(y - m.predict(X)) > self.k * self.sig[(n, f)], "linear", f)
        return pd.DataFrame(rows, columns=["start", "end", "node", "field", "detector", "cause"])
