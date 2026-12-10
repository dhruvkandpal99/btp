#!/bin/bash
# Make the conda environment that lets the COMPUTE nodes compile OpenFOAM.
#
# Why: the compute nodes have no C system headers (stdio.h, unistd.h) and no
# flex, so gcc from the modules cannot compile there. This environment brings
# its own gcc/g++ together with a "sysroot" (a private copy of the C headers
# and glibc stubs), plus flex, bison, make, zlib and Open MPI. It lives in
# /home, which every node sees, so a normal sbatch job can compile with it.
#
# Run ONCE on the LOGIN node (it only downloads and unpacks, ~1-2 GB, a few
# minutes; nothing is compiled):
#   bash ~/btp/lien_les/ganga/make_conda_env.sh
# Then check a compute node with:  sbatch ~/btp/lien_les/ganga/test_compile.sh
set -e
CONDA_DIR=${CONDA_DIR:-$HOME/miniforge3}
ENV_NAME=${ENV_NAME:-of14}

# The sysroot must not be newer than the nodes' glibc, or the programs will
# not start on them ("GLIBC_2.28 not found"). Login and compute nodes run the
# same OS; test_compile.sh prints the compute node's glibc to confirm.
glibc=$(ldd --version | head -1 | grep -oE '[0-9]+\.[0-9]+$')
if [ "$(printf '%s\n' "$glibc" 2.28 | sort -V | head -1)" = 2.28 ]; then sysroot=2.28; else sysroot=2.17; fi
echo "this node: glibc $glibc  ->  sysroot_linux-64=$sysroot"

if [ ! -x "$CONDA_DIR/bin/conda" ]; then
    echo "installing Miniforge in $CONDA_DIR"
    inst=$(mktemp /tmp/miniforge_XXXXXX.sh)
    curl -fL -o "$inst" https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-Linux-x86_64.sh
    bash "$inst" -b -p "$CONDA_DIR"
    rm -f "$inst"
fi
source "$CONDA_DIR/etc/profile.d/conda.sh"

if conda env list | awk '{print $1}' | grep -qx "$ENV_NAME"; then
    echo "env $ENV_NAME already exists (delete it with: conda env remove -n $ENV_NAME)"
else
    # gcc/gxx 11 = same major version as the admins' gcc/11.3.0 module.
    conda create -y -n "$ENV_NAME" -c conda-forge --override-channels \
        "gcc=11" "gxx=11" "sysroot_linux-64=$sysroot" \
        make flex bison m4 zlib "openmpi=4.1" "python=3.10" cmake
fi

conda activate "$ENV_NAME"
# OpenFOAM's wmake calls plain "gcc" and "g++". The conda-forge gcc/gxx
# packages provide them; make the links ourselves if they are missing.
for t in gcc g++ cpp; do
    p="$CONDA_PREFIX/bin/x86_64-conda-linux-gnu-$t"
    [ -x "$CONDA_PREFIX/bin/$t" ] || { [ -x "$p" ] && ln -s "$p" "$CONDA_PREFIX/bin/$t" && echo "linked $t"; }
done

echo
echo "gcc:    $(command -v gcc)   $(gcc -dumpfullversion)"
echo "g++:    $(command -v g++)"
echo "flex:   $(command -v flex)   $(flex --version)"
echo "mpicc:  $(command -v mpicc)"
echo "sysroot headers: $(ls "$CONDA_PREFIX"/x86_64-conda-linux-gnu/sysroot/usr/include/stdio.h)"
echo
echo "Done. Next: sbatch ~/btp/lien_les/ganga/test_compile.sh"
