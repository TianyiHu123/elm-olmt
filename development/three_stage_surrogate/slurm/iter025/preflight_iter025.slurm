#!/usr/bin/env bash
#SBATCH --partition=standard
#SBATCH --account=chopinsong
#SBATCH --qos=qual_qos_chopinsong
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --time=02:00:00
#SBATCH --job-name=3stage_i025_pre
#SBATCH --output=preflight_%j.out
#SBATCH --error=preflight_%j.err
set -euo pipefail
readonly repo=/xdisk/chopinsong/tianyihu/elm-olmt
readonly run=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter025_ppe2_efc_l3s3_full_release
readonly unit=preflight
readonly attempt=${ITER025_ATTEMPT:?}
readonly slot=${run}/runs/${unit}/attempt_${attempt}
readonly python=/home/u32/tianyihu/.local/share/mamba/envs/OLMT_puma/bin/python
test -f "${repo}/development/hpc/puma.md"
test -f "${repo}/development/three_stage_surrogate/WORKFLOW.md"
test -f "${repo}/development/three_stage_surrogate/iterations/iter025.md"
test -f "${repo}/conda_envs/OLMT_puma.yml"
cd "${repo}"
test -n "${SLURM_JOB_ID:-}"
printf 'compute_host=%s job_id=%s\n' "$(hostname)" "${SLURM_JOB_ID}"
test "$(git rev-parse HEAD)" = 16c752f78850335be79c4b89bf0a917da5c51f96
cmp -s "${slot}/submit_${unit}.slurm" "development/three_stage_surrogate/slurm/iter025/${unit}_iter025.slurm"
cmp -s "${slot}/submission_config.json" "development/three_stage_surrogate/slurm/iter025/iter025_input_config.json"
cmp -s "${slot}/execution_manifest.sha256" "development/three_stage_surrogate/slurm/iter025/iter025_execution_manifest.sha256"
sha256sum -c "${slot}/execution_manifest.sha256"
test -x "${python}"
sacctmgr -nP show assoc where user=tianyihu account=chopinsong partition=standard format=QOS | grep -Fq qual_qos_chopinsong
job-limits chopinsong > "${slot}/job_limits.txt"
/usr/bin/time -v "${python}" development/three_stage_surrogate/slurm/iter025/prepare_input_iter025.py preflight --config "${slot}/submission_config.json" --attempt "${attempt}"
