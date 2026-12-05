#!/usr/bin/env bash
#SBATCH --partition=standard
#SBATCH --account=chopinsong
#SBATCH --qos=qual_qos_chopinsong
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --time=01:00:00
#SBATCH --job-name=3stage_i019_pre
#SBATCH --output=preflight_%j.out
#SBATCH --error=preflight_%j.err
set -euo pipefail
readonly repo=/xdisk/chopinsong/tianyihu/elm-olmt
readonly run=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter019_ppe2_data_init
readonly unit=preflight
readonly attempt=${ITER019_ATTEMPT:?}
readonly slot=${run}/runs/${unit}/attempt_${attempt}
readonly python=/home/u32/tianyihu/.local/share/mamba/envs/OLMT_puma/bin/python
cd "${repo}"
test -n "${SLURM_JOB_ID:-}"
printf 'compute_host=%s job_id=%s\n' "$(hostname)" "${SLURM_JOB_ID}"
test "$(git rev-parse HEAD)" = efe0b6626aa9bba71c25f74abe84feebdc186af2
cmp -s "${slot}/submit_${unit}.slurm" "development/three_stage_surrogate/slurm/iter019/${unit}_iter019.slurm"
cmp -s "${slot}/submission_config.json" "development/three_stage_surrogate/slurm/iter019/iter019_config.json"
cmp -s "${slot}/execution_manifest.sha256" "development/three_stage_surrogate/slurm/iter019/iter019_execution_manifest.sha256"
sha256sum -c "${slot}/execution_manifest.sha256"
test -x "${python}"
/usr/bin/sacctmgr -nP show assoc where user=tianyihu account=chopinsong partition=standard format=QOS | grep -Fq qual_qos_chopinsong
job-limits chopinsong > "${slot}/job_limits.txt"
/usr/bin/time -v "${python}" development/three_stage_surrogate/slurm/iter019/run_iter019.py preflight --config "${slot}/submission_config.json" --attempt "${attempt}"
