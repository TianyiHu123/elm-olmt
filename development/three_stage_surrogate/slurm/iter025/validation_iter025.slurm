#!/usr/bin/env bash
#SBATCH --partition=standard
#SBATCH --account=chopinsong
#SBATCH --qos=qual_qos_chopinsong
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --time=04:00:00
#SBATCH --job-name=3stage_i025_validation
#SBATCH --output=validation_%j.out
#SBATCH --error=validation_%j.err
set -euo pipefail
/xdisk/chopinsong/tianyihu/elm-olmt/development/three_stage_surrogate/slurm/iter025/run_job_iter025.sh validation
