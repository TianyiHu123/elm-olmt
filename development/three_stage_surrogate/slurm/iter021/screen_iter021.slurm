#!/usr/bin/env bash
#SBATCH --partition=standard
#SBATCH --account=chopinsong
#SBATCH --qos=qual_qos_chopinsong
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --time=02:00:00
#SBATCH --array=0-23%8
#SBATCH --job-name=3stage_i021_screen
#SBATCH --output=screen_%A_%a.out
#SBATCH --error=screen_%A_%a.err
set -euo pipefail
readonly repo=/xdisk/chopinsong/tianyihu/elm-olmt
readonly run=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter021_ppe2_spinup_optimization_attribution
readonly canonical=${repo}/development/three_stage_surrogate/slurm/iter021
readonly attempt=${ITER021_ATTEMPT:?}
readonly candidate_id=${SLURM_ARRAY_TASK_ID:?}
readonly slot=${run}/runs/screen/attempt_${attempt}
readonly python=/home/u32/tianyihu/.local/share/mamba/envs/OLMT_puma/bin/python
test -n "${SLURM_JOB_ID:-}"
test "$(pwd -P)" = "${slot}"
printf 'compute_host=%s job_id=%s candidate=%s\n' "$(hostname)" "${SLURM_JOB_ID}" "${candidate_id}"
test -f "${repo}/development/hpc/puma.md"
test -f "${repo}/development/three_stage_surrogate/WORKFLOW.md"
test -f "${repo}/development/three_stage_surrogate/iterations/iter021.md"
test -f "${repo}/conda_envs/OLMT_puma.yml"
cmp -s "${slot}/submit_screen.slurm" "${canonical}/screen_iter021.slurm"
cmp -s "${slot}/submission_config.json" "${canonical}/iter021_config.json"
cmp -s "${slot}/candidate_manifest.json" "${canonical}/candidate_manifest.json"
cmp -s "${slot}/execution_manifest.sha256" "${canonical}/iter021_execution_manifest.sha256"
cd "${repo}"
sha256sum -c "${slot}/execution_manifest.sha256" > "${slot}/source_manifest_check_${candidate_id}.txt"
test -x "${python}"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export XDG_CACHE_HOME="${slot}/.cache_${SLURM_JOB_ID}"
mkdir -p "${XDG_CACHE_HOME}"
label="$(printf '%02d' "${candidate_id}")"
/usr/bin/time -v "${python}" "${canonical}/screen_iter021.py" screen \
  --config "${slot}/submission_config.json" \
  --candidates "${slot}/candidate_manifest.json" \
  --candidate-id "${candidate_id}" \
  --output "${slot}/results/candidate_${label}"
