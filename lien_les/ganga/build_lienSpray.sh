#!/bin/bash
# Build liblienSpray (breakup models + timing fvModel) against ~/OpenFOAM/OpenFOAM-14.
# Run on the LOGIN node (compute nodes cannot compile - see build_openfoam14.sh):
#   bash ~/btp/lien_les/ganga/build_lienSpray.sh
# (takes a few minutes)
#SBATCH --job-name=build_lienSpray
#SBATCH --partition=mini
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=8
#SBATCH --time=00:30:00
#SBATCH --output=build_lienSpray-%j.out

source "$HOME/btp/lien_les/ganga/env.sh"
cd "$HOME/btp/lien_les/lib/lienSpray" && ./Allwmake -j ${SLURM_NTASKS:-${NP:-8}}
