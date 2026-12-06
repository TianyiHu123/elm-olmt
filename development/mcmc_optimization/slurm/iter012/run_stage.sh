#!/usr/bin/env bash
set -euo pipefail

readonly REPO_ROOT=/xdisk/chopinsong/tianyihu/elm-olmt-mcmc
readonly RUN_ROOT=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter012_reusable_pipeline_production
readonly PACKAGE="${RUN_ROOT}/submitted"
readonly CONFIG="${PACKAGE}/config.json"
readonly PYTHON=/home/u32/tianyihu/.local/share/mamba/envs/OLMT_puma/bin/python
readonly PLAN_SHA=73b4771779f0fc8e5c74123aa25c4ff061770b3825f40f9017633e9daeae59f8
readonly BASE_COMMIT=9f506e49d197315c1ca5ff25e8f7fc45b161c80b
readonly STAGE="${ITER012_STAGE:?missing stage}"
readonly SITE="${ITER012_SITE:-}"
readonly ATTEMPT="${ITER012_ATTEMPT:-1}"
readonly STORAGE_CAP=68719476736
readonly HISTORICAL_SOURCE_SHA=c1480f7059373b5e7ccfe881312285946cfe53b7c6ec8e16c8539314496732dd
readonly HISTORICAL_PACKAGE_SHA=40630c69824420f5b7f7cf3a68b1ef4418079902e436564cec6fd906ac17d154
readonly HISTORICAL_CONFIG_SHA=eed8d352ba65ddde752db1e51a37de6ae287c4277c2cd5833048bb11f60f170a
readonly PRIOR_FOUR_THREAD_SOURCE_SHA=6fdf6583350a8fbd42060735463403f4a403df8cafa2019ae3177c14f71011b5
readonly PRIOR_FOUR_THREAD_PACKAGE_SHA=abf13059a6ddcddb81216338979c4b55c629353e14a91b2e672054b3c7a90ab6
readonly PRIOR_FOUR_THREAD_CONFIG_SHA=3e195168da119fddb2d9cc8b56b854ff6ddc186afab51b80dc898cb219a7d6b8
readonly SITE_POSTPROCESS_SOURCE_SHA=3d2cac6a0aa662c86bd9f8d337534365c332fddc417b6ac36c24399d819a2403
readonly SITE_POSTPROCESS_PACKAGE_SHA=3d24a5ad543e3a8462910a22f763867a2ef5e58d0f9d0843eecf7bb57fd90798
readonly SITE_POSTPROCESS_CONFIG_SHA=3e195168da119fddb2d9cc8b56b854ff6ddc186afab51b80dc898cb219a7d6b8
readonly ORIGINAL_SYNTHESIS_SOURCE_SHA=e4547e7edcd19e66f1c604028754251b58de0880ff10522614969b2d62dbce02
readonly ORIGINAL_SYNTHESIS_PACKAGE_SHA=c9f44b88a363b7b8deeee75c159d624e8d74bd46329ddd5340d9aea6872b3b6e
readonly REVISED_THREADS_ROOT="${RUN_ROOT}/validation/thread_selection_v2"

test -n "${SLURM_JOB_ID:-}"
test -n "${SLURM_JOB_NODELIST:-}"
test "${SLURM_CPUS_PER_TASK:-}" = 4
test "$(pwd -P)" = "${RUN_ROOT}"
test -f "${REPO_ROOT}/development/hpc/puma_mcmc_worktree.md"
test -f "${REPO_ROOT}/development/mcmc_optimization/WORKFLOW.md"
test -x "${PYTHON}"
test "$(git -C "${REPO_ROOT}" branch --show-current)" = feature/mcmc-optimization
test "$(git -C "${REPO_ROOT}" rev-parse HEAD)" = "${BASE_COMMIT}"
test "$(sha256sum "${REPO_ROOT}/development/mcmc_optimization/MCMC_OPTIMIZATION_PLAN.md" | cut -d' ' -f1)" = "${PLAN_SHA}"
sha256sum -c "${PACKAGE}/source.sha256" >/dev/null
sha256sum -c "${PACKAGE}/package.sha256" >/dev/null
test "$(jq -r '.schema' "${CONFIG}")" = mcmc-calibration-ppe1-production-v1
test "$(jq -r '.plan_sha256' "${CONFIG}")" = "${PLAN_SHA}"
export PYTHONPATH="${REPO_ROOT}"

check_storage() {
  local used
  used="$(du -sb "${RUN_ROOT}" | cut -f1)"
  [[ "${used}" =~ ^[0-9]+$ ]]
  if (( used > STORAGE_CAP )); then
    echo "Iter012 new-root storage cap exceeded: ${used} > ${STORAGE_CAP}" >&2
    return 1
  fi
}

set_threads() {
  local count="$1"
  [[ "${count}" =~ ^[124]$ ]]
  export OMP_NUM_THREADS="${count}"
  export OPENBLAS_NUM_THREADS="${count}"
  export MKL_NUM_THREADS="${count}"
  export NUMEXPR_NUM_THREADS="${count}"
}

require_gate() {
  local key="$1"
  local gate="${RUN_ROOT}/validation/${key}_pass.json"
  local manifest="${RUN_ROOT}/validation/${key}_outputs.sha256"
  test -s "${gate}"
  test -s "${manifest}"
  test "$(jq -r '.result' "${gate}")" = pass
  test "$(jq -r '.source_manifest_sha256' "${gate}")" = "$(sha256sum "${PACKAGE}/source.sha256" | cut -d' ' -f1)"
  test "$(jq -r '.package_manifest_sha256' "${gate}")" = "$(sha256sum "${PACKAGE}/package.sha256" | cut -d' ' -f1)"
  test "$(jq -r '.output_manifest_sha256' "${gate}")" = "$(sha256sum "${manifest}" | cut -d' ' -f1)"
  sha256sum -c "${manifest}" >/dev/null
}

require_historical_gate() {
  local key="$1"
  local expected_job expected_source expected_package expected_config archive
  case "${key}" in
    preflight_ABBY|preflight_JERC|initialize_ABBY)
      expected_source="${HISTORICAL_SOURCE_SHA}"
      expected_package="${HISTORICAL_PACKAGE_SHA}"
      expected_config="${HISTORICAL_CONFIG_SHA}"
      archive="${RUN_ROOT}/manifests/submitted_before_four_thread_amendment"
      case "${key}" in
        preflight_ABBY) expected_job=24969129 ;;
        preflight_JERC) expected_job=24969130 ;;
        initialize_ABBY) expected_job=24969209 ;;
      esac
      ;;
    thread_selection_v2_ABBY|restart_ABBY)
      expected_source="${PRIOR_FOUR_THREAD_SOURCE_SHA}"
      expected_package="${PRIOR_FOUR_THREAD_PACKAGE_SHA}"
      expected_config="${PRIOR_FOUR_THREAD_CONFIG_SHA}"
      archive="${RUN_ROOT}/manifests/submitted_before_jerc_pool_fix"
      expected_job=24969244
      ;;
    initialize_JERC|postprocess_ABBY|postprocess_JERC)
      expected_source="${SITE_POSTPROCESS_SOURCE_SHA}"
      expected_package="${SITE_POSTPROCESS_PACKAGE_SHA}"
      expected_config="${SITE_POSTPROCESS_CONFIG_SHA}"
      archive="${RUN_ROOT}/manifests/submitted_before_synthesis_correction"
      case "${key}" in
        initialize_JERC) expected_job=24969298 ;;
        postprocess_ABBY) expected_job=24971651 ;;
        postprocess_JERC) expected_job=24972116 ;;
      esac
      ;;
    synthesis)
      expected_source="${ORIGINAL_SYNTHESIS_SOURCE_SHA}"
      expected_package="${ORIGINAL_SYNTHESIS_PACKAGE_SHA}"
      expected_config="${SITE_POSTPROCESS_CONFIG_SHA}"
      archive="${RUN_ROOT}/manifests/submitted_before_f11_correction"
      expected_job=24972274
      ;;
    *) echo "unapproved historical gate: ${key}" >&2; return 1 ;;
  esac
  local gate="${RUN_ROOT}/validation/${key}_pass.json"
  local manifest="${RUN_ROOT}/validation/${key}_outputs.sha256"
  test "$(sha256sum "${archive}/source.sha256" | cut -d' ' -f1)" = "${expected_source}"
  test "$(sha256sum "${archive}/package.sha256" | cut -d' ' -f1)" = "${expected_package}"
  test "$(sha256sum "${archive}/config.json" | cut -d' ' -f1)" = "${expected_config}"
  test "$(jq -r '.result' "${gate}")" = pass
  test "$(jq -r '.job_id' "${gate}")" = "${expected_job}"
  test "$(jq -r '.source_manifest_sha256' "${gate}")" = "${expected_source}"
  test "$(jq -r '.package_manifest_sha256' "${gate}")" = "${expected_package}"
  test "$(jq -r '.output_manifest_sha256' "${gate}")" = "$(sha256sum "${manifest}" | cut -d' ' -f1)"
  sha256sum -c "${manifest}" >/dev/null
}

write_gate() {
  local key="$1"
  local result="$2"
  local manifest="${RUN_ROOT}/validation/${key}_outputs.sha256"
  local gate="${RUN_ROOT}/validation/${key}_pass.json"
  local artifact_root="${3:-}"
  if test -z "${artifact_root}"; then
    case "${STAGE}" in
      preflight) artifact_root="${RUN_ROOT}/preflight/${SITE}" ;;
      initialize) artifact_root="${RUN_ROOT}/initialization/${SITE}" ;;
      restart) artifact_root="${RUN_ROOT}/validation/${SITE}" ;;
      production) artifact_root="$(dirname "${result}")" ;;
      postprocess) artifact_root="${RUN_ROOT}/products/${SITE}" ;;
      synthesis) artifact_root="${RUN_ROOT}/cross_site" ;;
      figure_correction) artifact_root="${RUN_ROOT}/cross_site" ;;
    esac
  fi
  test ! -e "${gate}"
  test -s "${result}"
  test -d "${artifact_root}"
  if test "${STAGE}" = synthesis || test "${STAGE}" = figure_correction; then
    { find "${RUN_ROOT}/cross_site" "${RUN_ROOT}/figures" -type f -print0
      printf '%s\0' "${RUN_ROOT}/summary.md" "${RUN_ROOT}/products/selected_parameter_vectors.json"
    } | sort -z -u | xargs -0 -r sha256sum > "${manifest}"
  else
    find "${artifact_root}" -type f -print0 | sort -z | xargs -0 -r sha256sum > "${manifest}"
  fi
  test -s "${manifest}"
  jq -n \
    --arg key "${key}" \
    --arg result_path "${result}" \
    --arg source "$(sha256sum "${PACKAGE}/source.sha256" | cut -d' ' -f1)" \
    --arg package "$(sha256sum "${PACKAGE}/package.sha256" | cut -d' ' -f1)" \
    --arg outputs "$(sha256sum "${manifest}" | cut -d' ' -f1)" \
    --arg job "${SLURM_JOB_ID}" \
    '{schema:"mcmc-calibration-stage-gate-v1",work_unit:$key,result:"pass",result_path:$result_path,source_manifest_sha256:$source,package_manifest_sha256:$package,output_manifest_sha256:$outputs,job_id:$job}' > "${gate}"
}

select_four_threads_from_recorded_probes() {
  require_historical_gate "preflight_${SITE}"
  local selection="${REVISED_THREADS_ROOT}/${SITE}/selected_threads.json"
  set_threads 1
  "${PYTHON}" "${REPO_ROOT}/preflight_calibration.py" \
    --config "${CONFIG}" --site "${SITE}" --mode choose \
    --selection-output "${selection}"
  test "$(jq -r '.threads' "${selection}")" = 4
  test "$(jq -r '.numerical_eligibility["4"].eligible' "${selection}")" = true
  write_gate "thread_selection_v2_${SITE}" "${selection}" "${REVISED_THREADS_ROOT}/${SITE}"
}

check_storage
case "${STAGE}" in
  preflight)
    test -n "${SITE}"
    for count in 1 2 4; do
      set_threads "${count}"
      "${PYTHON}" "${REPO_ROOT}/preflight_calibration.py" \
        --config "${CONFIG}" --site "${SITE}" --mode probe --threads "${count}"
    done
    set_threads 1
    "${PYTHON}" "${REPO_ROOT}/preflight_calibration.py" \
      --config "${CONFIG}" --site "${SITE}" --mode choose
    write_gate "preflight_${SITE}" "${RUN_ROOT}/preflight/${SITE}/selected_threads.json"
    ;;
  initialize)
    test "${SITE}" = JERC
    test "${ITER012_RECOVERY:-}" = JERC_POOL_CACHE_V1
    select_four_threads_from_recorded_probes
    set_threads 4
    "${PYTHON}" "${REPO_ROOT}/initialize_calibration.py" \
      --config "${CONFIG}" --site "${SITE}" \
      --resume-cache-manifest "${PACKAGE}/jerc_recovery_cache.json"
    write_gate "initialize_${SITE}" "${RUN_ROOT}/initialization/${SITE}/initialization.json"
    ;;
  restart)
    test -n "${SITE}"
    if test "${SITE}" = ABBY; then
      echo "ABBY restart validation already completed under preserved four-thread package" >&2
      exit 2
    else
      require_gate initialize_JERC
      require_gate thread_selection_v2_JERC
    fi
    local_threads="$(jq -r '.threads' "${REVISED_THREADS_ROOT}/${SITE}/selected_threads.json")"
    set_threads "${local_threads}"
    "${PYTHON}" "${REPO_ROOT}/validate_calibration_restart.py" \
      --config "${CONFIG}" --site "${SITE}" --threads "${local_threads}"
    write_gate "restart_${SITE}" "${RUN_ROOT}/validation/${SITE}/restart_report.json"
    ;;
  production)
    test -n "${SITE}"
    [[ "${SLURM_ARRAY_TASK_ID:-}" =~ ^([0-9]|1[01])$ ]]
    if test "${SITE}" = ABBY; then
      require_historical_gate restart_ABBY
      require_historical_gate thread_selection_v2_ABBY
    else
      require_gate restart_JERC
      require_gate thread_selection_v2_JERC
    fi
    local_threads="$(jq -r '.threads' "${REVISED_THREADS_ROOT}/${SITE}/selected_threads.json")"
    set_threads "${local_threads}"
    "${PYTHON}" "${REPO_ROOT}/sample_calibration.py" \
      --config "${CONFIG}" --site "${SITE}" --task "${SLURM_ARRAY_TASK_ID}" \
      --threads "${local_threads}" --attempt "${ATTEMPT}"
    target_slot=$((SLURM_ARRAY_TASK_ID / 6))
    population=$((SLURM_ARRAY_TASK_ID % 6))
    target_id="$(jq -r ".target_ids[${target_slot}]" "${RUN_ROOT}/initialization/${SITE}/routing.json")"
    result="${RUN_ROOT}/runs/${SITE}/${target_id}/population_${population}/attempt_$(printf '%03d' "${ATTEMPT}")/sample_report.json"
    write_gate "production_${SITE}_${SLURM_ARRAY_TASK_ID}_attempt_${ATTEMPT}" "${result}"
    ;;
  postprocess)
    test -n "${SITE}"
    for target_task in $(seq 0 11); do
      found=0
      for candidate_attempt in 1 2; do
        if test -f "${RUN_ROOT}/validation/production_${SITE}_${target_task}_attempt_${candidate_attempt}_pass.json"; then
          require_gate "production_${SITE}_${target_task}_attempt_${candidate_attempt}"
          found=$((found+1))
        fi
      done
      test "${found}" -eq 1
    done
    if test "${SITE}" = ABBY; then
      require_historical_gate thread_selection_v2_ABBY
    else
      require_gate thread_selection_v2_JERC
    fi
    set_threads "$(jq -r '.threads' "${REVISED_THREADS_ROOT}/${SITE}/selected_threads.json")"
    "${PYTHON}" "${REPO_ROOT}/postprocess_calibration.py" --config "${CONFIG}" --site "${SITE}"
    write_gate "postprocess_${SITE}" "${RUN_ROOT}/products/${SITE}/postprocessing_report.json"
    ;;
  synthesis)
    require_historical_gate initialize_ABBY
    require_historical_gate initialize_JERC
    for site in ABBY JERC; do
      require_historical_gate "postprocess_${site}"
    done
    set_threads 1
    "${PYTHON}" "${REPO_ROOT}/synthesize_calibration.py" --config "${CONFIG}"
    write_gate synthesis "${RUN_ROOT}/cross_site/synthesis_report.json"
    ;;
  figure_correction)
    require_historical_gate synthesis
    test -s "${RUN_ROOT}/failed_attempts/synthesis_f11_original_completed_output/figures/F11_chain_health_threading.png"
    set_threads 1
    "${PYTHON}" "${REPO_ROOT}/correct_calibration_figure.py" --config "${CONFIG}"
    write_gate figure_correction "${RUN_ROOT}/cross_site/f11_correction_report.json"
    ;;
  *) echo "unsupported Iter012 stage: ${STAGE}" >&2; exit 2 ;;
esac
check_storage
