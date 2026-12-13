"""One alarm table from the three kinds of check.

fault              a detector from detect.py fired; cause = instrument_fault | data_path | undetermined
broken_pattern     a learned follower B of A never came (graphcheck.missing_follower_alarms)
unusual_for_hour   hour-aware surprise stayed above threshold (context.ContextModel.flag)

The three run independently on the same stream; this only puts them in one table.
"""
from __future__ import annotations

import pandas as pd

COLUMNS = ["time", "node", "type", "cause", "detail"]


def unify(faults: pd.DataFrame, missing: pd.DataFrame, unusual_times) -> pd.DataFrame:
    rows = []
    for r in faults.itertuples():
        rows.append({"time": r.start, "node": r.node, "type": "fault", "cause": r.cause, "detail": f"{r.detector}:{r.field}"})
    for r in missing.itertuples():
        rows.append({"time": r.time, "node": r.dst.split(":")[0], "type": "broken_pattern", "cause": "process_change",
                     "detail": f"{r.src} -> {r.dst} follower missing"})
    for t in unusual_times:
        rows.append({"time": t, "node": "", "type": "unusual_for_hour", "cause": "process_change", "detail": "surprise above threshold"})
    out = pd.DataFrame(rows, columns=COLUMNS)
    if len(out):
        out["time"] = pd.to_datetime(out["time"], utc=True)
        out = out.sort_values("time").reset_index(drop=True)
    return out
