#!/usr/bin/env bash
#SBATCH --account=chopinsong
#SBATCH --partition=standard
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --time=04:00:00
#SBATCH --job-name=3stage_i018_benchmark
#SBATCH --output=slurm_%j.out
#SBATCH --error=slurm_%j.err
set -euo pipefail
readonly REPO_ROOT=/xdisk/chopinsong/tianyihu/elm-olmt
test -f "$REPO_ROOT/development/hpc/puma.md"
test -f "$REPO_ROOT/development/three_stage_surrogate/WORKFLOW.md"
test -f "$REPO_ROOT/development/three_stage_surrogate/iterations/iter018.md"
test -f "$REPO_ROOT/development/three_stage_surrogate/slurm/iter018/run_iter018.py"
test -f "$REPO_ROOT/conda_envs/OLMT_puma.yml"
: "${SUBMISSION_CONFIG:?missing SUBMISSION_CONFIG}"
source "$SUBMISSION_CONFIG"
test "$ITER018_MODE" = benchmark
test "$(pwd -P)" = "$ITER018_RUN_DIR"
test -f "$ITER018_CONFIG"
test ! -e "$ITER018_RESULT"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export XDG_CACHE_HOME="$ITER018_RUN_DIR/.cache"
mkdir -p "$XDG_CACHE_HOME"
cd "$REPO_ROOT"
test "$(pwd -P)" = "$REPO_ROOT"
sha256sum -c "$ITER018_RUN_DIR/iter018_execution_manifest.sha256" > "$ITER018_RUN_DIR/source_manifest_check.txt"
micromamba run -n OLMT_puma python "$REPO_ROOT/development/three_stage_surrogate/slurm/iter018/run_iter018.py" benchmark --config "$ITER018_CONFIG" --output "$ITER018_RESULT"
