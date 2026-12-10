#!/usr/bin/env python3
"""
Summarise the per-step timing written by the timedClouds fvModel.

usage:  python3 tools/timing_summary.py <case> [--skip-writes] [--plot]

Reads <case>/postProcessing/*/*/timing.csv and prints
  - total wall time, split into cloud and everything else (gas solve, I/O)
  - cloud share at the end of the run (largest parcel counts)
  - cost per parcel: slope of cloud time vs parcel count (least squares)
  - load imbalance of the cloud: mean of cloudMax / cloudMean
and writes <case>/validation/timing_summary.txt (+ timing.png with --plot,
if matplotlib is available).

Only the standard library is needed for the numbers.
"""
import csv
import glob
import os
import sys


def load(case):
    files = sorted(glob.glob(os.path.join(case, "postProcessing", "*", "*", "timing.csv")))
    if not files:
        sys.exit("no postProcessing/*/*/timing.csv in %s (was the timedClouds fvModel used?)" % case)
    rows = []
    for f in files:                      # restarts write one file per start time
        with open(f) as fh:
            lines = [l for l in fh if not l.startswith("#")]
        for r in csv.DictReader(lines):
            rows.append({k: float(v) for k, v in r.items()})
    rows.sort(key=lambda r: r["timeIndex"])
    return files, rows


def fit(x, y):
    n = len(x)
    if n < 3:
        return float("nan"), float("nan")
    mx, my = sum(x) / n, sum(y) / n
    sxx = sum((a - mx) ** 2 for a in x)
    if sxx == 0:
        return float("nan"), float("nan")
    slope = sum((a - mx) * (b - my) for a, b in zip(x, y)) / sxx
    return slope, my - slope * mx


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    case = args[0] if args else "."
    skip_writes = "--skip-writes" in sys.argv
    files, rows = load(case)
    if skip_writes:
        rows = [r for r in rows if r["writeStep"] == 0]

    wall = sum(r["wallStep"] for r in rows)
    cloud = sum(r["cloudMax"] for r in rows)
    gas = sum(r["gasEst"] for r in rows)
    nmax = max(r["nParcels"] for r in rows)
    late = [r for r in rows if r["nParcels"] >= 0.8 * nmax]
    late_share = sum(r["cloudMax"] for r in late) / max(sum(r["wallStep"] for r in late), 1e-30)
    busy = [r for r in rows if r["nParcels"] > 1000 and r["writeStep"] == 0]
    slope, icpt = fit([r["nParcels"] for r in busy], [r["cloudMax"] for r in busy])
    imb = [r["cloudMax"] / r["cloudMean"] for r in busy if r["cloudMean"] > 0]
    imb_mean = sum(imb) / len(imb) if imb else float("nan")
    rank_share = [r["nParcelsMaxRank"] / r["nParcels"] for r in busy if r["nParcels"] > 0]

    out = []
    out.append("timing files       : " + ", ".join(os.path.relpath(f, case) for f in files))
    out.append("time steps         : %d%s" % (len(rows), "  (write steps excluded)" if skip_writes else ""))
    out.append("simulated time     : %.4g ms" % (rows[-1]["time"] * 1e3))
    out.append("wall time (steps)  : %.0f s = %.2f h" % (wall, wall / 3600))
    out.append("  cloud (max rank) : %.0f s  (%.1f %%)" % (cloud, 100 * cloud / wall))
    out.append("  rest (gas, I/O)  : %.0f s  (%.1f %%)" % (gas, 100 * gas / wall))
    out.append("mean step          : %.3f s   cloud %.3f s" % (wall / len(rows), cloud / len(rows)))
    out.append("peak parcels       : %d" % nmax)
    out.append("cloud share, steps with >= 80 %% of peak parcels: %.1f %%" % (100 * late_share))
    out.append("cloud cost per parcel (slope, steps with > 1000 parcels): %.3g us/parcel/step"
               "  (intercept %.3g s)" % (slope * 1e6, icpt))
    out.append("cloud imbalance, mean cloudMax/cloudMean: %.2f" % imb_mean)
    if rank_share:
        out.append("parcels on the busiest rank, mean share: %.1f %% of all parcels"
                   % (100 * sum(rank_share) / len(rank_share)))
    text = "\n".join(out)
    print(text)

    vdir = os.path.join(case, "validation")
    os.makedirs(vdir, exist_ok=True)
    with open(os.path.join(vdir, "timing_summary.txt"), "w") as fh:
        fh.write(text + "\n")

    if "--plot" in sys.argv:
        try:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
        except ImportError:
            print("matplotlib not available - no plot")
            return
        t = [r["time"] * 1e3 for r in rows]
        fig, ax = plt.subplots(1, 2, figsize=(11, 4))
        ax[0].plot(t, [r["wallStep"] for r in rows], lw=0.8, label="whole step")
        ax[0].plot(t, [r["cloudMax"] for r in rows], lw=0.8, label="cloud (slowest rank)")
        ax[0].plot(t, [r["gasEst"] for r in rows], lw=0.8, label="rest (gas, I/O)")
        ax[0].set_xlabel("simulated time [ms]")
        ax[0].set_ylabel("wall time per step [s]")
        ax[0].legend()
        ax[1].scatter([r["nParcels"] for r in busy], [r["cloudMax"] for r in busy], s=3)
        ax[1].set_xlabel("parcels")
        ax[1].set_ylabel("cloud wall time per step [s]")
        fig.tight_layout()
        fig.savefig(os.path.join(vdir, "timing.png"), dpi=150)
        print("wrote " + os.path.join(vdir, "timing.png"))


if __name__ == "__main__":
    main()
