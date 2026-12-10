#!/bin/bash
# 5-minute check that a COMPUTE node can compile and run MPI with the conda env.
#   sbatch ~/btp/lien_les/ganga/test_compile.sh      ->  test_compile-<jobid>.out
# Expect "ALL OK" at the end. Then build OpenFOAM with build_openfoam14.sh.
#SBATCH --job-name=test_compile
#SBATCH --partition=mini
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=4
#SBATCH --time=00:10:00
#SBATCH --output=test_compile-%j.out

source "$HOME/btp/lien_les/ganga/env.sh"
set -e
echo "node $(hostname), $(ldd --version | head -1)"
echo "gcc   $(command -v gcc)  $(gcc -dumpfullversion)"
echo "g++   $(command -v g++)"
echo "flex  $(command -v flex);  bison $(command -v bison);  make $(command -v make)"
echo "mpicc $(command -v mpicc);  mpirun $(command -v mpirun)"

d=$(mktemp -d /tmp/tc_XXXXXX); cd "$d"
cat > hello.c <<'C'
#include <stdio.h>
#include <unistd.h>
#include <zlib.h>
#include <mpi.h>
int main(int argc, char** argv)
{
    int r, n; char h[256];
    MPI_Init(&argc, &argv);
    MPI_Comm_rank(MPI_COMM_WORLD, &r); MPI_Comm_size(MPI_COMM_WORLD, &n);
    gethostname(h, sizeof h);
    printf("rank %d of %d on %s, zlib %s\n", r, n, h, zlibVersion());
    MPI_Finalize();
    return 0;
}
C
cat > hello.cpp <<'C'
#include <iostream>
#include <vector>
int main() { std::vector<int> v{1, 2, 3}; std::cout << "C++ OK, " << v.size() << " items\n"; }
C
printf '%%%%\nx  { return 1; }\n%%%%\nint yywrap(void){return 1;}\nint main(void){return 0;}\n' > t.l

gcc hello.c -o hello_c -lz -lmpi && echo "C + zlib + MPI headers: compiled"
g++ -std=c++14 hello.cpp -o hello_cpp && ./hello_cpp
flex t.l && gcc lex.yy.c -o t_lex && echo "flex: OK"
mpirun -np ${SLURM_NTASKS:-4} --bind-to core ./hello_c

echo "Open MPI transports (needed later for multi-node L2/L3 runs):"
ompi_info | grep -i -E 'MCA (pml|btl|mtl).*(ucx|ofi|openib|cm|vader|tcp)' || true
cd / && rm -rf "$d"
echo "ALL OK"
