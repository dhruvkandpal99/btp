#!/bin/bash
# Create a clean run folder on /scratch from the committed case (never run inside the repo).
#   ~/btp/lien_les/ganga/new_run.sh <name>      ->  /scratch/$USER/runs/<name>
[ -n "$1" ] || { echo "usage: $0 <run-name>"; exit 1; }
d="/scratch/$USER/runs/$1"
[ -e "$d" ] && { echo "$d already exists - pick another name"; exit 1; }
mkdir -p "$d" && cd "$d" || exit 1
git --git-dir="$HOME/btp/.git" archive HEAD lien_les/case_LES | tar -x --strip-components=2
echo "created $d  (repo commit $(git --git-dir="$HOME/btp/.git" rev-parse --short HEAD))"
git --git-dir="$HOME/btp/.git" rev-parse HEAD > REPO_COMMIT
