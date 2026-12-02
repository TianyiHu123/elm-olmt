#!/usr/bin/env bash
#SBATCH --partition=standard
#SBATCH --account=chopinsong
#SBATCH --qos=qual_qos_chopinsong
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --time=02:00:00
#SBATCH --job-name=mcmc_i009_prepare
#SBATCH --output=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter009_extended_mcmc_comparison/logs/prepare_%j.out
#SBATCH --error=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter009_extended_mcmc_comparison/logs/prepare_%j.err
set -euo pipefail
readonly REPO_ROOT=/xdisk/chopinsong/tianyihu/elm-olmt-mcmc
readonly RUNTIME_ROOT=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter009_extended_mcmc_comparison
readonly SUBMITTED_ROOT="${RUNTIME_ROOT}/submitted"
readonly SOURCE_MANIFEST="${SUBMITTED_ROOT}/source.sha256"
readonly PACKAGE_MANIFEST="${SUBMITTED_ROOT}/package.sha256"
readonly PYTHON=/home/u32/tianyihu/.local/share/mamba/envs/OLMT_puma/bin/python
printf 'Iter009 prepare job=%s task=%s node=%s workdir=%s\n' "${SLURM_JOB_ID:-unset}" "${SLURM_ARRAY_TASK_ID:-none}" "${SLURM_JOB_NODELIST:-unset}" "$(pwd -P)"
test -n "${SLURM_JOB_ID:-}"
test -n "${SLURM_JOB_NODELIST:-}"
test "$(pwd -P)" = "${RUNTIME_ROOT}"
test "$(git -C "${REPO_ROOT}" branch --show-current)" = feature/mcmc-optimization
test "$(git -C "${REPO_ROOT}" rev-parse HEAD)" = 94bf1273ffc73e772932236809fee37a9600f22d
printf '%s  %s\n' "${ITER009_MANIFEST_SHA:?}" "${SOURCE_MANIFEST}" | sha256sum -c -
sha256sum -c "${SOURCE_MANIFEST}"
printf '%s  %s\n' "${ITER009_PACKAGE_SHA:?}" "${PACKAGE_MANIFEST}" | sha256sum -c -
sha256sum -c "${PACKAGE_MANIFEST}"
readonly PREFLIGHT_SELECTOR="${RUNTIME_ROOT}/preflight/preflight_report.json"
test "$(jq -r '.result' "${PREFLIGHT_SELECTOR}")" = pass
preflight_attempt="$(jq -r '.attempt' "${PREFLIGHT_SELECTOR}")"
preflight_sha="$(jq -r '.report_sha256' "${PREFLIGHT_SELECTOR}")"
printf '%s  %s\n' "${preflight_sha}" "${RUNTIME_ROOT}/preflight/attempt_$(printf '%03d' "${preflight_attempt}")/preflight_report.json" | sha256sum -c -
export OMP_NUM_THREADS=1
export MKL_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1
export PYTHONPATH="${REPO_ROOT}"
export ITER009_SOURCE_MANIFEST="${SOURCE_MANIFEST}"
export ITER009_CONFIG="${SUBMITTED_ROOT}/iter009_config.json"
export ITER008_CONFIG="${REPO_ROOT}/development/mcmc_optimization/slurm/iter008/iter008_config.json"
"${PYTHON}" "${SUBMITTED_ROOT}/run_iter009.py" prepare --attempt "${ITER009_ATTEMPT:-1}"
