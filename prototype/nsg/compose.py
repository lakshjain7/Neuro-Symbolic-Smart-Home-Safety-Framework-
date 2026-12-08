"""Compose long, labelled recordings from real device templates.

The device levels below were measured on the rig on 2026-12-08 (steady readings of
each device on its plug). A schedule is built from planted relations, then rendered
into three PZEM-like channels at the real ~20 s cadence with the quirks seen in the
data: asynchronous sampling between meters, 0.1 V / 0.1 W / 0.001 A resolution, a
current field that reads 0 below 0.02 A, occasional missing posts, and the shared
supply sag V = V0 - R * (total current).

This is semi-synthetic data: real device levels, composed timing. Results from it
must be reported as "composed from real recordings", never as real switching.
The schedule is the ground truth for scoring the event extractor and relation learner.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from . import ingest

I_FLOOR = ingest.I_FLOOR_A


@dataclass(frozen=True)
class Template:
    name: str
    node: str
    current_a: float
    power_w: float
    sd_current: float
    sd_power: float


# Steady levels measured on 2026-12-08 (V ~ 230-240 V).
TEMPLATES: Dict[str, Template] = {
    "charger_a": Template("charger_a", "pzem1", 0.077, 9.2, 0.0010, 0.15),
    "charger_b": Template("charger_b", "pzem2", 0.086, 11.2, 0.0010, 0.10),
    "speaker": Template("speaker", "pzem3", 0.081, 10.0, 0.0005, 0.07),
}


@dataclass(frozen=True)
class Relation:
    kind: str                 # sequence | parallel | exclusion
    src: str
    dst: str
    delay_s: float = 0.0
    jitter_s: float = 0.0
    prob: float = 1.0


def _overlaps(iv: List[tuple], a: float, b: float) -> bool:
    return any(a < y and x < b for x, y in iv)


def schedule(
    devices: List[str],
    relations: List[Relation],
    span_s: float,
    seed: int = 0,
    bg_per_hour: float = 1.5,
    dur_s: tuple = (150.0, 600.0),
) -> pd.DataFrame:
    """Return the ON intervals: device, node, start, end, origin."""
    rng = np.random.default_rng(seed)
    iv: Dict[str, List[tuple]] = {d: [] for d in devices}
    rows = []

    def add(dev, a, b, origin) -> bool:
        if a < 0 or b > span_s:
            return False
        if _overlaps(iv[dev], a - 30, b + 30):
            if origin == "background":
                return False
            # A planted relation outranks incidental background use of the same device:
            # drop the background intervals it collides with, but never another planted one.
            clash = [r for r in rows if r["device"] == dev and a - 30 < r["end"] and r["start"] < b + 30]
            if any(r["origin"] != "background" for r in clash):
                return False
            for r in clash:
                rows.remove(r)
                iv[dev].remove((r["start"], r["end"]))
        iv[dev].append((a, b))
        rows.append({"device": dev, "node": TEMPLATES[dev].node, "start": a, "end": b, "origin": origin})
        return True

    # exclusions are applied while placing, so the dst never overlaps the src
    excl = [r for r in relations if r.kind == "exclusion"]

    def blocked(dev, a, b) -> bool:
        for r in excl:
            if dev == r.dst and _overlaps(iv.get(r.src, []), a, b):
                return True
            if dev == r.src and _overlaps(iv.get(r.dst, []), a, b):
                return True
        return False

    # background activity
    order = sorted(devices, key=lambda d: d not in {r.src for r in relations})
    for d in order:
        t = rng.exponential(3600.0 / bg_per_hour)
        while t < span_s:
            dur = rng.uniform(*dur_s)
            if not blocked(d, t, t + dur):
                add(d, t, t + dur, "background")
            t += dur + rng.exponential(3600.0 / bg_per_hour)

    # planted relations act on every src event (background ones included)
    for r in relations:
        if r.kind == "exclusion":
            continue
        for a, b in list(iv[r.src]):
            if rng.random() > r.prob:
                continue
            if r.kind == "sequence":
                start = a + r.delay_s + rng.normal(0, r.jitter_s)
                dur = rng.uniform(*dur_s)
            elif r.kind == "parallel":
                start = a + abs(rng.normal(0, max(r.jitter_s, 1.0)))
                dur = max((b - a) + rng.normal(0, 15.0), 60.0)
            else:
                raise ValueError(r.kind)
            if not blocked(r.dst, start, start + dur):
                add(r.dst, start, start + dur, f"{r.kind}:{r.src}->{r.dst}")

    out = pd.DataFrame(rows, columns=["device", "node", "start", "end", "origin"])
    return out.sort_values("start").reset_index(drop=True)


def render(
    sched: pd.DataFrame,
    span_s: float,
    seed: int = 0,
    t0: str = "2026-12-09 08:00:00",
    tz: str = "Asia/Kolkata",
    r_ohm: float = 1.5,
    drop_prob: float = 0.03,
) -> Dict[str, pd.DataFrame]:
    """Render three PZEM-like channels from a schedule. Returns node -> raw frame."""
    rng = np.random.default_rng(seed + 1)
    n = int(span_s // 20) + 1
    grid = np.arange(n) * 20.0
    t_start = pd.Timestamp(t0, tz=tz)
    mains = 238.0 + np.cumsum(rng.normal(0, 0.12, n))
    mains = np.clip(mains - (mains - 238).mean() * 0.0, 228, 246)

    # true current per node on the grid
    cur = {t.node: np.zeros(n) for t in TEMPLATES.values()}
    for _, r in sched.iterrows():
        tpl = TEMPLATES[r["device"]]
        on = (grid >= r["start"]) & (grid < r["end"])
        cur[tpl.node][on] += tpl.current_a
    total_i = sum(cur.values())
    v_true = mains - r_ohm * total_i

    frames = {}
    for tpl in TEMPLATES.values():
        node = tpl.node
        i_true = cur[node]
        on = i_true > 0
        offset = rng.uniform(0, 12)                              # meters sample asynchronously
        keep = rng.random(n) > drop_prob
        t = [t_start + pd.Timedelta(seconds=float(g + offset + rng.uniform(-3, 3))) for g in grid]
        i_meas = np.where(on, i_true + rng.normal(0, tpl.sd_current, n), 0.0)
        p_meas = np.where(on, tpl.power_w * (i_true / tpl.current_a) + rng.normal(0, tpl.sd_power, n), 0.0)
        v_meas = np.round(v_true + rng.normal(0, 0.08, n), 1)
        i_rep = np.where(i_meas < I_FLOOR, 0.0, np.round(i_meas, 3))
        df = pd.DataFrame({
            "time": t, "voltage": v_meas, "current": i_rep,
            "active_power": np.round(np.clip(p_meas, 0, None), 1),
            "apparent_power": np.round(v_meas * i_rep, 1),
            "reactive_power": 0.0, "power_factor": 1.0, "frequency": 50.0, "energy": 0.0,
        })
        frames[node] = df[keep].reset_index(drop=True)
    return frames


def truth_edges(relations: List[Relation]) -> pd.DataFrame:
    """Planted relations as a table, for scoring a learner."""
    rows = []
    for r in relations:
        s, d = TEMPLATES[r.src].node, TEMPLATES[r.dst].node
        rows.append({"kind": r.kind, "src": s, "dst": d, "delay_s": r.delay_s,
                     "jitter_s": r.jitter_s, "prob": r.prob})
    return pd.DataFrame(rows, columns=["kind", "src", "dst", "delay_s", "jitter_s", "prob"])


def compose(devices: List[str], relations: List[Relation], hours: float, seed: int = 0, **kw):
    """Schedule + rendered channels + truth, in one call."""
    span = hours * 3600.0
    sched = schedule(devices, relations, span, seed=seed, **{k: v for k, v in kw.items()
                                                              if k in ("bg_per_hour", "dur_s")})
    frames = render(sched, span, seed=seed, **{k: v for k, v in kw.items()
                                                if k in ("t0", "tz", "r_ohm", "drop_prob")})
    return sched, frames, truth_edges(relations)
