#!/usr/bin/env bash
#SBATCH --partition=standard
#SBATCH --account=chopinsong
#SBATCH --qos=qual_qos_chopinsong
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --time=08:00:00
#SBATCH --job-name=mcmc_i009_pooled_iqr
#SBATCH --output=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter009_extended_mcmc_comparison/logs/pooled_iqr_%j.out
#SBATCH --error=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter009_extended_mcmc_comparison/logs/pooled_iqr_%j.err
set -euo pipefail
readonly REPO_ROOT=/xdisk/chopinsong/tianyihu/elm-olmt-mcmc
readonly ROOT=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter009_extended_mcmc_comparison
readonly PACKAGE="${ROOT}/submitted/pooled_iqr_attempt_001"
readonly PYTHON=/home/u32/tianyihu/.local/share/mamba/envs/OLMT_puma/bin/python
test -n "${SLURM_JOB_ID:-}"
test -n "${SLURM_JOB_NODELIST:-}"
test "$(pwd -P)" = "${ROOT}"
test "$(git -C "${REPO_ROOT}" branch --show-current)" = feature/mcmc-optimization
test "$(git -C "${REPO_ROOT}" rev-parse HEAD)" = 94bf1273ffc73e772932236809fee37a9600f22d
printf '%s  %s\n' "${ITER009_POOLED_PACKAGE_SHA:?}" "${PACKAGE}/package.sha256" | sha256sum -c -
sha256sum -c "${PACKAGE}/package.sha256"
sha256sum -c "${ROOT}/submitted/source.sha256"
sha256sum -c "${ROOT}/submitted/package.sha256"
printf '%s  %s\n' "336fb53855691f81a0b8a9e95cb49bad9543e46afc8ab5214d599a3b3c2bb05a" "${ROOT}/diagnostics/attempt_001/comparison.json" | sha256sum -c -
export OMP_NUM_THREADS=1
export MKL_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1
export PYTHONPATH="${REPO_ROOT}"
"${PYTHON}" "${PACKAGE}/validate_pooled_iqr_iter009.py"
