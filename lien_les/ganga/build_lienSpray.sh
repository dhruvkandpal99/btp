#!/bin/bash
# Build liblienSpray (breakup models + timing fvModel) against ~/OpenFOAM/OpenFOAM-14.
#   sbatch ~/btp/lien_les/ganga/build_lienSpray.sh
# (takes a few minutes; it can also be run directly on the login node)
#SBATCH --job-name=build_lienSpray
#SBATCH --partition=mini
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=8
#SBATCH --time=00:30:00
#SBATCH --output=build_lienSpray-%j.out

source "$HOME/btp/lien_les/ganga/env.sh"
cd "$HOME/btp/lien_les/lib/lienSpray" && ./Allwmake -j 8
