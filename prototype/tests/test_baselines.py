import numpy as np
import pandas as pd

from nsg import baselines, inject


def _aligned(n=300, seed=0):
    r = np.random.default_rng(seed)
    idx = pd.date_range("2026-01-01", periods=n, freq="20s", tz="Asia/Kolkata")
    cols = {}
    for node in ("a", "b"):
        v = 230 + r.normal(0, 0.4, n)
        i = 0.5 + r.normal(0, 0.01, n)
        cols[(node, "voltage")], cols[(node, "current")] = v, i
        cols[(node, "active_power")] = v * i * 0.9 + r.normal(0, 0.2, n)
    df = pd.DataFrame(cols, index=idx)
    df.columns = pd.MultiIndex.from_tuples(df.columns, names=["node", "field"])
    return df


def test_baselines_quiet_on_clean_and_catch_gross_fault():
    al = _aligned()
    for B in (baselines.IsolationBaseline(quantile=0.97), baselines.LinearBaseline(k=8)):
        B.fit(al)
        assert len(B.detect(al)) <= 12
        bad = al.copy()
        bad.loc[bad.index[100:106], ("a", "current")] *= 5
        d = B.detect(bad)
        assert ((d["node"] == "a") & (d["start"] <= bad.index[105]) & (d["end"] >= bad.index[100])).any()
