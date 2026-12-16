#!/usr/bin/env bash
#SBATCH --account=chopinsong
#SBATCH --partition=standard
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --time=00:30:00
#SBATCH --job-name=3stage_i017_preflight
#SBATCH --output=slurm_%j.out
#SBATCH --error=slurm_%j.err
set -euo pipefail
readonly REPO_ROOT=/xdisk/chopinsong/tianyihu/elm-olmt
test -f "$REPO_ROOT/development/hpc/puma.md"
test -f "$REPO_ROOT/development/three_stage_surrogate/WORKFLOW.md"
test -f "$REPO_ROOT/development/three_stage_surrogate/iterations/iter017.md"
test -f "$REPO_ROOT/development/three_stage_surrogate/slurm/iter017/run_iter017.py"
test -f "$REPO_ROOT/conda_envs/OLMT_puma.yml"
: "${SUBMISSION_CONFIG:?missing SUBMISSION_CONFIG}"
source "$SUBMISSION_CONFIG"
test "$ITER017_MODE" = preflight
test "$(pwd -P)" = "$ITER017_RUN_DIR"
test -f "$ITER017_CONFIG"
test ! -e "$ITER017_RESULT"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export XDG_CACHE_HOME="$ITER017_RUN_DIR/.cache"
mkdir -p "$XDG_CACHE_HOME"
cd "$REPO_ROOT"
test "$(pwd -P)" = "$REPO_ROOT"
sha256sum -c "$ITER017_RUN_DIR/iter017_execution_manifest.sha256" > "$ITER017_RUN_DIR/source_manifest_check.txt"
micromamba run -n OLMT_puma python "$REPO_ROOT/development/three_stage_surrogate/slurm/iter017/run_iter017.py" preflight --config "$ITER017_CONFIG" --output "$ITER017_RESULT"
