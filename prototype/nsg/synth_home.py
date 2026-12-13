"""[synthetic] A larger synthetic home for the graph transformer: 8 devices, 2 circuits (zones), minute resolution.

Everything here is generated, so every number derived from it must be tagged "synthetic benchmark".
Ground truth is known exactly: which device each injected anomaly hits and of which kind.

World: each device has a power level, a power factor and a habit (hours when it may start). Devices on one circuit
share a supply voltage that sags with their total current, V = V0 - R * sum(I). Three relations are planted:
kettle -> mixer (same circuit), tv -> fan (same circuit), laptop -> charger (ACROSS circuits).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple

import numpy as np

NAMES = ["charger", "lamp", "tv", "fan", "kettle", "mixer", "laptop", "speaker"]
ZONE = np.array([0, 0, 0, 0, 1, 1, 1, 1])
POWER = np.array([10.0, 12.0, 90.0, 45.0, 1500.0, 350.0, 55.0, 10.0])
PF = np.array([0.6, 0.98, 0.93, 0.85, 1.0, 0.8, 0.65, 0.6])
DUR = np.array([90, 90, 40, 120, 5, 6, 60, 60])
# hours (start..end, may wrap midnight) in which a session may start, and expected sessions per day
HABIT = [((22, 6), 2.0), ((18, 23), 2.0), ((19, 23), 3.0), ((11, 16), 2.0), ((6, 21), 4.0), ((7, 21), 2.0), ((9, 18), 3.0), ((17, 22), 2.0)]
RELATIONS = [(4, 5, 3, 1, 0.9), (2, 3, 3, 1, 0.8), (6, 0, 5, 1, 0.85)]   # src, dst, delay_min, jitter_min, prob
V0, R_SAG = 232.0, 0.5
N = len(NAMES)


def _in_hours(h: np.ndarray, a: int, b: int) -> np.ndarray:
    return (h >= a) & (h < b) if a < b else (h >= a) | (h < b)


def habit_rate(d: int, hours: np.ndarray) -> np.ndarray:
    """Probability per minute that device d starts a session at these hours."""
    (a, b), per_day = HABIT[d]
    span = (b - a) % 24 or 24
    return np.where(_in_hours(hours, a, b), per_day / (span * 60.0), 0.0)


@dataclass
class Home:
    on: np.ndarray        # [S,N] bool
    P: np.ndarray         # [S,N] watts as measured
    V: np.ndarray         # [S,N] volts as measured
    I: np.ndarray         # [S,N] amps as measured
    hour: np.ndarray      # [S] hour of day (float)


def simulate(days: int, seed: int) -> Home:
    rng = np.random.default_rng(seed)
    S = days * 1440
    t = np.arange(S)
    hour = (t // 60) % 24
    on = np.zeros((S, N), bool)
    rel_from = {s: (d_, dl, j, p) for s, d_, dl, j, p in RELATIONS}
    forced: Dict[int, List[int]] = {i: [] for i in range(N)}
    for s in range(S):
        for d in range(N):
            if on[s, d]:
                continue
            start = forced[d] and forced[d][0] <= s
            if start:
                forced[d] = [x for x in forced[d] if x > s]
            elif rng.random() < habit_rate(d, np.array([hour[s]]))[0]:
                start = True
            if start:
                dur = max(2, int(rng.normal(DUR[d], DUR[d] * 0.25)))
                on[s:s + dur, d] = True
                if d in rel_from and rng.random() < rel_from[d][3]:
                    dst, dl, j, _ = rel_from[d]
                    forced[dst].append(s + max(1, int(rng.normal(dl, j))))
    Pn = on * POWER + rng.normal(0, 1, (S, N)) * (0.015 * POWER + 0.1) * on + rng.normal(0, 0.1, (S, N)) * ~on
    Pn = np.clip(Pn, 0, None)
    Vsup = np.zeros((S, N)); Iz = np.zeros((S, 2))
    for z in (0, 1):
        Iz[:, z] = (on[:, ZONE == z] * POWER[ZONE == z] / (V0 * PF[ZONE == z])).sum(1)
    for d in range(N):
        Vsup[:, d] = V0 - R_SAG * Iz[:, ZONE[d]]
    offs = rng.normal(0, 0.3, N)
    V = Vsup + offs + rng.normal(0, 0.15, (S, N))
    I = Pn / (V * PF) * (1 + rng.normal(0, 0.01, (S, N))) * on
    return Home(on, Pn, V, I, hour.astype(float))


@dataclass
class Anomaly:
    kind: str
    node: int
    start: int
    length: int


KINDS = ["stuck_voltage", "gain_drift", "data_spike", "wrong_hour", "missing_follower"]


def inject(home: Home, lo: int, hi: int, per_kind: int, seed: int) -> Tuple[Home, List[Anomaly]]:
    """Inject anomalies between steps lo and hi on a copy. Returns (home, list)."""
    rng = np.random.default_rng(seed)
    h = Home(home.on.copy(), home.P.copy(), home.V.copy(), home.I.copy(), home.hour)
    anoms: List[Anomaly] = []
    taken = np.zeros(len(h.P), bool)

    def free(a, b):
        return a >= lo + 20 and b < hi - 20 and not taken[a - 15:b + 15].any()

    def mark(k, n, a, ln):
        taken[a:a + ln] = True; anoms.append(Anomaly(k, n, a, ln))

    for kind in KINDS:
        done, tries = 0, 0
        while done < per_kind and tries < 4000:
            tries += 1
            n = int(rng.integers(N)); a = int(rng.integers(lo + 30, hi - 60))
            if kind == "stuck_voltage" and free(a, a + 25):
                h.V[a:a + 25, n] = h.V[a, n]; mark(kind, n, a, 25); done += 1
            elif kind == "gain_drift" and free(a, a + 30) and h.on[a:a + 30, n].all():
                h.P[a:a + 30, n] *= 1.35; mark(kind, n, a, 30); done += 1
            elif kind == "data_spike" and free(a, a + 2):
                h.P[a, n] += 200.0 if POWER[n] < 500 else 1500.0; mark(kind, n, a, 1); done += 1
            elif kind == "wrong_hour" and free(a, a + 25) and habit_rate(n, h.hour[a:a + 25]).max() == 0 and not h.on[a - 5:a + 30, n].any():
                lvl = POWER[n]
                h.P[a:a + 25, n] = lvl + rng.normal(0, 0.015 * lvl + 0.1, 25)
                h.I[a:a + 25, n] = h.P[a:a + 25, n] / (h.V[a:a + 25, n] * PF[n]); mark(kind, n, a, 25); done += 1
            elif kind == "missing_follower":
                src, dst, dl, _, _ = RELATIONS[int(rng.integers(len(RELATIONS)))]
                s0 = np.flatnonzero((~h.on[a - 1:hi - 40, src]) & h.on[a:hi - 39, src]) + a   # onsets of src
                if len(s0) == 0:
                    continue
                s = int(s0[0]); b0 = s + dl - 2
                seg = h.on[b0:b0 + 12, dst]
                if seg.any() and not h.on[b0 - 1, dst] and free(s, s + dl + 12):
                    j = b0 + int(np.argmax(seg)); e = j
                    while e < len(h.on) and h.on[e, dst]:
                        e += 1
                    h.P[j:e, dst] = 0.1; h.I[j:e, dst] = 0.0
                    mark(kind, dst, j, 6); done += 1
    return h, sorted(anoms, key=lambda x: x.start)
