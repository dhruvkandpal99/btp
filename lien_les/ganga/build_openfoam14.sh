#!/bin/bash
# Build OpenFOAM-14 (same commit as the laptop) in ~/OpenFOAM on a compute node.
# Before submitting, on the LOGIN node (compute nodes may have no internet):
#   mkdir -p ~/OpenFOAM && cd ~/OpenFOAM
#   git clone https://github.com/OpenFOAM/OpenFOAM-14.git
#   git clone https://github.com/OpenFOAM/ThirdParty-14.git
#   git -C OpenFOAM-14 checkout 7b05503f98a8
# Then:  sbatch ~/btp/lien_les/ganga/build_openfoam14.sh
#SBATCH --job-name=build_of14
#SBATCH --partition=mini
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=48
#SBATCH --time=06:00:00
#SBATCH --output=build_of14-%j.out

source "$HOME/btp/lien_les/ganga/env.sh"
echo "OpenFOAM $WM_PROJECT_VERSION  ($WM_OPTIONS), MPI $FOAM_MPI"

cd "$WM_THIRD_PARTY_DIR" && ./Allwmake -j 48 || exit 1     # Scotch (mesh decomposition)
cd "$WM_PROJECT_DIR"     && ./Allwmake -j 48 || exit 1

foamRun -help | head -3 && echo "BUILD OK"
