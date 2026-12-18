#!/bin/bash
# One LES run of case_LES, from inside a run folder made by new_run.sh.
#
#   cd /scratch/$USER/runs/<name>
#   L1 (3.6 M cells):  sbatch --export=ALL,MESH_LEVEL=1 -p mini  -N 1 ~/btp/lien_les/ganga/run_les.sh
#   L2 (13 M):         sbatch --export=ALL,MESH_LEVEL=2 -p small -N 6 ~/btp/lien_les/ganga/run_les.sh
#   L3 (14 M):         sbatch --export=ALL,MESH_LEVEL=3 -p small -N 6 ~/btp/lien_les/ganga/run_les.sh
#   extra cloud flags: add CLOUD_ARGS="--parcelsPerSecond 5e7" to --export
#   mesh only:         add RUN_MODE=mesh to --export
#
# -N 6 x 48 = 288 ranks (~45-50 k cells per rank). small needs >= 128 cores.
#SBATCH --job-name=g3les
#SBATCH --partition=mini
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=48
#SBATCH --exclusive
#SBATCH --time=2-00:00:00
#SBATCH --output=slurm-%j.out

source "$HOME/btp/lien_les/ganga/env.sh"
cd "$SLURM_SUBMIT_DIR" || exit 1

export MESH_LEVEL=${MESH_LEVEL:-1}
export MPIRUN_FLAGS="--bind-to core"
# Between nodes: force UCX on the InfiniBand card. Without this, Open MPI (conda, 4.1.6) silently
# fell back to TCP: 3-node test 14.1 s/step vs 0.355 s with UCX (18 Dec 2026, mn_test / mn_test_ucx).
export OMPI_MCA_pml=${OMPI_MCA_pml:-ucx}
export UCX_NET_DEVICES=${UCX_NET_DEVICES:-mlx5_0:1}

echo "job $SLURM_JOB_ID  nodes $SLURM_JOB_NODELIST  ranks $SLURM_NTASKS  MESH_LEVEL $MESH_LEVEL"
echo "CLOUD_ARGS: ${CLOUD_ARGS:-<defaults>}"
echo "MPI: pml=$OMPI_MCA_pml  UCX_NET_DEVICES=$UCX_NET_DEVICES"
./Allrun "${RUN_MODE:-$SLURM_NTASKS}"
