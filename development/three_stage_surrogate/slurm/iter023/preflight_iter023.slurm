#!/usr/bin/env bash
#SBATCH --partition=standard
#SBATCH --account=chopinsong
#SBATCH --qos=qual_qos_chopinsong
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --time=02:00:00
#SBATCH --job-name=3stage_i023_preflight
#SBATCH --output=preflight_%j.out
#SBATCH --error=preflight_%j.err
set -euo pipefail

readonly repo=/xdisk/chopinsong/tianyihu/elm-olmt
readonly root=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter023_ppe2_four_site_full_chain_robustness
readonly canonical="${repo}/development/three_stage_surrogate/slurm/iter023"
readonly attempt="${ITER023_ATTEMPT:?}"
readonly slot="${root}/runs/preflight/attempt_${attempt}"
readonly python=/home/u32/tianyihu/.local/share/mamba/envs/OLMT_puma/bin/python

test -n "${SLURM_JOB_ID:-}"
test -f "${repo}/development/hpc/puma.md"
test -f "${repo}/development/three_stage_surrogate/WORKFLOW.md"
test -f "${repo}/development/three_stage_surrogate/iterations/iter023.md"
test -f "${repo}/conda_envs/OLMT_puma.yml"
cd "${repo}"
test "$(pwd -P)" = "${repo}"
test "$(git rev-parse HEAD)" = c5a3f5de4f6cfc1ea35d68d03f874e6af12f5160
cmp -s "${slot}/submit_preflight.slurm" "${canonical}/preflight_iter023.slurm"
cmp -s "${slot}/submission_config.json" "${canonical}/iter023_config.json"
cmp -s "${slot}/execution_manifest.sha256" "${canonical}/iter023_execution_manifest.sha256"
sha256sum -c "${slot}/execution_manifest.sha256" > "${slot}/source_manifest_check.txt"
test -x "${python}"
test ! -e "${slot}/results"
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1
export XDG_CACHE_HOME="${slot}/.cache"
mkdir -p "${XDG_CACHE_HOME}"
printf 'compute_host=%s job_id=%s\n' "$(hostname)" "${SLURM_JOB_ID}"
/usr/bin/time -v "${python}" "${canonical}/run_iter023.py" preflight \
  --config "${slot}/submission_config.json" \
  --output "${slot}/results"
