# Common environment for every PARAM Ganga job AND for building.
# Compile and run with this same file (the Ganga manual asks for the same
# libraries at compile and run time):
#   source ~/btp/lien_les/ganga/env.sh
#
# Everything comes from the conda env "of14" (make_conda_env.sh): gcc/g++
# with their own C headers, flex, make, zlib and Open MPI. No modules are
# used, so nothing depends on what is installed on a particular node.
module purge 2>/dev/null
source "${CONDA_DIR:-$HOME/miniforge3}/etc/profile.d/conda.sh"
conda activate "${ENV_NAME:-of14}"

# conda's compiler set-up exports these for other build systems; wmake and
# Scotch set their own flags, so clear them to avoid surprises.
unset CFLAGS CXXFLAGS CPPFLAGS LDFLAGS DEBUG_CFLAGS DEBUG_CXXFLAGS DEBUG_CPPFLAGS

export CPATH="$CONDA_PREFIX/include"                    # zlib.h, mpi.h when compiling
export LIBRARY_PATH="$CONDA_PREFIX/lib"                 # libz, libmpi when linking
export LD_LIBRARY_PATH="$CONDA_PREFIX/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"  # and when running

# Open MPI: the old "openib" InfiniBand driver fails on Ganga's Mellanox mlx5
# cards (harmless warning); switch it off. Between nodes Open MPI must be told to use UCX
# (OMPI_MCA_pml=ucx, set in run_les.sh); otherwise it silently falls back to slow TCP.
export OMPI_MCA_btl='^openib'

if [ -r "$HOME/OpenFOAM/OpenFOAM-14/etc/bashrc" ]; then
    # Zoltan from ThirdParty-14 (build_zoltan.sh, 12 Dec 2026): the parallel
    # method for run-time load balancing with separate cell and cloud loads.
    # MPI = the env's Open MPI (OpenFOAM's default WM_MPLIB=SYSTEMOPENMPI finds
    # it through mpicc).
    source "$HOME/OpenFOAM/OpenFOAM-14/etc/bashrc" ZOLTAN_TYPE=ThirdParty
else
    echo "env.sh: no ~/OpenFOAM/OpenFOAM-14 yet (fine for test_compile.sh)"
fi
