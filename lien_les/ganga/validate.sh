#!/bin/bash
# Energy check + ECN validation + timing of one finished run, as a batch job (never on the login node).
#   cd /scratch/$USER/runs/<name> && sbatch ~/btp/lien_les/ganga/validate.sh
#   SIGMA = finest cell in mm (default 0.25: level 2):  sbatch --export=ALL,SIGMA=0.5 ...
#   queue it behind the run:  sbatch --dependency=afterany:<jobid> ...
#SBATCH --job-name=g3val
#SBATCH --partition=mini
#SBATCH --nodes=1
#SBATCH --ntasks=8
#SBATCH --time=02:00:00
#SBATCH --output=slurm-validate-%j.out
source "$HOME/btp/lien_les/ganga/env.sh"
cd "$SLURM_SUBMIT_DIR" || exit 1
run=$(basename "$PWD"); mkdir -p validation
ls 0/Vc 0/Vc.gz 2>/dev/null | grep -q . || foamPostProcess -func writeCellVolumes -time 0 > log.writeCellVolumes 2>&1
python3 ~/btp/postprocess/energy_check.py . 2>&1 | tee validation/energy_check.csv
python3 ~/btp/postprocess/g3_validate.py . --label "$run" --sigma "${SIGMA:-0.25}"
python3 tools/timing_summary.py .
