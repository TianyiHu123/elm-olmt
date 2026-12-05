#!/usr/bin/env bash
set -euo pipefail

readonly repo=/xdisk/chopinsong/tianyihu/elm-olmt
readonly root=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter024_ppe2_four_site_final_release
readonly canonical="${repo}/development/three_stage_surrogate/slurm/iter024"
readonly python=/home/u32/tianyihu/.local/share/mamba/envs/OLMT_puma/bin/python
readonly unit="${1:?unit required}"
readonly attempt="${ITER024_ATTEMPT:?attempt required}"
readonly slot_unit="$(test "${unit}" = fit_recovery && printf fit || printf '%s' "${unit}")"
readonly slot="${root}/runs/${slot_unit}/attempt_${attempt}"
readonly result="${slot}/results"

test -n "${SLURM_JOB_ID:-}"
test -f "${repo}/development/hpc/puma.md"
test -f "${repo}/development/three_stage_surrogate/WORKFLOW.md"
test -f "${repo}/development/three_stage_surrogate/iterations/iter024.md"
test -f "${repo}/conda_envs/OLMT_puma.yml"
test -x "${python}"
cd "${repo}"
test "$(pwd -P)" = "${repo}"
test "$(git rev-parse HEAD)" = 0c97bb4e5daa5bc9f749b2811f1faabc745930a7
cmp -s "${slot}/submit_${unit}.slurm" "${canonical}/${unit}_iter024.slurm"
cmp -s "${slot}/submission_config.json" "${canonical}/iter024_config.json"
cmp -s "${slot}/execution_manifest.sha256" "${canonical}/iter024_execution_manifest.sha256"
sha256sum -c "${slot}/execution_manifest.sha256" > "${slot}/source_manifest_check.txt"
test ! -e "${result}"
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1
export XDG_CACHE_HOME="${slot}/.cache"
mkdir -p "${XDG_CACHE_HOME}"
printf 'compute_host=%s job_id=%s unit=%s attempt=%s\n' "$(hostname)" "${SLURM_JOB_ID}" "${unit}" "${attempt}"

case "${unit}" in
  preflight)
    /usr/bin/time -v "${python}" "${canonical}/run_iter024.py" preflight \
      --config "${slot}/submission_config.json" --output "${result}"
    ;;
  fit)
    /usr/bin/time -v "${python}" "${canonical}/run_iter024.py" fit \
      --config "${slot}/submission_config.json" --output "${result}"
    ;;
  fit_recovery)
    readonly fit_root="${root}/runs/fit/attempt_${ITER024_FIT_ATTEMPT:?}/results"
    /usr/bin/time -v "${python}" "${canonical}/run_iter024.py" recover \
      --config "${slot}/submission_config.json" --fit-root "${fit_root}" --output "${result}"
    ;;
  evaluation)
    readonly fit_root="${root}/runs/fit/attempt_${ITER024_FIT_ATTEMPT:?}/results"
    if test -n "${ITER024_RECOVERY_ATTEMPT:-}"; then
      readonly recovery_arg=(--recovery-report "${root}/runs/fit/attempt_${ITER024_RECOVERY_ATTEMPT}/results/recovery_report.json")
    else
      readonly recovery_arg=()
    fi
    /usr/bin/time -v "${python}" "${canonical}/run_iter024.py" evaluate \
      --config "${slot}/submission_config.json" --fit-root "${fit_root}" \
      "${recovery_arg[@]}" --output "${result}"
    ;;
  staging)
    readonly fit_root="${root}/runs/fit/attempt_${ITER024_FIT_ATTEMPT:?}/results"
    readonly evaluation_root="${root}/runs/evaluation/attempt_${ITER024_EVAL_ATTEMPT:?}/results"
    if test -n "${ITER024_RECOVERY_ATTEMPT:-}"; then
      readonly recovery_arg=(--recovery-report "${root}/runs/fit/attempt_${ITER024_RECOVERY_ATTEMPT}/results/recovery_report.json")
    else
      readonly recovery_arg=()
    fi
    /usr/bin/time -v "${python}" "${canonical}/release_iter024.py" stage \
      --config "${slot}/submission_config.json" --fit-root "${fit_root}" \
      --evaluation-root "${evaluation_root}" "${recovery_arg[@]}" \
      --output "${root}/staging/candidate/attempt_${attempt}"
    ;;
  validation)
    /usr/bin/time -v "${python}" "${canonical}/release_iter024.py" validate \
      --config "${slot}/submission_config.json" \
      --candidate "${root}/staging/candidate/attempt_${ITER024_STAGE_ATTEMPT:?}/release_0001" \
      --validated "${root}/staging/validated/attempt_${attempt}/release_0001" \
      --evaluation-scratch "${root}/runs/evaluation/attempt_${ITER024_EVAL_ATTEMPT:?}/scratch" \
      --output "${result}"
    ;;
  publication)
    /usr/bin/time -v "${python}" "${canonical}/release_iter024.py" publish \
      --config "${slot}/submission_config.json" \
      --validated "${root}/staging/validated/attempt_${ITER024_VALIDATION_ATTEMPT:?}/release_0001" \
      --validation-report "${root}/runs/validation/attempt_${ITER024_VALIDATION_ATTEMPT:?}/results/validation_report.json" \
      --output "${result}"
    ;;
  *) printf 'invalid unit: %s\n' "${unit}" >&2; exit 2 ;;
esac
