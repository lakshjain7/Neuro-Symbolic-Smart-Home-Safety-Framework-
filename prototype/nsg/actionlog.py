"""Operator action log: the ground truth for every manual event.

One append-only CSV. Each line is written and flushed immediately, so a crash
cannot lose earlier actions. Timestamps come from the machine running the logger;
keep it on network time (NTP) so it lines up with the ESP32/ThingSpeak clock.

CLI (interactive):
    python -m nsg.actionlog --out data/sessions/s01/actions.csv --tz Asia/Kolkata
Then type, one per line:
    1 on speaker          # node 1, action on, optional device label
    2 off
    main_off              # operator cut the board's supply (all meters go dark)
    main_on
    note kettle boiled
    q                     # quit
"""
from __future__ import annotations

import argparse
import csv
import os
from datetime import datetime, timedelta
from typing import List, Optional
from zoneinfo import ZoneInfo

import pandas as pd

COLUMNS = ["ts", "kind", "node", "device", "action", "note"]
KINDS = {"action", "main_off", "main_on", "note"}


class ActionLog:
    def __init__(self, path: str, tz: str = "Asia/Kolkata"):
        self.path = path
        self.tz = ZoneInfo(tz)
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        if not os.path.exists(path) or os.path.getsize(path) == 0:
            with open(path, "w", newline="") as fh:
                csv.writer(fh).writerow(COLUMNS)

    def now(self) -> datetime:
        return datetime.now(self.tz)

    def log(self, kind: str, node: Optional[int] = None, device: str = "",
            action: str = "", note: str = "", ts: Optional[datetime] = None) -> dict:
        if kind not in KINDS:
            raise ValueError(f"unknown kind {kind!r}")
        if kind == "action" and (node is None or action not in ("on", "off")):
            raise ValueError("an action needs a node and action 'on' or 'off'")
        ts = ts or self.now()
        row = {"ts": ts.isoformat(timespec="milliseconds"), "kind": kind,
               "node": "" if node is None else int(node),
               "device": device, "action": action, "note": note}
        with open(self.path, "a", newline="") as fh:
            csv.DictWriter(fh, fieldnames=COLUMNS).writerow(row)
            fh.flush()
            os.fsync(fh.fileno())
        return row


def read_log(path: str) -> pd.DataFrame:
    df = pd.read_csv(path, dtype={"node": "Int64"}, keep_default_na=False)
    df["ts"] = pd.to_datetime(df["ts"], format="ISO8601")
    return df.sort_values("ts").reset_index(drop=True)


def outage_intervals(log: pd.DataFrame, max_open: timedelta = timedelta(hours=1)) -> List[tuple]:
    """Pair each main_off with the next main_on. An unmatched main_off ends at
    ``max_open`` after it, so a forgotten main_on cannot explain a whole day."""
    out, open_ts = [], None
    for _, r in log.iterrows():
        if r["kind"] == "main_off":
            open_ts = r["ts"]
        elif r["kind"] == "main_on" and open_ts is not None:
            out.append((open_ts, r["ts"]))
            open_ts = None
    if open_ts is not None:
        out.append((open_ts, open_ts + max_open))
    return out


def label_gaps(gaps, log: pd.DataFrame, slack_s: float = 90.0) -> List[dict]:
    """Attach a cause to each data gap.

    operator_power_cut : a logged main_off..main_on interval explains it
    unexplained_common : every node silent together with no logged cause
                         (power, Wi-Fi, ESP32 or ThingSpeak: a data-path fault)
    unexplained_single : one node silent while others kept posting (meter/wiring)
    """
    intervals = outage_intervals(log)
    pad = timedelta(seconds=slack_s)
    labelled = []
    for g in gaps:
        cause = "unexplained_common" if g.common else "unexplained_single"
        for (a, b) in intervals:
            if g.start - pad <= b and a - pad <= g.end:
                cause = "operator_power_cut"
                break
        labelled.append({"start": g.start, "end": g.end, "seconds": g.seconds,
                         "nodes": g.nodes, "cause": cause})
    return labelled


def action_events(log: pd.DataFrame) -> pd.DataFrame:
    """Only the on/off actions, as a tidy frame for labelling steps."""
    return log[log["kind"] == "action"].reset_index(drop=True)


def _parse(line: str):
    parts = line.strip().split()
    if not parts:
        return None
    head = parts[0].lower()
    if head in ("q", "quit", "exit"):
        return "quit"
    if head in ("main_off", "main_on"):
        return {"kind": head, "note": " ".join(parts[1:])}
    if head == "note":
        return {"kind": "note", "note": " ".join(parts[1:])}
    if head.isdigit() and len(parts) >= 2 and parts[1].lower() in ("on", "off"):
        return {"kind": "action", "node": int(head), "action": parts[1].lower(),
                "device": " ".join(parts[2:])}
    raise ValueError("unrecognised input")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--out", required=True)
    ap.add_argument("--tz", default="Asia/Kolkata")
    a = ap.parse_args()
    lg = ActionLog(a.out, a.tz)
    print(f"logging to {a.out}  (type 'q' to quit)")
    while True:
        try:
            line = input("> ")
        except EOFError:
            break
        try:
            cmd = _parse(line)
        except ValueError as e:
            print(f"  ? {e}. Examples: '1 on speaker', '2 off', 'main_off', 'note text'")
            continue
        if cmd is None:
            continue
        if cmd == "quit":
            break
        row = lg.log(**cmd)
        print(f"  logged {row['ts']}  {row['kind']} {row['node']} {row['action']} {row['device']}")


if __name__ == "__main__":
    main()
