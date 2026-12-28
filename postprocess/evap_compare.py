#!/usr/bin/env python3
"""
Compare evaporation models: python3 evap_compare.py <stock run> <run> [<run> ...]
Reads validation/sim_metrics.csv of each run (g3_validate.py). The first run is the reference.
A change counts as real only if it is larger than the noise, about twice the difference between two level-1
runs that differ only by random seed (les_L1_pdv_euler, les_L1_eu_pdv_s1, Dec 2026). Only numpy.
"""
import os, sys
import numpy as np

# column, label, factor, noise. Widths jump from write to write, so their noise is large (w35: largest
# seed difference at any time).
COLS = [("liquid_mass_ratio", "liquid left [% of injected]", 100.0, 0.3),
        ("liq_pen_plv_mm", "liquid penetration [mm]", 1.0, 2.5),
        ("vap_pen_combined_mm", "vapour penetration [mm]", 1.0, 2.5),
        ("w25_mm", "liquid width at 25 mm [mm]", 1.0, 4.0),
        ("w35_mm", "liquid width at 35 mm [mm]", 1.0, 10.0),
        ("D32_um", "mean drop size D32 [um]", 1.0, 0.05)]
TIMES = (0.4, 0.8, 1.2, 1.5)


def load(run):
    d = np.genfromtxt(os.path.join(run, "validation", "sim_metrics.csv"), delimiter=",", names=True)
    if d["time_ms"].max() < 1.49:
        print("WARNING: %s stops at %.2f ms" % (run, d["time_ms"].max()))
    return d


def at(d, col, t):
    i = int(np.argmin(abs(d["time_ms"] - t)))
    return d[col][i] if abs(d["time_ms"][i] - t) < 0.02 else np.nan


runs = sys.argv[1:]
if len(runs) < 2:
    sys.exit(__doc__)
data = [load(r) for r in runs]
print("reference: " + runs[0])
for col, label, f, noise in COLS:
    print("\n%s   (seed noise about +-%.1f)" % (label, noise))
    print("  %-34s" % "time [ms]" + "".join("%16.1f" % t for t in TIMES))
    ref = [f*at(data[0], col, t) for t in TIMES]
    print("  %-34s" % os.path.basename(runs[0].rstrip("/")) + "".join("%16.1f" % v for v in ref))
    for r, d in zip(runs[1:], data[1:]):
        cells = ""
        for t, v0 in zip(TIMES, ref):
            v = f*at(d, col, t)
            cells += "%16s" % ("%.1f (%+.1f)%s" % (v, v - v0, "*" if abs(v - v0) > noise else " "))
        print("  %-34s" % os.path.basename(r.rstrip("/")) + cells)
print("\n* = larger than the seed noise. Liquid left at 0.8 ms (end of injection): Lien et al. 2024 about 45 %.")
