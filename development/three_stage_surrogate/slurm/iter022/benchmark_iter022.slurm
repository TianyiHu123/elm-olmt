#!/usr/bin/env bash
#SBATCH --partition=standard
#SBATCH --account=chopinsong
#SBATCH --qos=qual_qos_chopinsong
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --time=04:00:00
#SBATCH --job-name=3stage_i022_bench
#SBATCH --output=benchmark_%j.out
#SBATCH --error=benchmark_%j.err
set -euo pipefail
readonly repo=/xdisk/chopinsong/tianyihu/elm-olmt
readonly run=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter022_ppe2_final_spinup_threading
readonly canonical=${repo}/development/three_stage_surrogate/slurm/iter022
readonly attempt=${ITER022_ATTEMPT:?}
readonly slot=${run}/runs/benchmark/attempt_${attempt}
readonly python=/home/u32/tianyihu/.local/share/mamba/envs/OLMT_puma/bin/python
test -n "${SLURM_JOB_ID:-}"
test "$(pwd -P)" = "${slot}"
printf 'compute_host=%s job_id=%s\n' "$(hostname)" "${SLURM_JOB_ID}"
test -f "${repo}/development/hpc/puma.md"
test -f "${repo}/development/three_stage_surrogate/WORKFLOW.md"
test -f "${repo}/development/three_stage_surrogate/iterations/iter022.md"
test -f "${repo}/conda_envs/OLMT_puma.yml"
cmp -s "${slot}/submit_benchmark.slurm" "${canonical}/benchmark_iter022.slurm"
cmp -s "${slot}/submission_config.json" "${canonical}/iter022_config.json"
cmp -s "${slot}/candidate_manifest.json" "${canonical}/candidate_manifest.json"
cmp -s "${slot}/execution_manifest.sha256" "${canonical}/iter022_execution_manifest.sha256"
cd "${repo}"
sha256sum -c "${slot}/execution_manifest.sha256" > "${slot}/source_manifest_check.txt"
test -x "${python}"
test ! -e "${slot}/results"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export XDG_CACHE_HOME="${slot}/.cache"
mkdir -p "${XDG_CACHE_HOME}"
/usr/bin/time -v "${python}" "${canonical}/benchmark_iter022.py" run \
  --config "${slot}/submission_config.json" \
  --output "${slot}/results"
