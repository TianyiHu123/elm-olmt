#!/usr/bin/env bash
#SBATCH --partition=standard
#SBATCH --account=chopinsong
#SBATCH --qos=qual_qos_chopinsong
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --time=02:00:00
#SBATCH --job-name=iter012-synthesis
#SBATCH --output=logs/synthesis_%j.out
#SBATCH --error=logs/synthesis_%j.err
set -euo pipefail
export ITER012_STAGE=synthesis
bash /xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter012_reusable_pipeline_production/submitted/run_stage.sh
