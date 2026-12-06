#!/usr/bin/env bash
#SBATCH --partition=standard
#SBATCH --account=chopinsong
#SBATCH --qos=qual_qos_chopinsong
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --time=03:00:00
#SBATCH --job-name=iter012-initialize
#SBATCH --output=logs/initialize_%j.out
#SBATCH --error=logs/initialize_%j.err
set -euo pipefail
export ITER012_STAGE=initialize
test "${ITER012_SITE:-}" = ABBY || test "${ITER012_SITE:-}" = JERC
bash /xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter012_reusable_pipeline_production/submitted/run_stage.sh
