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

readonly repo=/xdisk/chopinsong/tianyihu/elm-olmt
readonly root=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter025_ppe2_efc_l3s3_full_release
readonly canonical="${repo}/development/three_stage_surrogate/slurm/iter025"
readonly attempt="${ITER025_ATTEMPT:?}"
readonly slot="${root}/runs/uncertainty_validation/attempt_${attempt}"
readonly python=/home/u32/tianyihu/.local/share/mamba/envs/OLMT_puma/bin/python

test -n "${SLURM_JOB_ID:-}"
test -f "${repo}/development/hpc/puma.md"
test -f "${repo}/development/three_stage_surrogate/WORKFLOW.md"
test -f "${repo}/development/three_stage_surrogate/iterations/iter025.md"
test -f "${repo}/conda_envs/OLMT_puma.yml"
cd "${repo}"
test "$(pwd -P)" = "${repo}"
test "$(git rev-parse HEAD)" = 16c752f78850335be79c4b89bf0a917da5c51f96
cmp -s "${slot}/submit_uncertainty_validation.slurm" "${canonical}/uncertainty_validation_iter025.slurm"
cmp -s "${slot}/submission_config.json" "${canonical}/iter025_robustness_config.json"
cmp -s "${slot}/execution_manifest.sha256" "${canonical}/iter025_execution_manifest.sha256"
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
/usr/bin/time -v "${python}" "${canonical}/validate_uncertainty_iter025.py" \
  --output "${slot}/results"
