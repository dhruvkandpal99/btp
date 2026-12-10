#!/bin/bash
# Build OpenFOAM-14 (same commit as the laptop) in ~/OpenFOAM, on a COMPUTE node,
# with the compilers from the conda env (make_conda_env.sh, test_compile.sh first).
#
# First, once (login node; only downloads):
#   mkdir -p ~/OpenFOAM && cd ~/OpenFOAM
#   git clone https://github.com/OpenFOAM/OpenFOAM-14.git
#   git clone https://github.com/OpenFOAM/ThirdParty-14.git
#   cd OpenFOAM-14 && git checkout 7b05503f98a8 && cd ..   (Ganga's old git has no -C)
# If an earlier build with the module gcc was started, delete its leftovers first:
#   rm -rf ~/OpenFOAM/OpenFOAM-14/platforms ~/OpenFOAM/ThirdParty-14/platforms ~/OpenFOAM/ThirdParty-14/build
# Then:
#   cd ~ && sbatch ~/btp/lien_les/ganga/build_openfoam14.sh      (about 1 h on 48 cores)
#   tail -f ~/build_of14-<jobid>.out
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
echo "gcc $(command -v gcc) $(gcc -dumpfullversion), mpicc $(command -v mpicc)"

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
