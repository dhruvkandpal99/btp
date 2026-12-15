# lien_les — ECN Spray G3 with Lien et al. 2024's LES setup (OpenFOAM v14)

Goal: get as close as stock OpenFOAM v14 allows to Lien et al., *Fuel* 357 (2024) 129708 (G3 condition), with per-step timing built in so the same runs are the CPU baseline for the PINN.

```
lien_les/
├── lib/lienSpray/            custom library liblienSpray.so
│   ├── Allwmake              generate + compile
│   ├── generate.py           makes breakup/ and Make/ from the sourced OpenFOAM tree
│   └── timedClouds/          fvModel = stock "clouds" + wall-clock timing per step
├── case_LES/                 the LES case (copy of rans/case_G3 with LES changes)
│   ├── Allrun                MESH_LEVEL=0..3 ./Allrun [N | smoke | mesh]
│   ├── system/refineMeshDict.r1, .r2, .r3   mesh ladder
│   └── tools/make_cloudProperties.py, timing_summary.py
└── ganga/                    PARAM Ganga: env.sh, build and job scripts
```

## Build and run

Laptop (WSL2) or Ganga, with OpenFOAM-14 sourced:

```bash
cd ~/btp/lien_les/lib/lienSpray && ./Allwmake          # -> $FOAM_USER_LIBBIN/liblienSpray.so
cd <run folder> && MESH_LEVEL=0 ./Allrun smoke          # 2 us serial check
```

On Ganga. Builds run as normal sbatch jobs: a conda environment brings its own compilers, C headers, flex and Open MPI, because the compute nodes have no C system headers.

```bash
bash ~/btp/lien_les/ganga/make_conda_env.sh            # once, login node: download only (~1-2 GB)
sbatch ~/btp/lien_les/ganga/test_compile.sh            # 5 min: compute node compiles? expect "ALL OK"
sbatch ~/btp/lien_les/ganga/build_openfoam14.sh        # ~1 h on 48 cores (clone steps in the script header)
sbatch ~/btp/lien_les/ganga/build_lienSpray.sh
~/btp/lien_les/ganga/new_run.sh les_L1                 # /scratch/$USER/runs/les_L1
cd /scratch/$USER/runs/les_L1
sbatch --export=ALL,MESH_LEVEL=1 -p mini -N 1 ~/btp/lien_les/ganga/run_les.sh
```

If `./Allrun` says "permission denied" after `git archive`, run `sh Allrun` or commit with `git add --chmod=+x lien_les/case_LES/Allrun`.

## Files

| File | What it does |
|---|---|
| `lib/lienSpray/generate.py` | Finds `ReitzKHRT.{H,C}` in `$FOAM_SRC`, makes two renamed copies with checked edits: **safeKHRT** (guard for a parcel at rest: `if (Urmag < vSmall \|\| mag(U) < vSmall) return false;`) and **lienKHRT** (same guard + B0, B1, CRT from Lien Eqs. 33–35 per parcel). Also copies v14's `dynamicLagrangian` LES model as **dynamicLagrangianSI** with `flm`, `fmm` read in m^4/s^4 instead of dimensionless (the stock model fails its own dimension check on step 1). Writes the registration files and `Make/files`, `Make/options` from the same tree. Stops with an error if the source is not as expected. |
| `lib/lienSpray/timedClouds/` | fvModel `timedClouds`: derived from v14 `fv::clouds`, overrides `correct()`, times the cloud update with `std::chrono::steady_clock`, writes `postProcessing/clouds/<t0>/timing.csv` (one row per step: wall time of the step, cloud time max/mean/min over ranks, rest, parcels total and on the busiest rank, write flag). Optional `seed N`: advances the spray cloud's random generator by N×10⁶ samples at start (v14 hard-wires seed 0, so repeats are otherwise identical); set by `SEED=N` in Allrun. Changes injection directions/positions; the drop-size sequence has its own generator and stays the same. |
| `lib/lienSpray/Allwmake` | `generate.py` then `wmake`. |
| `case_LES/Allrun` | blockMesh (1 mm) → `refineMesh` r1…r`MESH_LEVEL` → checkMesh → decomposePar (sets `numberOfSubdomains` from N) → `mpirun $MPIRUN_FLAGS foamRun` → reconstructPar, cell centres, VTK, timing summary. `mesh` mode stops after meshing and writes `0/V` for viewing. |
| `case_LES/constant/dynamicMeshDict` | run-time load balancing (`loadBalancer`, every 20 steps if the busiest rank is > 10 % above the mean; cloud CPU load from `cpuLoad true;` in cloudProperties). **Off by default** (`LOAD_BALANCE=1` to switch on): at level 1 it made the run 31 % slower (lb_test_L1z). Allrun sets `distributor` in `decomposeParDict` to an installed parallel method (zoltan, ptscotch or parMetis; `DISTRIBUTOR=` forces one). Needs the empty `internal` patch in blockMeshDict. Added 12 Dec 2026. |
| `case_LES/constant/momentumTransport` | LES, Smagorinsky (fixed constants, professor 12 Dec 2026), `cubeRootVol`. `SGS=WALE` for WALE (les_L1_v2); `SGS=dynamicLagrangianSI` switches to dynamic Smagorinsky (Knudsen et al. 2015; from liblienSpray, fields `0/flm`, `0/fmm` in m^4/s^4); tested 12 Dec, same spray, 13 % slower. Stock `dynamicLagrangian` cannot run in v14 (unit bug). |
| `case_LES/constant/fvModels` | `timedClouds` instead of `clouds`. |
| `case_LES/system/fvSchemes` | `backward` in time, TVD `limitedLinearV` for U and `limitedLinear` for K, h, Yi (LUST + linear K was unstable at the nozzle on level 1). |
| `case_LES/system/fvSolution` | as rans/case_G3 plus `Final` solvers with `relTol 0`. |
| `case_LES/system/controlDict` | as rans/case_G3, `writeInterval 1e-4` (16 frames) to keep 14 M-cell output manageable. |
| `case_LES/0/nut` | Spalding wall function (needs no k). Other 0/ files unchanged. |
| `case_LES/tools/make_cloudProperties.py` | rans/case_G3's generator; defaults now `breakup lienKHRT`, `dispersion none`; adds `safeKHRT`/`lienKHRT` coefficient blocks. |
| `case_LES/tools/mesh_snapshots.py` | mesh pictures and numbers for the report, the same for every level: `pvbatch tools/mesh_snapshots.py . --label L1` (run automatically by `./Allrun mesh` when `pvbatch` is found) → `validation/mesh/`: side_full.png, side_nozzle.png, top_z5mm.png (coloured by cell size, mm axes), mesh_stats.txt (checkMesh numbers + cells per size class), mesh_view.pvsm (File → Load State in ParaView). |
| `case_LES/tools/timing_summary.py` | totals, cloud share, µs per parcel per step (fit), imbalance → `validation/timing_summary.txt` (`--plot` → `timing.png`). |
| `ganga/env.sh` | conda env `of14` (gcc/g++ 11 + sysroot with the C headers, flex, bison, make, zlib, Open MPI 4.1) + OpenFOAM-14 bashrc. Used for building and for every run. |
| `ganga/build_openfoam14.sh` | ThirdParty (Scotch) + OpenFOAM `Allwmake -j 48` as an sbatch job on a mini node. |
| `ganga/build_lienSpray.sh` | builds the library (sbatch, 8 cores, 30 min limit). |
| `ganga/make_conda_env.sh` | once, on the login node: installs Miniforge in `~/miniforge3` and creates the env `of14`; picks the sysroot (2.17 or 2.28) from the node's glibc. |
| `ganga/test_compile.sh` | 5-minute sbatch check: C, C++, flex, zlib and MPI compile and run on a compute node; lists Open MPI's network transports. |
| `ganga/new_run.sh` | clean run folder on `/scratch` from the committed case (`git archive`), records the repo commit. |
| `ganga/run_les.sh` | job script: `--exclusive`, `--bind-to core`, runs Allrun with `$SLURM_NTASKS`. |

## Mesh ladder

Base: rans/case_G3's blockMesh M1 (100 mm cube, 1 mm core, graded edges, 762 k cells). Each level halves the cells inside a cylinder on the injector axis. Counts are estimates; `checkMesh` gives the real number.

| Level | Cylinder (radius, depth) | Finest cell | Cells (est.) | Ganga |
|---|---|---|---|---|
| 0 | — | 1.0 mm | 0.76 M | smoke tests |
| 1 | r1: 40 mm, 0 → −80 mm | 0.5 mm | 3.6 M | mini, 48 ranks |
| 2 | + r2: 30 mm, 0 → −60 mm | 0.25 mm | 13.1 M | small, 6 nodes (288) |
| 3 | + r3: 8 mm, 0 → −12 mm | 0.125 mm | 14.2 M | small, 6 nodes (288) |

## Parameters vs Lien et al. 2024

| Item | Lien 2024 | This case | Note |
|---|---|---|---|
| Code | OpenFOAM v2012 (ESI) + own library | OpenFOAM v14 (.org) + liblienSpray | |
| Domain | 100 mm cube | 100 mm cube | same |
| Mesh | static, 1 mm → 0.125 mm, 15 M | static, 1 mm → 0.125 mm, ~14 M (level 3) | refinement shape not given in the paper |
| LES model | static sigma | Smagorinsky | sigma not in stock v14; WALE and dynamic Smagorinsky (Knudsen et al. 2015) tested, same spray |
| Filter width | not stated | cube root of cell volume | |
| Schemes | "up to second order" | backward, limitedLinearV (U), limitedLinear (K, scalars) | |
| Time | 0–1.56 ms | 0–1.56 ms, maxCo 0.3, Δt ≤ 1 µs | |
| LES quality | Celik index, 75–85 % resolved TKE | to compute on each level | |
| Fuel, ambient | iso-octane 363 K, 333 K / 1 bar | same (unchanged 0/ and thermo) | |
| Mass | 10 mg | 10 mg | |
| Plume direction | 35° | 35° | |
| Plume cone | 30° full | 15° half (`thetaOuter`) | same |
| Injector diameter | **388 µm** | **165 µm** (`dOuter`) | see below |
| Cd | **0.73** | **0.60** | see below |
| Droplet sizes (Case 1) | Eq. 36 | Eq. 36 as truncated Rosin–Rammler (5.185e-13 erratum) | same |
| Breakup | WAVE + Nagaoka–Kawamura B0, B1, CRT (+ Pilch–Erdman combination) | lienKHRT: WAVE + Eqs. 33–35 | Pilch–Erdman combination not described in enough detail to implement |
| Ctau, msLimit, WeberLimit | not stated | 1.0, 0.2, 6 | OpenFOAM defaults except msLimit (rans/case_G3 value) |
| Drag | distorted (Richter–Nikrityuk) | sphereDrag | out of scope (accepted gap) |
| Heat transfer | own Nu correlation | Ranz–Marshall + Bird | out of scope |
| Evaporation | Langmuir–Knudsen non-equilibrium + Hinrichs grid correction | liquidEvaporationBoil | out of scope |
| Dispersion | none (LES) | none | |
| Parcels | not stated | 1e7 /s per hole (~62 k) | likely too few at 0.125 mm, test 5e7–1e8 |
| Averaging | 8 plumes of one run | 8 plumes of one run | add to g3_validate.py |

**Injector diameter and Cd.** Lien's Table 3 lists 388 µm (the counter-bore) with Cd 0.73. With OpenFOAM's `flowRateAndDischarge`, U = ṁ/(Cd ρ A), so 388 µm and Cd 0.73 would give ≈ 30 m/s instead of ≈ 215 m/s. His library may compute the velocity differently, so the paper does not settle it. Test on level 1: `CLOUD_ARGS="--dOuter 3.88e-4 --Cd 0.73"` against the default and compare penetration at 0.1–0.4 ms with ECN.

## Viewing the mesh (cross-section)

1. Mesh only: `MESH_LEVEL=2 ./Allrun mesh` (laptop for levels 0–1; a short mini job on Ganga for 2–3). It writes `case.foam` and the cell-volume field `0/V`.
2. Open `case.foam` in ParaView (Ganga: `module load paraview/5.10.1`, or copy the case to a machine with ParaView; for 13 M cells copy only `constant/polyMesh`, `0/V` and `case.foam`).
3. In ParaView: Mesh Regions = internalMesh, Apply → **Slice** filter, Slice Type Plane, Origin (0, 0, 0), Normal (0, 1, 0) (the x–z plane through the injector axis) → turn **off "Triangulate the slice"** → Representation **Surface With Edges**. Each refinement level shows as a band of smaller squares.
4. Optional cell-size colouring: **Calculator** on the slice, `V^(1/3)*1000` (mm), colour by it with a log scale.
5. A horizontal cut (Normal (0, 0, 1), Origin (0, 0, −0.005)) shows the 8 plumes' region at 5 mm below the tip, where the 0.125 mm cells matter.
