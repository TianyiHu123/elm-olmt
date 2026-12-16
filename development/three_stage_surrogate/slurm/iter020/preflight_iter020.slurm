#!/usr/bin/env bash
#SBATCH --partition=standard
#SBATCH --account=chopinsong
#SBATCH --qos=qual_qos_chopinsong
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --time=02:00:00
#SBATCH --job-name=3stage_i020_pre
#SBATCH --output=preflight_%j.out
#SBATCH --error=preflight_%j.err
set -euo pipefail

readonly repo=/xdisk/chopinsong/tianyihu/elm-olmt
readonly run=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter020_ppe2_four_site_baseline
readonly unit=preflight
readonly attempt=${ITER020_ATTEMPT:?}
readonly slot=${run}/runs/${unit}/attempt_${attempt}
readonly python=/home/u32/tianyihu/.local/share/mamba/envs/OLMT_puma/bin/python
readonly canonical=${repo}/development/three_stage_surrogate/slurm/iter020

test -n "${SLURM_JOB_ID:-}"
printf 'compute_host=%s job_id=%s\n' "$(hostname)" "${SLURM_JOB_ID}"
test -f "${repo}/development/hpc/puma.md"
test -f "${repo}/development/three_stage_surrogate/WORKFLOW.md"
test -f "${repo}/development/three_stage_surrogate/iterations/iter020.md"
test -f "${repo}/conda_envs/OLMT_puma.yml"
cd "${repo}"
test "$(pwd -P)" = "${repo}"
test "$(git rev-parse HEAD)" = ef1468b32d5fcbe9eb1a9feacf7dcda659efd7db
cmp -s "${slot}/submit_${unit}.slurm" "${canonical}/${unit}_iter020.slurm"
cmp -s "${slot}/submission_config.json" "${canonical}/iter020_config.json"
cmp -s "${slot}/execution_manifest.sha256" "${canonical}/iter020_execution_manifest.sha256"
sha256sum -c "${slot}/execution_manifest.sha256" > "${slot}/source_manifest_check.txt"
test -x "${python}"
test ! -e "${slot}/results"
job-limits chopinsong > "${slot}/job_limits.txt"
uquota > "${slot}/quota.txt"
df -h "${run}" > "${slot}/filesystem.txt"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export XDG_CACHE_HOME="${slot}/.cache"
mkdir -p "${XDG_CACHE_HOME}"
/usr/bin/time -v "${python}" "${canonical}/run_iter020.py" preflight \
  --config "${slot}/submission_config.json" \
  --output "${slot}/results"
