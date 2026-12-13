#!/bin/bash
# Copy the small, useful results of Ganga runs to the Mac (run on the Mac, zsh or bash).
#   bash ~/Documents/btp/lien_les/ganga/fetch_results.sh les_L1_smagN2 les_L1_smagN2_pdv
# Copies validation/, postProcessing/, log.foamRun.summary, slurm-*.out and the two
# dictionaries that say what the run used. Never the full log.foamRun (~19 GB) or fields.
# Any single file over 50 MB is skipped.
set -u
DEST=~/Documents/btp/ganga_results
REMOTE=ganga:/scratch/dhruv_k2_me.iitr/runs
for R in "$@"; do
    echo "== $R (size on Ganga of what will be copied:)"
    ssh ganga "cd /scratch/dhruv_k2_me.iitr/runs/$R && du -shc validation postProcessing log.foamRun.summary* slurm-*.out 2>/dev/null | tail -1"
    mkdir -p "$DEST/$R"
    rsync -avz --max-size=50M \
        --include='/validation/***' --include='/postProcessing/***' \
        --include='/log.foamRun.summary*' --include='/slurm-*.out' \
        --include='/constant/' --include='/constant/cloudProperties' --include='/constant/momentumTransport' \
        --exclude='*' "$REMOTE/$R/" "$DEST/$R/"
    du -sh "$DEST/$R"
done
