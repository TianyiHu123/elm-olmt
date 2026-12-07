#!/usr/bin/env bash
#SBATCH --account=chopinsong
#SBATCH --partition=standard
#SBATCH --qos=qual_qos_chopinsong
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --time=04:00:00
#SBATCH --array=0-3%4
#SBATCH --job-name=iter014-ppe2-initialize
#SBATCH --output=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter014_ppe2_integration_validation/initialization/logs/initialize_%A_%a.out
#SBATCH --error=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter014_ppe2_integration_validation/initialization/logs/initialize_%A_%a.err
set -euo pipefail
bash /xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter014_ppe2_integration_validation/submitted/initialization_001/run_initialize_ppe2.sh
