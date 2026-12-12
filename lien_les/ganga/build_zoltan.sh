#!/bin/bash
# Build Zoltan (ThirdParty-14/Zoltan-3.90, already downloaded) and OpenFOAM's
# zoltan decomposition library, on a COMPUTE node with the conda env.
# Zoltan is the parallel method for run-time load balancing with
# multiConstraint true (cell count and cloud load balanced separately);
# ptscotch cannot do that.
#   cd ~ && sbatch ~/btp/lien_les/ganga/build_zoltan.sh       (about 15-30 min)
#   tail -f ~/build_zoltan-<jobid>.out
#SBATCH --job-name=build_zoltan
#SBATCH --partition=mini
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=16
#SBATCH --time=02:00:00
#SBATCH --output=build_zoltan-%j.out

source "$HOME/btp/lien_les/ganga/env.sh"           # sets ZOLTAN_TYPE=ThirdParty
NP=${SLURM_NTASKS:-${NP:-8}}
export WM_NCOMPPROCS=$NP
echo "OpenFOAM $WM_PROJECT_VERSION ($WM_OPTIONS), MPI $FOAM_MPI, ZOLTAN_TYPE=$ZOLTAN_TYPE, on $(hostname), start $(date)"
echo "mpicc $(command -v mpicc)"

# 1. Zoltan itself (ThirdParty's Allwmake finds Scotch already built and skips it)
cd "$WM_THIRD_PARTY_DIR" && ./Allwmake -j "$NP"
. "$("$WM_PROJECT_DIR"/bin/foamEtcFile config.sh/zoltan)"
if [ -r "$FOAM_EXT_LIBBIN/$FOAM_MPI/libzoltan.a" ] && [ -f "$ZOLTAN_ARCH_PATH/include/zoltan.h" ]; then
    echo "Zoltan OK: $FOAM_EXT_LIBBIN/$FOAM_MPI/libzoltan.a, headers in $ZOLTAN_ARCH_PATH/include"
else
    echo "ERROR: Zoltan was not built (no $FOAM_EXT_LIBBIN/$FOAM_MPI/libzoltan.a) - see the messages above"
    exit 1
fi

# 2. OpenFOAM's zoltan decomposition library (libzoltanDecomp.so)
cd "$WM_PROJECT_DIR/src/parallel/decompose" && ./Allwmake -j "$NP"
lib=$(find "$FOAM_LIBBIN" -name libzoltanDecomp.so | grep -v /dummy/ | head -1)
if [ -n "$lib" ]; then
    echo "BUILD OK: $lib  $(date)"
else
    echo "ERROR: libzoltanDecomp.so was not built - see the wmake messages above"
    exit 1
fi
