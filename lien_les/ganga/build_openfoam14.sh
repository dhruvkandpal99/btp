#!/bin/bash
# Build OpenFOAM-14 (same commit as the laptop) in ~/OpenFOAM.
#
# Run it on the LOGIN node, not with sbatch: the Ganga compute nodes have no C
# system headers (stdio.h, unistd.h) and no flex, so nothing compiles there.
# Running the finished programs on compute nodes is fine.
#
# First, once (login node):
#   mkdir -p ~/OpenFOAM && cd ~/OpenFOAM
#   git clone https://github.com/OpenFOAM/OpenFOAM-14.git
#   git clone https://github.com/OpenFOAM/ThirdParty-14.git
#   cd OpenFOAM-14 && git checkout 7b05503f98a8 && cd ..   (Ganga's old git has no -C)
# Then, in the background with 8 cores (keeps running after you log out, ~4-6 h):
#   cd ~ && nohup nice bash ~/btp/lien_les/ganga/build_openfoam14.sh > build_of14-login.out 2>&1 &
#   tail -f ~/build_of14-login.out        (Ctrl+C stops watching, not the build)
# NP=<n> in front of the command sets the number of cores (default 8 on the login node).
#
# The #SBATCH lines are only used with sbatch, which will work once the compute
# nodes can compile.
#SBATCH --job-name=build_of14
#SBATCH --partition=mini
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=48
#SBATCH --time=06:00:00
#SBATCH --output=build_of14-%j.out

source "$HOME/btp/lien_les/ganga/env.sh"
NP=${SLURM_NTASKS:-${NP:-8}}
export WM_NCOMPPROCS=$NP            # ThirdParty uses this, not -j
echo "OpenFOAM $WM_PROJECT_VERSION  ($WM_OPTIONS), MPI $FOAM_MPI, on $(hostname) with $NP cores, start $(date)"

# Scotch (mesh decomposition). ThirdParty's Allwmake does not stop when a part
# fails, so check for the library itself.
cd "$WM_THIRD_PARTY_DIR" && ./Allwmake -j "$NP"
[ -r "$FOAM_EXT_LIBBIN/libscotch.so" ] || {
    echo "ERROR: Scotch was not built (no $FOAM_EXT_LIBBIN/libscotch.so) - see the messages above"
    exit 1
}
echo "Scotch OK"

cd "$WM_PROJECT_DIR" && ./Allwmake -j "$NP" || exit 1

foamRun -help | head -3 && echo "BUILD OK  $(date)"
