"""Time-of-day context: is this combination of active zones normal *at this hour*?

A pattern alone is not an anomaly: fan + light is normal in the evening and unusual at
03:00. The model learns how often each combination of ON zones occurs at each hour and
reports the surprise  S = -log P(combination | hour)  of what it now sees.

    P(c | h) = ( sum_b K(h, b) N[b, c] + alpha ) / ( sum_b K(h, b) N[b] + alpha * |C| )

N[b, c] is the time spent in combination c during hour-bin b of the day. K is a circular
Gaussian kernel over the clock, so neighbouring hours share their counts (this is the
interpolation: an hour with little data borrows from the hours around it) and midnight
joins 23:59 to 00:00. alpha is Laplace smoothing so an unseen combination has a small,
non-zero probability instead of an infinite surprise.

Also here: ``device_class`` assigns a load class from its signature (power, power factor),
so that a context rule can be written for a class ("motor + small switch-mode supply at
night") instead of for one named appliance.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------- classes
CLASS_SMPS = "smps_small"      # phone charger, speaker, LED driver: low power, pf about 0.5-0.6
CLASS_MOTOR = "motor"          # mixer, fan, pump: tens to hundreds of W, pf about 0.6-0.95
CLASS_RESISTIVE = "resistive"  # kettle, heater, incandescent lamp: pf about 1


def device_class(p_on_w: float, pf: float) -> str:
    """Nearest load class for an ON step of size p_on_w at power factor pf."""
    if not np.isfinite(p_on_w) or not np.isfinite(pf):
        return "unknown"
    if pf >= 0.97 and p_on_w >= 100.0:
        return CLASS_RESISTIVE
    if p_on_w >= 50.0 and pf < 0.97:
        return CLASS_MOTOR
    if p_on_w < 50.0:
        return CLASS_SMPS
    return "unknown"


def classify_nodes(ev: pd.DataFrame) -> Dict[str, str]:
    """Class of each node from the median of its ON steps."""
    out: Dict[str, str] = {}
    on = ev[(ev["kind"] == "step") & (ev["direction"] == "on")]
    for node, g in on.groupby("node"):
        out[node] = device_class(float(g["dP"].median()), float(g["pf_est"].median()))
    return out


# ---------------------------------------------------------------------------- the model
def circular_kernel(n_bins: int, bandwidth_h: float) -> np.ndarray:
    """K[i, j] = exp(-0.5 (d_ij / bandwidth)^2), d = circular distance in hours."""
    hours = (np.arange(n_bins) + 0.5) * 24.0 / n_bins
    d = np.abs(hours[:, None] - hours[None, :])
    d = np.minimum(d, 24.0 - d)
    return np.exp(-0.5 * (d / max(bandwidth_h, 1e-6)) ** 2)


class ContextModel:
    """Hour-conditioned categorical model over combinations of ON zones."""

    def __init__(self, n_zones: int, bandwidth_h: float = 1.0, alpha: float = 0.5, n_bins: int = 48):
        self.n_zones, self.bandwidth_h, self.alpha, self.n_bins = n_zones, bandwidth_h, alpha, n_bins
        self.n_combos = 2 ** n_zones
        self.K = circular_kernel(n_bins, bandwidth_h)
        self.N = np.zeros((n_bins, self.n_combos))
        self.threshold_: Optional[float] = None

    # a combination is a bit mask over zones: bit i set = zone i ON
    @staticmethod
    def code(states: np.ndarray) -> np.ndarray:
        states = np.asarray(states, dtype=int)
        return (states * (1 << np.arange(states.shape[1]))[None, :]).sum(axis=1)

    def _bin(self, hour: np.ndarray) -> np.ndarray:
        return np.minimum((np.asarray(hour) % 24.0 * self.n_bins / 24.0).astype(int), self.n_bins - 1)

    def fit(self, hour: Sequence[float], states: np.ndarray, weight: Optional[np.ndarray] = None) -> "ContextModel":
        b, c = self._bin(np.asarray(hour, float)), self.code(states)
        w = np.ones(len(b)) if weight is None else np.asarray(weight, float)
        np.add.at(self.N, (b, c), w)
        return self

    def prob(self, hour: Sequence[float], states: np.ndarray) -> np.ndarray:
        b, c = self._bin(np.asarray(hour, float)), self.code(states)
        smoothed = self.K @ self.N                      # (bins, combos): neighbours share counts
        p = (smoothed + self.alpha) / (smoothed.sum(axis=1, keepdims=True) + self.alpha * self.n_combos)
        return p[b, c]

    def surprise(self, hour, states) -> np.ndarray:
        return -np.log(self.prob(hour, states))

    def calibrate(self, hour, states, quantile: float = 0.999) -> float:
        """Alarm threshold: a high quantile of surprise over (clean) training data."""
        self.threshold_ = float(np.quantile(self.surprise(hour, states), quantile))
        return self.threshold_

    def flag(self, hour, states, min_run: int = 3) -> np.ndarray:
        """Boolean per sample; an alarm needs ``min_run`` consecutive samples above threshold."""
        if self.threshold_ is None:
            raise RuntimeError("calibrate() first")
        above = self.surprise(hour, states) > self.threshold_
        out = np.zeros(len(above), bool)
        i = 0
        while i < len(above):
            if above[i]:
                j = i
                while j + 1 < len(above) and above[j + 1]:
                    j += 1
                if j - i + 1 >= min_run:
                    out[i:j + 1] = True
                i = j + 1
            else:
                i += 1
        return out


class GlobalModel(ContextModel):
    """Context-free baseline: P(c) ignoring the hour (one bin)."""

    def __init__(self, n_zones: int, alpha: float = 0.5):
        super().__init__(n_zones, bandwidth_h=1e6, alpha=alpha, n_bins=1)

    def _bin(self, hour):
        return np.zeros(len(np.asarray(hour)), dtype=int)


# ---------------------------------------------------------------------------- state sampling
def zone_states(ev: pd.DataFrame, nodes: List[str], t0: pd.Timestamp, t1: pd.Timestamp, step_s: float = 60.0):
    """On/off state of every node on a regular grid, from step events (hour of day and states)."""
    from .relations import state_intervals
    grid = pd.date_range(t0, t1, freq=f"{int(step_s)}s")
    states = np.zeros((len(grid), len(nodes)), dtype=int)
    secs = (grid - t0).total_seconds().to_numpy()
    for k, n in enumerate(nodes):
        for a, b in state_intervals(ev, n, t0, t1):
            states[(secs >= a) & (secs < b), k] = 1
    hour = grid.hour.to_numpy() + grid.minute.to_numpy() / 60.0
    return grid, hour, states


def simulate_household(days: int, seed: int = 0, step_min: int = 5) -> Tuple[np.ndarray, np.ndarray]:
    """[composed] A three-zone household with a day/night routine.

    zone 0 'light-like' (small switch-mode load): on in the evening and morning, rarely at night
    zone 1 'fan-like'   (motor load): on most of the day and through the night
    zone 2 'charger'    (small switch-mode load): on at random, any hour
    State persists with probability 0.8 per step, otherwise it is re-drawn from the hour's rate.
    Returns (hour, states) at ``step_min`` resolution.
    """
    r = np.random.default_rng(seed)
    n = days * 24 * 60 // step_min
    hour = (np.arange(n) * step_min / 60.0) % 24.0
    rate = np.zeros((n, 3))
    day = (hour >= 7) & (hour < 22)
    rate[:, 0] = np.where(day, 0.70, 0.02)      # light: off at night (22:00-07:00)
    rate[:, 1] = np.where(day, 0.80, 0.70)      # fan: on day and night
    rate[:, 2] = 0.20
    s = np.zeros((n, 3), dtype=int)
    s[0] = (r.random(3) < rate[0]).astype(int)
    for t in range(1, n):
        redraw = r.random(3) > 0.8
        s[t] = np.where(redraw, (r.random(3) < rate[t]).astype(int), s[t - 1])
    return hour, s
