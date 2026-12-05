#!/usr/bin/env bash
#SBATCH --partition=standard
#SBATCH --account=chopinsong
#SBATCH --qos=qual_qos_chopinsong
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=20
#SBATCH --time=24:00:00
#SBATCH --array=2-19
#SBATCH --job-name=3stage_i023_production
#SBATCH --output=production_%A_%a.out
#SBATCH --error=production_%A_%a.err
set -euo pipefail

readonly repo=/xdisk/chopinsong/tianyihu/elm-olmt
readonly root=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter023_ppe2_four_site_full_chain_robustness
readonly canonical="${repo}/development/three_stage_surrogate/slurm/iter023"
readonly attempt="${ITER023_ATTEMPT:?}"
readonly split="${SLURM_ARRAY_TASK_ID:?}"
test "${split}" -ge 2 && test "${split}" -le 19
readonly slot="${root}/runs/production/attempt_${attempt}"
readonly result="${slot}/repetition_$(printf '%02d' "${split}")"
readonly python=/home/u32/tianyihu/.local/share/mamba/envs/OLMT_puma/bin/python

test -n "${SLURM_JOB_ID:-}"
test -f "${repo}/development/hpc/puma.md"
test -f "${repo}/development/three_stage_surrogate/WORKFLOW.md"
test -f "${repo}/development/three_stage_surrogate/iterations/iter023.md"
test -f "${repo}/conda_envs/OLMT_puma.yml"
cd "${repo}"
test "$(pwd -P)" = "${repo}"
test "$(git rev-parse HEAD)" = c5a3f5de4f6cfc1ea35d68d03f874e6af12f5160
cmp -s "${slot}/submit_production.slurm" "${canonical}/production_iter023.slurm"
cmp -s "${slot}/submission_config.json" "${canonical}/iter023_config.json"
cmp -s "${slot}/execution_manifest.sha256" "${canonical}/iter023_execution_manifest.sha256"
sha256sum -c "${slot}/execution_manifest.sha256" > "${slot}/source_manifest_check_${split}.txt"
test "$(cat "${root}/manifests/repeated_split_manifest.sha256")" = "$(sha256sum "${root}/manifests/repeated_split_manifest.json" | cut -d' ' -f1)"
test -x "${python}"
test ! -e "${result}"
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1
export XDG_CACHE_HOME="${slot}/.cache_${split}"
mkdir -p "${XDG_CACHE_HOME}"
printf 'compute_host=%s job_id=%s split=%s\n' "$(hostname)" "${SLURM_JOB_ID}" "${split}"
/usr/bin/time -v "${python}" "${canonical}/run_iter023.py" leaf \
  --config "${slot}/submission_config.json" \
  --split-id "${split}" \
  --output "${result}"
