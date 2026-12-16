#!/usr/bin/env bash
#SBATCH --partition=standard
#SBATCH --account=chopinsong
#SBATCH --qos=qual_qos_chopinsong
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --time=02:00:00
#SBATCH --job-name=3stage_i025_publication
#SBATCH --output=publication_%j.out
#SBATCH --error=publication_%j.err
set -euo pipefail
/xdisk/chopinsong/tianyihu/elm-olmt/development/three_stage_surrogate/slurm/iter025/run_job_iter025.sh publication
