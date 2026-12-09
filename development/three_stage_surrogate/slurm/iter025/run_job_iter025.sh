#!/usr/bin/env bash
set -euo pipefail

readonly repo=/xdisk/chopinsong/tianyihu/elm-olmt
readonly root=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter025_ppe2_efc_l3s3_full_release
readonly canonical="${repo}/development/three_stage_surrogate/slurm/iter025"
readonly python=/home/u32/tianyihu/.local/share/mamba/envs/OLMT_puma/bin/python
readonly unit="${1:?unit required}"
readonly attempt="${ITER025_ATTEMPT:?attempt required}"
readonly slot="${root}/runs/${unit}/attempt_${attempt}"
readonly result="${slot}/results"

test -n "${SLURM_JOB_ID:-}"
test -f "${repo}/development/hpc/puma.md"
test -f "${repo}/development/three_stage_surrogate/WORKFLOW.md"
test -f "${repo}/development/three_stage_surrogate/iterations/iter025.md"
test -f "${repo}/conda_envs/OLMT_puma.yml"
test -x "${python}"
cd "${repo}"
test "$(pwd -P)" = "${repo}"
test "$(git rev-parse HEAD)" = 16c752f78850335be79c4b89bf0a917da5c51f96
cmp -s "${slot}/submit_${unit}.slurm" "${canonical}/${unit}_iter025.slurm"
cmp -s "${slot}/submission_config.json" "${canonical}/iter025_final_config.json"
cmp -s "${slot}/execution_manifest.sha256" "${canonical}/iter025_execution_manifest.sha256"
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
    /usr/bin/time -v "${python}" "${canonical}/run_final_iter025.py" preflight \
      --config "${slot}/submission_config.json" --output "${result}"
    ;;
  fit)
    /usr/bin/time -v "${python}" "${canonical}/run_final_iter025.py" fit \
      --config "${slot}/submission_config.json" --output "${result}"
    ;;
  fit_recovery)
    readonly fit_root="${root}/runs/fit/attempt_${ITER025_FIT_ATTEMPT:?}/results"
    /usr/bin/time -v "${python}" "${canonical}/run_final_iter025.py" recover \
      --config "${slot}/submission_config.json" --fit-root "${fit_root}" --output "${result}"
    ;;
  evaluation)
    readonly fit_root="${root}/runs/fit/attempt_${ITER025_FIT_ATTEMPT:?}/results"
    if test -n "${ITER025_RECOVERY_ATTEMPT:-}"; then
      readonly recovery_arg=(--recovery-report "${root}/runs/fit_recovery/attempt_${ITER025_RECOVERY_ATTEMPT}/results/recovery_report.json")
    else
      readonly recovery_arg=()
    fi
    /usr/bin/time -v "${python}" "${canonical}/run_final_iter025.py" evaluate \
      --config "${slot}/submission_config.json" --fit-root "${fit_root}" \
      "${recovery_arg[@]}" --output "${result}"
    ;;
  staging)
    readonly fit_root="${root}/runs/fit/attempt_${ITER025_FIT_ATTEMPT:?}/results"
    readonly evaluation_root="${root}/runs/evaluation/attempt_${ITER025_EVAL_ATTEMPT:?}/results"
    if test -n "${ITER025_RECOVERY_ATTEMPT:-}"; then
      readonly recovery_arg=(--recovery-report "${root}/runs/fit_recovery/attempt_${ITER025_RECOVERY_ATTEMPT}/results/recovery_report.json")
    else
      readonly recovery_arg=()
    fi
    /usr/bin/time -v "${python}" "${canonical}/release_iter025.py" stage \
      --config "${slot}/submission_config.json" --fit-root "${fit_root}" \
      --evaluation-root "${evaluation_root}" "${recovery_arg[@]}" \
      --output "${root}/staging/candidate/attempt_${attempt}"
    ;;
  validation)
    /usr/bin/time -v "${python}" "${canonical}/release_iter025.py" validate \
      --config "${slot}/submission_config.json" \
      --candidate "${root}/staging/candidate/attempt_${ITER025_STAGE_ATTEMPT:?}/release_0001" \
      --validated "${root}/staging/validated/attempt_${attempt}/release_0001" \
      --evaluation-scratch "${root}/runs/evaluation/attempt_${ITER025_EVAL_ATTEMPT:?}/scratch" \
      --output "${result}"
    env OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4 NUMEXPR_NUM_THREADS=4 \
      /usr/bin/time -v "${python}" "${canonical}/validate_consumer_iter025.py" \
      --release "${root}/staging/validated/attempt_${attempt}/release_0001" \
      --snapshot /xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe2_vertc_efc_l3s3/surrogate_input_data \
      --prior /xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe2_vertc_efc_l3s3/params \
      --output "${slot}/consumer_validation"
    ;;
  publication)
    readonly consumer_report="${root}/runs/validation/attempt_${ITER025_VALIDATION_ATTEMPT:?}/consumer_validation/consumer_validation_report.json"
    readonly validation_report="${root}/runs/validation/attempt_${ITER025_VALIDATION_ATTEMPT}/results/validation_report.json"
    readonly validated_release="${root}/staging/validated/attempt_${ITER025_VALIDATION_ATTEMPT}/release_0001"
    readonly staged_consumer_config="${root}/runs/validation/attempt_${ITER025_VALIDATION_ATTEMPT}/consumer_validation/efc_consumer_config.json"
    test -f "${consumer_report}"
    test "$(jq -r '.result' "${consumer_report}")" = pass
    test "$(sha256sum "${staged_consumer_config}" | cut -d' ' -f1)" = "$(jq -r '.consumer_config_sha256' "${consumer_report}")"
    test "$(jq -r '.release_manifest_sha256' "${consumer_report}")" = "$(jq -r '.validated_manifest_sha256' "${validation_report}")"
    test "$(jq -r '.catalog_sha256' "${consumer_report}")" = "$(jq -r '.catalog_preview_sha256' "${validation_report}")"
    test "$(sha256sum "${validated_release}/release_manifest.json" | cut -d' ' -f1)" = "$(jq -r '.release_manifest_sha256' "${consumer_report}")"
    env OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4 NUMEXPR_NUM_THREADS=4 \
      "${python}" "${canonical}/validate_consumer_iter025.py" --source-only
    /usr/bin/time -v "${python}" "${canonical}/release_iter025.py" publish \
      --config "${slot}/submission_config.json" \
      --validated "${validated_release}" \
      --validation-report "${validation_report}" \
      --output "${result}"
    readonly stable_release=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe2_vertc_efc_l3s3/surrogate_products/three_stage_abby_jerc_osbs_soap/release_0001
    test "$(sha256sum "${stable_release}/../catalog.json" | cut -d' ' -f1)" = "$(jq -r '.catalog_sha256' "${consumer_report}")"
    test "$(sha256sum "${stable_release}/release_manifest.json" | cut -d' ' -f1)" = "$(jq -r '.release_manifest_sha256' "${consumer_report}")"
    readonly consumer_tmp="${root}/handoff/.efc_consumer_config_${SLURM_JOB_ID}.json"
    jq --arg stable "${stable_release}" \
      '.surrogate.release_root=$stable | .surrogate.uncertainty_root=($stable+"/uncertainty/handoff")' \
      "${staged_consumer_config}" > "${consumer_tmp}"
    test ! -e "${root}/handoff/efc_consumer_config.json"
    mv "${consumer_tmp}" "${root}/handoff/efc_consumer_config.json"
    ;;
  *) printf 'invalid unit: %s\n' "${unit}" >&2; exit 2 ;;
esac
