#!/usr/bin/env python3
"""
Energy check of a finished LES run (closed box: nothing should cool or lose pressure).

    python3 energy_check.py <case> [--pmin 0.99] [--tcold 250]

Reads p and T of every written time and the cell volumes 0/Vc (foamPostProcess
-func writeCellVolumes -time 0; OpenFOAM v14 names the file Vc, older versions V). Prints, per time, the volume-average pressure and temperature,
the highest pressure, the coldest cell and the number of cells below --tcold.
PASS = every volume-average pressure >= pmin bar, no cell below tcold, and written fields
up to at least 1.5 ms. Exit code 0 = PASS, 1 = FAIL. Needs only numpy.
"""
import argparse, gzip, os, re, sys
import numpy as np


def field(case, t, name):
    base = os.path.join(case, t, name)
    for path, op in ((base, open), (base + ".gz", gzip.open)):
        if os.path.exists(path):
            with op(path, "rt") as fh:
                txt = fh.read()
            m = re.search(r"internalField\s+uniform\s+([^;]+);", txt)
            if m:
                return float(m.group(1))
            m = re.search(r"internalField\s+nonuniform\s+List<scalar>\s*(\d+)\s*\(", txt)
            if not m:
                sys.exit("cannot read internalField in " + path)
            a = np.array(txt[m.end():txt.index(")", m.end())].split(), dtype=float)
            if a.size != int(m.group(1)):
                sys.exit("%s: expected %s values, found %d" % (path, m.group(1), a.size))
            return a
    return None


ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("case")
ap.add_argument("--pmin", type=float, default=0.99, help="lowest allowed box-average pressure [bar]")
ap.add_argument("--tcold", type=float, default=250.0, help="cells below this temperature [K] fail the run")
ap.add_argument("--tend", type=float, default=1.5, help="fields must reach this time [ms]")
a = ap.parse_args()

V = field(a.case, "0", "Vc")
if V is None:
    V = field(a.case, "0", "V")
if V is None:
    sys.exit("FAIL: not checked, no 0/Vc: run  foamPostProcess -func writeCellVolumes -time 0  first")
times = sorted((d for d in os.listdir(a.case) if re.fullmatch(r"[0-9.eE+-]+", d)
                and re.search(r"\d", d) and float(d) > 0), key=float)
print("time_ms,p_mean_bar,T_mean_K,p_max_bar,T_min_K,cells_below_%gK" % a.tcold)
pm, cold, last = [], 0, 0.0
for t in times:
    p, T = field(a.case, t, "p"), field(a.case, t, "T")
    if p is None or T is None:
        continue
    w = np.broadcast_to(V, np.broadcast(p, T, V).shape)
    pbar = np.average(np.broadcast_to(p, w.shape), weights=w) / 1e5
    n = int(np.sum(T < a.tcold))
    print("%.3f,%.4f,%.2f,%.4f,%.1f,%d" % (float(t) * 1e3, pbar,
          np.average(np.broadcast_to(T, w.shape), weights=w), np.max(p) / 1e5, np.min(T), n), flush=True)
    pm.append(pbar); cold = max(cold, n); last = float(t) * 1e3
if not pm:
    sys.exit("no written p and T fields found (was reconstructPar run?)")
ok = min(pm) >= a.pmin and cold == 0 and last >= a.tend - 1e-6
print("# %s: lowest box pressure %.4f bar (limit %g), most cells below %g K: %d, last time %.2f ms"
      % ("PASS" if ok else "FAIL", min(pm), a.pmin, a.tcold, cold, last))
sys.exit(0 if ok else 1)
