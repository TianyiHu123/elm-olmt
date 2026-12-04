#!/usr/bin/env bash
#SBATCH --job-name=mcmc_i011_preflight
#SBATCH --partition=standard
#SBATCH --account=chopinsong
#SBATCH --qos=qual_qos_chopinsong
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --time=01:00:00
#SBATCH --output=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter011_likelihood_production_preparation/logs/preflight_%j.out
#SBATCH --error=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter011_likelihood_production_preparation/logs/preflight_%j.err
set -euo pipefail
cd /xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter011_likelihood_production_preparation
export ITER011_STAGE=preflight ITER011_ATTEMPT=2
exec bash submitted/run_iter011.sh
