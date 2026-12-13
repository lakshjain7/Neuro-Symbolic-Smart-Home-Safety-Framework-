"""Shrink AMPds2 electricity files so they fit through a 10 MB upload limit.

Run on your own computer, in the folder that holds the unzipped Electricity_*.csv files:
    python tools/ampds_to_states.py <folder with Electricity_*E.csv> [out_folder]

Writes two small files:
  ampds_states_5min.csv.gz   (gzip, about 1 MB) one row per 5 minutes; one 0/1 column per device (ON = above its own threshold)
  ampds_devices.csv       per device: idle watts, high watts, ON threshold, median watts and power factor while ON

ON rule per device: idle = 5th percentile of P, high = 95th percentile; ON if P > idle + 0.25 * (high - idle), at least 5 W above idle.
"""
import os, sys, glob
import numpy as np
import pandas as pd

def read_one(path):
    head = pd.read_csv(path, nrows=2)
    cols = {c.lower(): c for c in head.columns}
    print(f"  columns: {list(head.columns)}")
    tcol = next((cols[k] for k in cols if k in ("unix_ts", "ts", "timestamp", "time", "datetime", "date")), head.columns[0])
    pcol = cols.get("p") or next(c for c in head.columns if c.lower().startswith("p") and c.lower() not in ("pt",))
    pf = cols.get("apf") or cols.get("dpf")
    use = [tcol, pcol] + ([pf] if pf else [])
    d = pd.read_csv(path, usecols=use)
    t = d[tcol]
    ts = pd.to_datetime(t, unit="s", utc=True) if np.issubdtype(t.dtype, np.number) else pd.to_datetime(t, utc=True)
    return pd.DataFrame({"P": d[pcol].astype(float).to_numpy(), "PF": d[pf].astype(float).to_numpy() if pf else np.nan}, index=ts)

def main(folder, out=None):
    out = out or folder
    files = sorted(glob.glob(os.path.join(folder, "Electricity_*E.csv")))
    files = [f for f in files if not f.endswith(("Electricity_Monthly.csv", "Electricity_Billing.csv"))]
    if not files: sys.exit("no Electricity_*E.csv files found in " + folder)
    states, info = {}, []
    for f in files:
        name = os.path.basename(f)[len("Electricity_"):-4]
        print(name, f)
        d = read_one(f)
        idle, high = np.nanpercentile(d.P, 5), np.nanpercentile(d.P, 95)
        thr = idle + max(5.0, 0.25 * (high - idle))
        on = (d.P > thr)
        s = on.astype(float).where(d.P.notna()).resample("5min").mean()
        states[name] = (s >= 0.5).astype("int8").where(s.notna())
        info.append({"device": name, "rows": len(d), "idle_w": round(idle, 2), "high_w": round(high, 2), "on_threshold_w": round(thr, 2),
                     "median_on_w": round(float(d.P[on].median()), 1) if on.any() else np.nan,
                     "median_on_pf": round(float(d.PF[on].median()), 3) if on.any() else np.nan,
                     "fraction_on": round(float(on.mean()), 4)})
    S = pd.DataFrame(states); S.insert(0, "unix_ts", ((S.index - pd.Timestamp("1970-01-01", tz="UTC")).total_seconds()).astype("int64"))
    S.index.name = None
    S.to_csv(os.path.join(out, "ampds_states_5min.csv.gz"), index=False, compression="gzip")
    pd.DataFrame(info).to_csv(os.path.join(out, "ampds_devices.csv"), index=False)
    print(pd.DataFrame(info).to_string(index=False))
    for n in ("ampds_states_5min.csv.gz", "ampds_devices.csv"):
        print(n, round(os.path.getsize(os.path.join(out, n)) / 1e6, 2), "MB")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
