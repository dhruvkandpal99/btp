# BTP – ECN Spray G3 in OpenFOAM v14 (baseline for PINN spray surrogate)

Main work: **`lien_les/`**, the LES of ECN Spray G3 (Lien et al. 2024 setup) run on PARAM Ganga.
`rans/` is the earlier RANS baseline, kept as a side reference.

| Folder | What |
|---|---|
| `lien_les/` | **main**: LES case (`case_LES/`), our OpenFOAM library `liblienSpray` (`lib/lienSpray/`), Ganga scripts (`ganga/`); see `lien_les/README.md` |
| `postprocess/` | `g3_validate.py` (ECN/Lien-style penetration, liquid mass ratio, RMSD) + ECN G3 data as CSV; used by both cases |
| `report/` | report and slides |
| `rans/case_G3/` | side: RANS (k-epsilon) baseline, runs on the laptop; see `rans/case_G3/README.md` |

The original first attempt (`code/`) was removed on 16 Dec 2026; it is in git history (commit `0de791e`).

Only code is tracked; results, mesh, logs, papers and raw ECN `.mat` files are ignored (`.gitignore`).

RANS quick start (laptop; never run inside the repo, copy the case out first):

```sh
cd rans/case_G3
./Allrun smoke          # quick dictionary check
./Allrun 4              # full run
python3 ../../postprocess/g3_validate.py . --label "M1 Cd0.60"
```
