#!/usr/bin/env python3
"""
Check what the dynamicLagrangian(SI) SGS model did: the dynamic Smagorinsky
coefficient Cs^2 = flm/fmm, read from the decomposed fields of one time.

usage:  python3 sgs_coeff.py <case> <time> [<time> ...]
        e.g. python3 ~/btp/postprocess/sgs_coeff.py . 0.0008 0.0015

The run starts every cell at flm/fmm = 0.028 (= Cs^2 of standard Smagorinsky).
Where the gas is sheared (large fmm) the ratio should move away from 0.028; in
still gas it stays there. The script prints Cs^2 percentiles for all cells and
for the most sheared cells, plus the share of cells still at the start value.
Reads processor*/<time>/{flm,fmm}, ascii or ascii.gz; needs only numpy.
"""
import glob
import gzip
import os
import re
import sys

import numpy as np


def read_internal(path):
    """internalField of an ascii OpenFOAM volScalarField (plain or .gz)"""
    if not os.path.exists(path) and os.path.exists(path + ".gz"):
        path = path + ".gz"
    op = gzip.open if path.endswith(".gz") else open
    with op(path, "rt") as fh:
        text = fh.read()
    m = re.search(r"internalField\s+uniform\s+([^;]+);", text)
    if m:
        return None, float(m.group(1))
    m = re.search(r"internalField\s+nonuniform\s+List<scalar>\s*(\d+)\s*\(", text)
    if not m:
        sys.exit("cannot read internalField of %s (binary format?)" % path)
    n = int(m.group(1))
    end = text.index(")", m.end())
    vals = np.array(text[m.end():end].split(), dtype=float)
    if vals.size != n:
        sys.exit("%s: expected %d values, read %d" % (path, n, vals.size))
    return vals, None


def gather(case, time, name):
    procs = sorted(glob.glob(os.path.join(case, "processor*")),
                   key=lambda p: int(re.sub(r"\D", "", os.path.basename(p))))
    if not procs:
        procs = [case]
    parts = []
    for p in procs:
        d = os.path.join(p, time)
        if not os.path.isdir(d):
            sys.exit("no time folder %s" % d)
        v, u = read_internal(os.path.join(d, name))
        if v is None:
            v2, _ = read_internal(os.path.join(d, "p"))
            v = np.full(v2.size, u)
        parts.append(v)
    return np.concatenate(parts)


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    case = sys.argv[1]
    for time in sys.argv[2:]:
        flm = gather(case, time, "flm")
        fmm = gather(case, time, "fmm")
        cs2 = flm / np.maximum(fmm, 1e-300)
        start = np.isclose(cs2, 0.028, rtol=1e-3)
        q = lambda a: " ".join("%.3g" % x for x in np.percentile(a, [5, 25, 50, 75, 95]))
        top = fmm >= np.percentile(fmm, 99)          # 1 % most sheared cells
        print("time %s: %d cells" % (time, cs2.size))
        print("  cells still at the start value 0.028: %.1f %%" % (100.0 * start.mean()))
        print("  Cs^2 percentiles 5/25/50/75/95, all cells       : %s" % q(cs2))
        print("  Cs^2 percentiles 5/25/50/75/95, top 1 %% by fmm  : %s" % q(cs2[top]))
        print("  Cs (sqrt of median), top 1 %%                   : %.3f  (standard Smagorinsky 0.167)"
              % np.sqrt(max(np.median(cs2[top]), 0.0)))
        print("  cells with Cs^2 = 0 (flm clipped at 0)         : %.1f %%" % (100.0 * (flm <= 0).mean()))


if __name__ == "__main__":
    main()
