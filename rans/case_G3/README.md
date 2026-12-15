# ECN Spray G3 – OpenFOAM v14 RANS baseline (side case; main work is `../../lien_les/`)

Target: Lien et al., Fuel 357 (2024) 129708 – G3 results, Figs. 11, 14, 15.
Rebuilt from the original first attempt `code/`, removed on 16 Dec 2026 (in git history, commit `0de791e`).

## Run

```sh
./Allrun smoke      # serial, ~20 steps: catches dictionary/keyword errors in a minute
./Allrun 4          # full run on 4 cores, then reconstruct + VTK export
python3 ../../postprocess/g3_validate.py . --label "M1 Cd0.60"
```

Output goes to `validation/`: `fig11_penetration.png`, `fig14_liquid_mass_ratio.png`,
`sim_metrics.csv`, `summary.txt` (RMSD and liquid mass ratio at end of injection).

## What changed vs the first attempt (`code/`)

| Item | old | new | why |
|---|---|---|---|
| Geometry | injector on x=0 wall, spray +x, gravity -z | injector at top centre, spray **-z** (ECN / Lien convention) | axial penetration = -z, matches ECN data |
| Mesh | 40³ uniform, 2.5 mm | multi-grading, **1.0 mm** core (762 k cells); M0/M2 levels in `blockMeshDict` | 2.5 mm under-resolves gas entrainment -> penetration too short |
| Droplet size at nozzle | Rosin-Rammler d=50 µm, 10–165 µm | **Lien Eq. 36** (number CDF, 1.6–23 µm, D32 ≈ 10 µm) as truncated Rosin-Rammler, Q 0 | the paper's Case 1; old sizes ~10x too large |
| Plume direction | 37° | 35° | Lien Table 3 |
| Cone half-angle | 3.5° | 15° | Lien: 30° full cone (calibration knob) |
| Cd | 0.52 (~250 m/s) | 0.60 (~215 m/s) | start of the Cd sweep 0.52–0.73 |
| Drag | sphereDrag | sphereDrag (distortedSphereDrag available) | distortion needs the oscillation eq. from a breakup model |
| Turbulent dispersion | none | stochasticDispersionRAS | RANS needs it, otherwise plumes too narrow |
| Breakup | ReitzKHRT | **PilchErdman** | v14 ReitzKHRT, ReitzDiwakar, TAB, ETAB crash on step 1 (FPE/NaN) with 1.6–23 µm droplets; PilchErdman passes and is the bag/multimode correlation Lien's breakup approach builds on (Nagaoka & Kawamura). `--breakup none` = ablation |
| k-ε C1 | 1.44 | 1.55 | round-jet correction for sprays |
| parcels/s per hole | 2.5e6 | 1e7 | smoother statistics for PLV penetration |
| rho0 / Cp0 | 1000 / 4187 (water) | 633 / 2300 (iso-octane @ 363 K) | cosmetic: sprayCloud overwrites these from the IC8H18 liquid model |
| Output | ascii, nothing extra | ascii.gz, `cloudInfo` function object, writeCellCentres + VTK | needed for the ECN metrics |

## Near-nozzle mesh refinement (plume-collapse fix)

The first M1 run showed plume collapse (r/a of the leading parcels 0.49 -> 0.22 -> 0.10 at
0.4/0.8/1.2 ms; straight 35-deg plumes = 0.70). 5 mm below the tip neighbouring plumes are only
~2.7 mm apart = 2-3 cells at 1 mm, so the 8 plumes are numerically merged into one hollow cone.

```sh
MESH_REFINE=1 sh Allrun smoke     # check refineMesh works + cell count (printed from checkMesh)
MESH_REFINE=1 ./Allrun 4          # full run, ~1.4 M cells, roughly 4-5 h on 4 cores
```
Two nested `refineMesh` passes (v14 `zone` syntax): `system/refineMeshDict.l1` 1 -> 0.5 mm in a
cylinder r = 25 mm, z down to -30 mm; `system/refineMeshDict.l2` 0.5 -> 0.25 mm, r = 10 mm,
z down to -12 mm.

## Calibration knobs (edit with the generator, not by hand)

```sh
python3 tools/make_cloudProperties.py --Cd 0.73          # injection velocity
python3 tools/make_cloudProperties.py --thetaOuter 10    # plume width
python3 tools/make_cloudProperties.py --B1 10 --CRT 0.6  # breakup
python3 tools/make_cloudProperties.py --sizes blob       # Lien Case 2 (165 µm blobs)
```
Note: `Allrun` regenerates `cloudProperties` from the script **defaults** – for a sweep,
change `PARAMS` in the script (or delete that line from Allrun).

## Not verified against a live v14 install

These keywords were not in your old case. If the smoke test complains, the log names
the bad keyword – send it to me:
`distortedSphereDrag`, `stochasticDispersionRAS`, `kEpsilonCoeffs`, the `cloudInfo`
function object (lib `liblagrangianFunctionObjects.so`), `Q 0` in RosinRammler,
the `#calc` lines in blockMeshDict, `foamToVTK -useTimeName -noInternal`.

## Open issues / to investigate later

### ReitzKHRT floating point exception (parcel injected at rest; possible upstream bug -> contribution)

**Symptom (OpenFOAM 14, build `14-7b05503f98a8`):** `foamRun` aborts with `Floating point exception`
in `Foam::ReitzKHRT<...>::update(...)` on the **first time step**, right after the first 8 parcels
are injected.

**Reproduce:**
```sh
CLOUD_ARGS="--breakup ReitzKHRT" sh Allrun smoke
```

**Diagnosis (22-23 Nov 2026) -- supersedes the earlier "small droplets" hypothesis:**
- **Exact location** (`FOAM_SIGFPE=1 gdb`, optimised lib, no symbols): `si_code` 7 (invalid operation)
  on a `divsd` directly after a `sqrtsd` of x^2+y^2+z^2, followed by two more divides by the same
  value. That is `vector trajectory = U/mag(U);` (line 310 of
  `src/lagrangian/parcel/submodels/Spray/BreakupModel/ReitzKHRT/ReitzKHRT.C`, no guard). Registers
  xmm6-xmm9 are all 0, so **U = (0,0,0) and the division is 0/0**.
- `SprayParcel::calcBreakup` runs after `ParcelType::calc`, so `U` and `Urel` are the *updated*
  values: the parcel is exactly at rest in gas at rest (`Urmag = 0`).
- **Not droplet size.** Smoke tests: `--breakup ReitzKHRT --sizes blob` (165 um, 1e7 parcels/s)
  **crashes**; `--breakup ReitzKHRT --parcelsPerSecond 2.5e6` with the Lien sizes **passes**. The old
  case ran fine because at 2.5e6 parcels/s the first parcel appears after t = 0, with a nonzero speed.
- **Likely mechanism (not measured directly):** at 1e7 parcels/s the first parcels are injected at
  t = 0, where the rate profile is 0, so the `flowRateAndDischarge` speed is 0; the gas is at rest and
  no gravity force acts on the parcel, so `U` stays exactly 0.
- **Second failure expected behind the first** (read from the source, not run): with `Urmag = 0`,
  `weGas = 0`, so `dc > d` and the `KHindex < 0.5` branch runs with `lengthScale =
  min(lambdaKH, 2*pi*Urmag/omegaKH) = 0`, giving `d = 0` and then `nParticle = mass/massDrop` with
  `massDrop = 0`. Assumes new parcels have `KHindex < 0.5` (not checked).
- ReitzDiwakar, TAB and ETAB also crash on step 1, probably for the same reason (zero `U` passed in);
  their sources were not read. PilchErdman and `none` pass (with `Urmag = 0`, `We = 0`, no breakup).
- Constants, drag model, oscillation equation, dispersion and `FOAM_SIGFPE=false` make no difference
  (`tools/bisect_smoke.sh`, `tools/bisect_breakup.sh`).

**Candidate fix (not yet built or tested):** return early at the top of `update()`:
`if (Urmag < vSmall) return false;` (no breakup is possible without relative velocity). Guarding
only `U/mag(U)` is not enough because of the `d = 0` branch above.

**Workarounds for a run that needs KHRT:** start the injection rate profile at a small nonzero value,
or use `--parcelsPerSecond 2.5e6`.

**Next:** copy the model into a user library with the guard, build with `wmake`, confirm the smoke
case passes, write a minimal reproduction (any parcel injected at rest into still gas), then report on
bugs.openfoam.org with the patch. The frozen baseline uses PilchErdman and is not affected.
