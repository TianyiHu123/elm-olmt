#!/usr/bin/env bash
#SBATCH --partition=standard
#SBATCH --account=chopinsong
#SBATCH --qos=qual_qos_chopinsong
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --time=02:00:00
#SBATCH --job-name=mcmc_i010_summary_fix
#SBATCH --output=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter010_topology_equifinality/logs/summary_fix_%j.out
#SBATCH --error=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter010_topology_equifinality/logs/summary_fix_%j.err
set -euo pipefail
readonly ROOT=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter010_topology_equifinality
readonly PYTHON=/home/u32/tianyihu/.local/share/mamba/envs/OLMT_puma/bin/python
test "$(pwd -P)" = "${ROOT}"
test "${ITER010_ATTEMPT:-}" = 2
sha256sum -c "${ROOT}/submitted/summary_correction.sha256"
exec "${PYTHON}" "${ROOT}/submitted/correct_summary_iter010.py"
