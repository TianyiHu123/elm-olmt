#!/usr/bin/env bash
#SBATCH --partition=standard
#SBATCH --account=chopinsong
#SBATCH --qos=qual_qos_chopinsong
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=20
#SBATCH --time=24:00:00
#SBATCH --job-name=3stage_i025_pilot
#SBATCH --output=pilot_%j.out
#SBATCH --error=pilot_%j.err
set -euo pipefail

readonly repo=/xdisk/chopinsong/tianyihu/elm-olmt
readonly root=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter025_ppe2_efc_l3s3_full_release
readonly canonical="${repo}/development/three_stage_surrogate/slurm/iter025"
readonly attempt="${ITER025_ATTEMPT:?}"
readonly split="${ITER025_SPLIT:?}"
test "${split}" = 0 || test "${split}" = 1
readonly unit="pilot_${split}"
readonly slot="${root}/runs/${unit}/attempt_${attempt}"
readonly python=/home/u32/tianyihu/.local/share/mamba/envs/OLMT_puma/bin/python

test -n "${SLURM_JOB_ID:-}"
test -f "${repo}/development/hpc/puma.md"
test -f "${repo}/development/three_stage_surrogate/WORKFLOW.md"
test -f "${repo}/development/three_stage_surrogate/iterations/iter025.md"
test -f "${repo}/conda_envs/OLMT_puma.yml"
cd "${repo}"
test "$(pwd -P)" = "${repo}"
test "$(git rev-parse HEAD)" = 16c752f78850335be79c4b89bf0a917da5c51f96
cmp -s "${slot}/submit_pilot.slurm" "${canonical}/pilot_iter025.slurm"
cmp -s "${slot}/submission_config.json" "${canonical}/iter025_robustness_config.json"
cmp -s "${slot}/execution_manifest.sha256" "${canonical}/iter025_execution_manifest.sha256"
sha256sum -c "${slot}/execution_manifest.sha256" > "${slot}/source_manifest_check.txt"
test "$(cat "${root}/manifests/repeated_split_manifest.sha256")" = "$(sha256sum "${root}/manifests/repeated_split_manifest.json" | cut -d' ' -f1)"
test -x "${python}"
test ! -e "${slot}/results"
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1
export XDG_CACHE_HOME="${slot}/.cache"
mkdir -p "${XDG_CACHE_HOME}"
printf 'compute_host=%s job_id=%s split=%s\n' "$(hostname)" "${SLURM_JOB_ID}" "${split}"
/usr/bin/time -v "${python}" "${canonical}/run_robustness_iter025.py" leaf \
  --config "${slot}/submission_config.json" \
  --split-id "${split}" \
  --output "${slot}/results"
