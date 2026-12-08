"""Event-level scoring of detections against labelled faults.

Scoring is per event, not per point. A label is *detected* if any detection on the
same node overlaps it (within ``tol`` slots). Point-adjusted scoring, where one hit
inside an anomaly credits the whole anomaly, is not used.

Precision counts detections that overlap no label. When the data has no labels at
all (a clean recording), every detection is a false alarm, and ``false_alarms_per_hour``
is the headline number.
"""
from __future__ import annotations

from typing import Dict

import numpy as np
import pandas as pd


def _overlaps(a0, a1, b0, b1, tol: pd.Timedelta) -> bool:
    return (a0 - tol) <= b1 and (b0 - tol) <= a1


def score(det: pd.DataFrame, labels: pd.DataFrame, tol_s: float = 20.0, hours: float = None) -> Dict:
    tol = pd.Timedelta(seconds=tol_s)
    lab_hit = []
    latency = []
    for _, L in labels.iterrows():
        m = det[(det["node"] == L["node"])] if len(det) else det
        ok = [r for _, r in m.iterrows() if _overlaps(r["start"], r["end"], L["start"], L["end"], tol)]
        lab_hit.append(bool(ok))
        if ok:
            latency.append(max((min(r["start"] for r in ok) - L["start"]).total_seconds(), 0.0))
    det_ok = []
    for _, r in det.iterrows():
        m = labels[labels["node"] == r["node"]] if len(labels) else labels
        det_ok.append(any(_overlaps(r["start"], r["end"], L["start"], L["end"], tol) for _, L in m.iterrows()))
    tp_l = int(np.sum(lab_hit)) if lab_hit else 0
    fn = len(labels) - tp_l
    tp_d = int(np.sum(det_ok)) if det_ok else 0
    fp = len(det) - tp_d
    recall = tp_l / len(labels) if len(labels) else np.nan
    precision = tp_d / len(det) if len(det) else np.nan
    f1 = (2 * precision * recall / (precision + recall)
          if precision == precision and recall == recall and (precision + recall) > 0 else np.nan)
    out = {"labels": len(labels), "detected": tp_l, "missed": fn, "detections": len(det),
           "false_alarms": fp, "recall": recall, "precision": precision, "f1": f1,
           "median_latency_s": float(np.median(latency)) if latency else np.nan}
    if hours:
        out["false_alarms_per_hour"] = fp / hours
    return out


def per_fault(det: pd.DataFrame, labels: pd.DataFrame, tol_s: float = 20.0) -> pd.DataFrame:
    """Recall by fault type, so a weak spot is visible instead of averaged away."""
    rows = []
    for ft, g in labels.groupby("fault"):
        s = score(det, g.reset_index(drop=True), tol_s)
        rows.append({"fault": ft, "n": s["labels"], "detected": s["detected"], "recall": s["recall"],
                     "median_latency_s": s["median_latency_s"]})
    return pd.DataFrame(rows)
