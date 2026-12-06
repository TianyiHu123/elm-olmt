#!/usr/bin/env bash
#SBATCH --partition=standard
#SBATCH --account=chopinsong
#SBATCH --qos=qual_qos_chopinsong
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --time=02:00:00
#SBATCH --array=0-1%2
#SBATCH --job-name=iter013-site
#SBATCH --output=logs/site_%A_%a.out
#SBATCH --error=logs/site_%A_%a.err
set -euo pipefail
export ITER013_STAGE=site
bash /xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter013_ppe1_finalization_ppe2_readiness/submitted/run_stage.sh
