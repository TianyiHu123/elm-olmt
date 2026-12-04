#!/usr/bin/env bash
#SBATCH --job-name=mcmc_i011_jerc_sampler
#SBATCH --partition=standard
#SBATCH --account=chopinsong
#SBATCH --qos=qual_qos_chopinsong
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --time=02:00:00
#SBATCH --array=0-5
#SBATCH --output=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter011_likelihood_production_preparation/logs/sample_jerc_%A_%a.out
#SBATCH --error=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter011_likelihood_production_preparation/logs/sample_jerc_%A_%a.err
set -euo pipefail
cd /xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter011_likelihood_production_preparation
export ITER011_STAGE=sample ITER011_SITE=JERC ITER011_TASK="${SLURM_ARRAY_TASK_ID}"
exec bash submitted/run_iter011.sh
