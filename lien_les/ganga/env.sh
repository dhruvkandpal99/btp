# Common environment for every PARAM Ganga job and for building.
# The same modules the admins used for openfoam/13; compile and run with the SAME set.
#   source ~/btp/lien_les/ganga/env.sh
module purge
module load gcc/11.3.0 openmpi/4.1.3 cmake/3.21.7 python/python3.10.16
source "$HOME/OpenFOAM/OpenFOAM-14/etc/bashrc" ZOLTAN_TYPE=none   # Zoltan not used (decomposition = scotch)
