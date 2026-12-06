#!/usr/bin/env bash
#SBATCH --partition=standard
#SBATCH --account=chopinsong
#SBATCH --qos=qual_qos_chopinsong
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --time=24:00:00
#SBATCH --array=0-11
#SBATCH --job-name=iter012-JERC-production
#SBATCH --output=logs/production_JERC_%A_%a.out
#SBATCH --error=logs/production_JERC_%A_%a.err
set -euo pipefail
export ITER012_STAGE=production
export ITER012_SITE=JERC
bash /xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter012_reusable_pipeline_production/submitted/run_stage.sh
