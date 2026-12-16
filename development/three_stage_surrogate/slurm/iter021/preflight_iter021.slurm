#!/usr/bin/env bash
#SBATCH --partition=standard
#SBATCH --account=chopinsong
#SBATCH --qos=qual_qos_chopinsong
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --time=01:00:00
#SBATCH --job-name=3stage_i021_pre
#SBATCH --output=preflight_%j.out
#SBATCH --error=preflight_%j.err
set -euo pipefail
readonly repo=/xdisk/chopinsong/tianyihu/elm-olmt
readonly run=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter021_ppe2_spinup_optimization_attribution
readonly canonical=${repo}/development/three_stage_surrogate/slurm/iter021
readonly attempt=${ITER021_ATTEMPT:?}
readonly slot=${run}/runs/preflight/attempt_${attempt}
readonly python=/home/u32/tianyihu/.local/share/mamba/envs/OLMT_puma/bin/python
test -n "${SLURM_JOB_ID:-}"
test "$(pwd -P)" = "${slot}"
printf 'compute_host=%s job_id=%s\n' "$(hostname)" "${SLURM_JOB_ID}"
test -f "${repo}/development/hpc/puma.md"
test -f "${repo}/development/three_stage_surrogate/WORKFLOW.md"
test -f "${repo}/development/three_stage_surrogate/iterations/iter021.md"
test -f "${repo}/conda_envs/OLMT_puma.yml"
cmp -s "${slot}/submit_preflight.slurm" "${canonical}/preflight_iter021.slurm"
cmp -s "${slot}/submission_config.json" "${canonical}/iter021_config.json"
cmp -s "${slot}/candidate_manifest.json" "${canonical}/candidate_manifest.json"
cmp -s "${slot}/execution_manifest.sha256" "${canonical}/iter021_execution_manifest.sha256"
cd "${repo}"
sha256sum -c "${slot}/execution_manifest.sha256" > "${slot}/source_manifest_check.txt"
test -x "${python}"
test ! -e "${slot}/results"
job-limits chopinsong > "${slot}/job_limits.txt"
if ! uquota > "${slot}/quota.txt" 2> "${slot}/quota_error.txt"; then
  printf 'compute_node_uquota_unavailable; pre-submit read-only quota evidence required\n' > "${slot}/quota_status.txt"
else
  printf 'compute_node_uquota_pass\n' > "${slot}/quota_status.txt"
fi
df -h "${run}" > "${slot}/filesystem.txt"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export XDG_CACHE_HOME="${slot}/.cache"
mkdir -p "${XDG_CACHE_HOME}"
/usr/bin/time -v "${python}" "${canonical}/screen_iter021.py" preflight \
  --config "${slot}/submission_config.json" \
  --candidates "${slot}/candidate_manifest.json" \
  --output "${slot}/results"
