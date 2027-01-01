#!/bin/bash
# Does the Schmidt-number mistake in stock liquidEvaporationBoil matter for Spray G3?
# One job on one mini node: build the library, smoke-test the new models, then run the
# level-1 LES once per evaporation model (same mesh, same seed, only the model changes),
# validate each run and print one comparison table.
#
#   liquidEvaporationBoil     stock (the reference)
#   liquidEvaporationBoilPc   stock + ONLY the pressure fix  -> effect of the mistake alone
#   spaldingEvaporation       pressure fix + Spalding B_M    -> what Round B will use
#
#   cd ~ && sbatch ~/btp/lien_les/ganga/evap_test.sh                (about 3-4 h)
#   only two models:  sbatch --export=ALL,VARIANTS="liquidEvaporationBoil liquidEvaporationBoilPc" ...
#   keep the fields:  add KEEP_FIELDS=1 (about 12 GB per run; default: deleted after validation)
#
# Submit only when no other job of yours is running (it rebuilds liblienSpray.so, which
# running jobs have open) and at least 25 GB of /scratch is free.
# If it stops half way, submit it again: finished models are skipped.
#SBATCH --job-name=evap_test
#SBATCH --partition=mini
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=48
#SBATCH --exclusive
#SBATCH --time=10:00:00
#SBATCH --output=evap_test-%j.out

VARIANTS=${VARIANTS:-"liquidEvaporationBoil liquidEvaporationBoilPc spaldingEvaporation"}
REPO=$HOME/btp
RUNS=/scratch/$USER/runs
NEED_GB=25
stop() { echo "STOP: $*"; exit 1; }

# ---- 0. checks before spending any time ----
other=$(squeue -h -u "$USER" -t R,CG -o %A | grep -vx "$SLURM_JOB_ID" | tr '\n' ' ')
[ -n "$other" ] && stop "other jobs of yours are running ($other): the rebuild would break them"
# (no git on Ganga's compute nodes, 1 Jan 2027: look at the pulled files themselves)
grep -q liquidEvaporationBoilPc "$REPO/lien_les/case_LES/tools/make_cloudProperties.py" \
    && grep -q liquidEvaporationBoilPc "$REPO/lien_les/lib/lienSpray/generate.py" || stop "repo not up to date: commit + push on the Mac, then git pull here"
# free quota: lfs quota prints "path usedKB[*] quotaKB limitKB ..."
q=$(lfs quota -q -u "$USER" /scratch 2>/dev/null | tr '\n' ' ')
free=$(echo "$q" | awk '{gsub(/\*/,""); lim = ($3 > 0 ? $3 : $4); if (lim > 0) printf "%d", (lim - $2)/1048576}')
if [ -n "$free" ]; then
    echo "/scratch: $free GB of quota left"
    [ "$free" -lt "$NEED_GB" ] && stop "less than $NEED_GB GB left on /scratch: delete old runs first"
else
    echo "WARNING: could not read the /scratch quota; check it yourself"
fi

source "$REPO/lien_les/ganga/env.sh"
export MPIRUN_FLAGS="--bind-to core"
mkdir -p "$RUNS" && cd "$RUNS" || stop "cannot use $RUNS"

# ---- 1. build ----
echo "== build  $(date)"
log=$SLURM_SUBMIT_DIR/evap_test-$SLURM_JOB_ID.build.log
( cd "$REPO/lien_les/lib/lienSpray" && sh ./Allwmake -j 48 ) > "$log" 2>&1 \
    || { tail -30 "$log"; stop "library build failed, see $log"; }
grep -q liquidEvaporationBoilPc "$FOAM_USER_LIBBIN/liblienSpray.so" || stop "new model is not in liblienSpray.so"

# ---- 2. smoke test of the new models (serial, 1 mm mesh, 2 us) ----
for m in $VARIANTS; do
    [ "$m" = liquidEvaporationBoil ] && continue
    [ -f "$RUNS/evap_L1_$m/validation/sim_metrics.csv" ] && continue
    s=evap_smoke_${SLURM_JOB_ID}_$m
    echo "== smoke $m  $(date)"
    bash "$REPO/lien_les/ganga/new_run.sh" "$s" || stop "new_run $s"
    ( cd "$RUNS/$s" && MESH_LEVEL=0 CLOUD_ARGS="--evaporation $m" sh ./Allrun smoke ) \
        || stop "smoke test of $m failed, see $RUNS/$s/log.smoke"
    grep -qi "phaseChangeModel.*$m" "$RUNS/$s/log.smoke" || echo "note: check in $RUNS/$s/log.smoke that $m was selected"
    rm -rf "${RUNS:?}/$s"
done

# ---- 3. level-1 runs, one after the other ----
done_runs=""
for m in $VARIANTS; do
    r=evap_L1_$m
    if [ -f "$RUNS/$r/validation/sim_metrics.csv" ]; then
        echo "== $r: already finished, skipped"; done_runs="$done_runs $r"; continue
    fi
    [ -e "$RUNS/$r" ] && stop "$RUNS/$r exists but is not finished: look at it, delete it, submit again"
    echo "== run $r  $(date)"
    bash "$REPO/lien_les/ganga/new_run.sh" "$r" || stop "new_run $r"
    cd "$RUNS/$r" || stop "cd $r"
    MESH_LEVEL=1 CLOUD_ARGS="--evaporation $m" sh ./Allrun "$SLURM_NTASKS" > log.Allrun 2>&1 \
        || { tail -20 log.Allrun; stop "$r failed"; }

    mkdir -p validation
    foamPostProcess -func writeCellVolumes -time 0 > log.writeCellVolumes 2>&1
    python3 "$REPO/postprocess/energy_check.py" . > validation/energy_check.csv 2>&1 \
        && echo "energy check: PASS" || echo "energy check: FAIL, see $r/validation/energy_check.csv"
    python3 "$REPO/postprocess/g3_validate.py" . --label "$r" --sigma 0.5 || stop "validation of $r failed"
    python3 tools/timing_summary.py . > log.timing 2>&1

    # keep only the small results (this folder was made by this job)
    if [ "${KEEP_FIELDS:-0}" != 1 ]; then
        rm -rf processor* VTK constant/polyMesh log.foamRun.gz
        for t in [0-9]*; do [ -d "$t" ] && [ "$t" != 0 ] && rm -rf "$t"; done
        rm -f 0/C 0/C.gz 0/Cx* 0/Cy* 0/Cz* 0/Vc 0/Vc.gz
    fi
    done_runs="$done_runs $r"
    cd "$RUNS" || exit 1
done

# ---- 4. comparison ----
echo "== comparison  $(date)"
python3 "$REPO/postprocess/evap_compare.py" $done_runs | tee "$SLURM_SUBMIT_DIR/evap_compare.txt"
echo "ALL DONE  $(date)"
