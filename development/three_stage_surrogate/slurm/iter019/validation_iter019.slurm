#!/usr/bin/env bash
#SBATCH --partition=standard
#SBATCH --account=chopinsong
#SBATCH --qos=qual_qos_chopinsong
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --time=24:00:00
#SBATCH --job-name=3stage_i019_val
#SBATCH --output=validation_%j.out
#SBATCH --error=validation_%j.err
set -euo pipefail
readonly repo=/xdisk/chopinsong/tianyihu/elm-olmt
readonly run=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter019_ppe2_data_init
readonly unit=validation
readonly attempt=${ITER019_ATTEMPT:?}
readonly conversion_attempt=${ITER019_CONVERSION_ATTEMPT:?}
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
/usr/bin/time -v "${python}" development/three_stage_surrogate/slurm/iter019/validate_iter019.py --config "${slot}/submission_config.json" --conversion-attempt "${conversion_attempt}"
