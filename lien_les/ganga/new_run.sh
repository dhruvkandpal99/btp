#!/bin/bash
# Create a clean run folder on /scratch from the committed case (never run inside the repo).
#   ~/btp/lien_les/ganga/new_run.sh <name>      ->  /scratch/$USER/runs/<name>
[ -n "$1" ] || { echo "usage: $0 <run-name>"; exit 1; }
d="/scratch/$USER/runs/$1"
[ -e "$d" ] && { echo "$d already exists - pick another name"; exit 1; }
mkdir -p "$d" && cd "$d" || exit 1
G="$HOME/btp/.git"
if command -v git > /dev/null 2>&1; then
    git --git-dir="$G" archive HEAD lien_les/case_LES | tar -x --strip-components=2
    git --git-dir="$G" rev-parse HEAD > REPO_COMMIT
else
    # compute nodes have no git (evap_test.sh calls this inside a job): copy the pulled files
    cp -R "$HOME/btp/lien_les/case_LES/." . || exit 1
    ref=$(sed -n 's/^ref: //p' "$G/HEAD")
    { cat "$G/$ref" 2>/dev/null || sed -n "s#^\([0-9a-f]*\) $ref\$#\1#p" "$G/packed-refs"; } > REPO_COMMIT
fi
[ -x Allrun ] && [ -s REPO_COMMIT ] || { echo "new_run.sh: copying the case failed"; exit 1; }
echo "created $d  (repo commit $(cut -c1-7 REPO_COMMIT))"
