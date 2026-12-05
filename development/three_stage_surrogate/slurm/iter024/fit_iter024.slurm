#!/usr/bin/env bash
#SBATCH --partition=standard
#SBATCH --account=chopinsong
#SBATCH --qos=qual_qos_chopinsong
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=28
#SBATCH --time=36:00:00
#SBATCH --job-name=3stage_i024_fit
#SBATCH --output=fit_%j.out
#SBATCH --error=fit_%j.err
set -euo pipefail
/xdisk/chopinsong/tianyihu/elm-olmt/development/three_stage_surrogate/slurm/iter024/run_job_iter024.sh fit
