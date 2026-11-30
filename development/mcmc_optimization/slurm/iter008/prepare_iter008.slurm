#!/usr/bin/env bash
#SBATCH --account=chopinsong
#SBATCH --partition=standard
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --time=08:00:00
#SBATCH --array=0-1
#SBATCH --job-name=mcmc_i008_prepare
#SBATCH --output=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter008_initialization_move_matrix/logs/prepare_%A_%a.out
#SBATCH --error=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter008_initialization_move_matrix/logs/prepare_%A_%a.err
set -euo pipefail
readonly REPO_ROOT=/xdisk/chopinsong/tianyihu/elm-olmt-mcmc
readonly RUNTIME_ROOT=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter008_initialization_move_matrix
readonly SOURCE_MANIFEST="${RUNTIME_ROOT}/submitted/source.sha256"
readonly SUBMITTED_ROOT="${RUNTIME_ROOT}/submitted"
readonly PACKAGE_MANIFEST="${SUBMITTED_ROOT}/package.sha256"
readonly PYTHON=/home/u32/tianyihu/.local/share/mamba/envs/OLMT_puma/bin/python
printf 'Iter008 prepare job=%s task=%s node=%s workdir=%s\n' "${SLURM_JOB_ID:-unset}" "${SLURM_ARRAY_TASK_ID:-unset}" "${SLURM_JOB_NODELIST:-unset}" "$(pwd -P)"
test -n "${SLURM_JOB_ID:-}"
test -n "${SLURM_JOB_NODELIST:-}"
test "$(pwd -P)" = "${RUNTIME_ROOT}"
test "$(git -C "${REPO_ROOT}" branch --show-current)" = feature/mcmc-optimization
test "$(git -C "${REPO_ROOT}" rev-parse HEAD)" = 62e2ffa69c4d35b90208080b5a880079223e6b37
printf '%s  %s\n' "${ITER008_MANIFEST_SHA:?}" "${SOURCE_MANIFEST}" | sha256sum -c -
sha256sum -c "${SOURCE_MANIFEST}"
printf '%s  %s\n' "${ITER008_PACKAGE_SHA:?}" "${PACKAGE_MANIFEST}" | sha256sum -c -
sha256sum -c "${PACKAGE_MANIFEST}"
test -f "${RUNTIME_ROOT}/preflight/preflight_report.json"
export OMP_NUM_THREADS=1
export MKL_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1
export PYTHONPATH="${REPO_ROOT}"
export ITER008_SOURCE_MANIFEST="${SOURCE_MANIFEST}"
export ITER008_CONFIG="${SUBMITTED_ROOT}/iter008_config.json"
export ITER008_SUBMITTED_ROOT="${SUBMITTED_ROOT}"
case "${SLURM_ARRAY_TASK_ID}" in
  0) readonly SITE=ABBY ;;
  1) readonly SITE=JERC ;;
  *) exit 2 ;;
esac
readonly ATTEMPT="${ITER008_ATTEMPT:-1}"
"${PYTHON}" "${SUBMITTED_ROOT}/run_iter008.py" prepare --site "${SITE}" --attempt "${ATTEMPT}"
