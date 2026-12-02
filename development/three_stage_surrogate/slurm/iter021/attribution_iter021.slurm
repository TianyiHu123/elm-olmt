#!/usr/bin/env bash
#SBATCH --partition=standard
#SBATCH --account=chopinsong
#SBATCH --qos=qual_qos_chopinsong
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --time=03:00:00
#SBATCH --job-name=3stage_i021_attr
#SBATCH --output=attribution_%j.out
#SBATCH --error=attribution_%j.err
set -euo pipefail
readonly repo=/xdisk/chopinsong/tianyihu/elm-olmt
readonly run=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter021_ppe2_spinup_optimization_attribution
readonly canonical=${repo}/development/three_stage_surrogate/slurm/iter021
readonly attempt=${ITER021_ATTEMPT:?}
readonly slot=${run}/runs/attribution/attempt_${attempt}
readonly python=/home/u32/tianyihu/.local/share/mamba/envs/OLMT_puma/bin/python
test -n "${SLURM_JOB_ID:-}"
test "$(pwd -P)" = "${slot}"
printf 'compute_host=%s job_id=%s\n' "$(hostname)" "${SLURM_JOB_ID}"
test -f "${repo}/development/hpc/puma.md"
test -f "${repo}/development/three_stage_surrogate/WORKFLOW.md"
test -f "${repo}/development/three_stage_surrogate/iterations/iter021.md"
test -f "${repo}/conda_envs/OLMT_puma.yml"
cmp -s "${slot}/submit_attribution.slurm" "${canonical}/attribution_iter021.slurm"
cmp -s "${slot}/submission_config.json" "${canonical}/iter021_config.json"
cmp -s "${slot}/candidate_manifest.json" "${canonical}/candidate_manifest.json"
cmp -s "${slot}/execution_manifest.sha256" "${canonical}/iter021_execution_manifest.sha256"
cd "${repo}"
sha256sum -c "${slot}/execution_manifest.sha256" > "${slot}/source_manifest_check.txt"
test -x "${python}"
test ! -e "${slot}/results"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export XDG_CACHE_HOME="${slot}/.cache"
mkdir -p "${XDG_CACHE_HOME}"
/usr/bin/time -v "${python}" "${canonical}/attribute_iter021.py" \
  --config "${slot}/submission_config.json" \
  --candidates "${slot}/candidate_manifest.json" \
  --output "${slot}/results"
"${python}" "${canonical}/validate_iter021.py" attribution \
  --output "${slot}/results"
