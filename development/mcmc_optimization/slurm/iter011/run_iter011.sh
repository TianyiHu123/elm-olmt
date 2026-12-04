#!/usr/bin/env bash
set -euo pipefail
readonly REPO=/xdisk/chopinsong/tianyihu/elm-olmt-mcmc
readonly ROOT=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter011_likelihood_production_preparation
readonly PACKAGE="${ROOT}/submitted"
readonly PYTHON=/home/u32/tianyihu/.local/share/mamba/envs/OLMT_puma/bin/python
readonly PLAN_SHA=fbdf858b7254ac81962ddd81942e8f74ce8eb81f52cedad6d51838a34a8872f2
readonly BASE_COMMIT=1e36e03
readonly STAGE="${ITER011_STAGE:?missing stage}"
readonly SITE="${ITER011_SITE:-}"
readonly TASK="${ITER011_TASK:-}"
readonly ATTEMPT="${ITER011_ATTEMPT:-1}"
[[ "${ATTEMPT}" =~ ^[1-7]$ ]]
test -n "${SLURM_JOB_ID:-}"
test -n "${SLURM_JOB_NODELIST:-}"
test "$(pwd -P)" = "${ROOT}"
test "$(git -C "${REPO}" branch --show-current)" = feature/mcmc-optimization
test "$(git -C "${REPO}" rev-parse --short HEAD)" = "${BASE_COMMIT}"
test "$(sha256sum "${REPO}/development/mcmc_optimization/MCMC_OPTIMIZATION_PLAN.md" | cut -d' ' -f1)" = "${PLAN_SHA}"
sha256sum -c "${PACKAGE}/source.sha256" >/dev/null
sha256sum -c "${PACKAGE}/package.sha256" >/dev/null
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export PYTHONPATH="${REPO}:${PACKAGE}"
export ITER011_CONFIG="${PACKAGE}/iter011_config.json"
readonly SOURCE_SHA="$(sha256sum "${PACKAGE}/source.sha256" | cut -d' ' -f1)"
readonly PACKAGE_SHA="$(sha256sum "${PACKAGE}/package.sha256" | cut -d' ' -f1)"
readonly STORAGE_CAP=8589934592

check_storage_cap() {
  local bytes
  bytes="$(du -sb "${ROOT}" | cut -f1)"
  [[ "${bytes}" =~ ^[0-9]+$ ]]
  if (( bytes > STORAGE_CAP )); then
    printf 'Iter011 output cap exceeded: %s > %s bytes\n' "${bytes}" "${STORAGE_CAP}" >&2
    return 1
  fi
}

check_storage_cap

require_gate() {
  local key="$1" gate="${ROOT}/validation/${1}_pass.json" manifest="${ROOT}/validation/${1}_outputs.sha256"
  test -s "${gate}" && test -s "${manifest}"
  test "$(jq -r '.result' "${gate}")" = pass
  test "$(jq -r '.source_manifest_sha256' "${gate}")" = "${SOURCE_SHA}"
  test "$(jq -r '.package_manifest_sha256' "${gate}")" = "${PACKAGE_SHA}"
  test "$(jq -r '.output_manifest_sha256' "${gate}")" = "$(sha256sum "${manifest}" | cut -d' ' -f1)"
  sha256sum -c "${manifest}" >/dev/null
}

case "${STAGE}" in
  preflight)
    test -z "${SITE}" && test -z "${TASK}"
    KEY=preflight
    OUTPUTS=("${ROOT}/preflight/preflight_report.json") ;;
  parity_probe)
    test -z "${SITE}" && test -z "${TASK}"
    KEY=parity_probe_JERC
    test "$(jq -r '.result' "${ROOT}/validation/preflight_pass.json")" = pass
    test "$(jq -r '.source_manifest_sha256' "${ROOT}/validation/preflight_pass.json")" = 94db1b86b92f7bc1afdd7cde7cabc1b4809e6a15d7be30c9c6da5cc1339c6101
    test "$(jq -r '.package_manifest_sha256' "${ROOT}/validation/preflight_pass.json")" = a789e1a25920d092796893ac90a316cb88fb6a4351fdc640619a6a23a3c3279d
    test "$(jq -r '.output_manifest_sha256' "${ROOT}/validation/preflight_pass.json")" = "$(sha256sum "${ROOT}/validation/preflight_outputs.sha256" | cut -d' ' -f1)"
    sha256sum -c "${ROOT}/validation/preflight_outputs.sha256" >/dev/null
    OUTPUTS=("${ROOT}/validation/JERC/parity_probe.json") ;;
  site)
    [[ "${SITE}" = ABBY || "${SITE}" = JERC ]]
    test -z "${TASK}"
    KEY="site_${SITE}"
    require_gate preflight
    OUTPUTS=("${ROOT}/diagnostics/${SITE}/temporal.json"
             "${ROOT}/diagnostics/${SITE}/sensitivity.json"
             "${ROOT}/diagnostics/${SITE}/proposal_influence.json"
             "${ROOT}/likelihood/${SITE}/routing.json"
             "${ROOT}/likelihood/${SITE}/retained_rescore.json"
             "${ROOT}/likelihood/${SITE}/source_parity_audit.json"
             "${ROOT}/preparation/${SITE}/inventory.json"
             "${ROOT}/preparation/${SITE}/inventory_daily_predictions.npz"
             "${ROOT}/preparation/${SITE}/populations.json") ;;
  site_prepare)
    test "${SITE}" = JERC && test -z "${TASK}" && test "${ATTEMPT}" = 2
    KEY=site_JERC
    require_gate preflight
    test "$(sha256sum "${ROOT}/diagnostics/JERC/temporal.json" | cut -d' ' -f1)" = b6cd7695b0b7d2c3d078d20b3d44e55e875eab3f1e17b33973c35f127f6ff695
    test "$(sha256sum "${ROOT}/diagnostics/JERC/sensitivity.json" | cut -d' ' -f1)" = 7dbb8755f2932152b69fef5c33769e0d82d1a29ce00f47b795b563c837c619a7
    test "$(sha256sum "${ROOT}/diagnostics/JERC/proposal_influence.json" | cut -d' ' -f1)" = 311d41b0e91eb0170cc02068408cc24df1703f6f3099c8f48ec1b97573da0cbb
    test "$(sha256sum "${ROOT}/likelihood/JERC/routing.json" | cut -d' ' -f1)" = d909c2ff11b165ba9ce96c5258ec35aefc254847ac426ff3001b070e75e1e8b4
    OUTPUTS=("${ROOT}/diagnostics/JERC/temporal.json"
             "${ROOT}/diagnostics/JERC/sensitivity.json"
             "${ROOT}/diagnostics/JERC/proposal_influence.json"
             "${ROOT}/likelihood/JERC/routing.json"
             "${ROOT}/likelihood/JERC/retained_rescore.json"
             "${ROOT}/likelihood/JERC/source_parity_audit.json"
             "${ROOT}/preparation/JERC/inventory.json"
             "${ROOT}/preparation/JERC/inventory_daily_predictions.npz"
             "${ROOT}/preparation/JERC/populations.json") ;;
  validate)
    [[ "${SITE}" = ABBY || "${SITE}" = JERC ]]
    test -z "${TASK}"
    KEY="validate_${SITE}"
    require_gate "site_${SITE}"
    OUTPUTS=("${ROOT}/validation/${SITE}/likelihood_fixture.json") ;;
  sample)
    [[ "${SITE}" = ABBY || "${SITE}" = JERC ]]
    [[ "${TASK}" =~ ^[0-5]$ ]]
    KEY="sample_${SITE}_${TASK}_attempt_${ATTEMPT}"
    require_gate "validate_${SITE}"
    OUTPUTS=("${ROOT}/validation/${SITE}/chains/task_$(printf '%02d' "${TASK}")/attempt_$(printf '%03d' "${ATTEMPT}")/sample_report.json") ;;
  synthesis)
    test -z "${SITE}" && test -z "${TASK}"
    KEY=synthesis
    for target_site in ABBY JERC; do
      require_gate "validate_${target_site}"
      for target_task in 0 1 2 3 4 5; do
        found=0
        for candidate_attempt in 1 2 3 4 5 6 7; do
          if test -e "${ROOT}/validation/sample_${target_site}_${target_task}_attempt_${candidate_attempt}_pass.json"; then
            require_gate "sample_${target_site}_${target_task}_attempt_${candidate_attempt}"
            found=$((found+1))
          fi
        done
        test "${found}" -eq 1
      done
    done
    OUTPUTS=("${ROOT}/summary.md" "${ROOT}/validation/synthesis_report.json"
             "${ROOT}/diagnostics/ABBY/families.json" "${ROOT}/diagnostics/JERC/families.json"
             "${ROOT}/diagnostics/ABBY/pareto.json" "${ROOT}/diagnostics/JERC/pareto.json"
             "${ROOT}/diagnostics/ABBY/family_daily_predictions.npz"
             "${ROOT}/diagnostics/JERC/family_daily_predictions.npz"
             "${ROOT}/figures/ABBY_iter011_science.png" "${ROOT}/figures/JERC_iter011_science.png"
             "${ROOT}/figures/ABBY_parameter_families.png" "${ROOT}/figures/JERC_parameter_families.png") ;;
  *) echo "invalid Iter011 stage" >&2; exit 2 ;;
esac

if (( ATTEMPT > 1 )) && [[ "${STAGE}" != sample ]]; then
  if [[ "${STAGE}" = preflight ]]; then
    test "$(jq -r '.result' "${ROOT}/validation/preflight_pass.json")" = pass
    test "$(jq -r '.source_manifest_sha256' "${ROOT}/validation/preflight_pass.json")" = 94db1b86b92f7bc1afdd7cde7cabc1b4809e6a15d7be30c9c6da5cc1339c6101
    test "$(jq -r '.package_manifest_sha256' "${ROOT}/validation/preflight_pass.json")" = a789e1a25920d092796893ac90a316cb88fb6a4351fdc640619a6a23a3c3279d
    test "$(jq -r '.output_manifest_sha256' "${ROOT}/validation/preflight_pass.json")" = "$(sha256sum "${ROOT}/validation/preflight_outputs.sha256" | cut -d' ' -f1)"
    sha256sum -c "${ROOT}/validation/preflight_outputs.sha256" >/dev/null
  else
    test ! -e "${ROOT}/validation/${KEY}_pass.json"
  fi
  archive="${ROOT}/failed_attempts/${KEY}/attempt_$(printf '%03d' "$((ATTEMPT-1))")"
  mkdir -p "${archive}"
  case "${STAGE}" in
    preflight)
      mv "${ROOT}/preflight/preflight_report.json" "${archive}/"
      mv "${ROOT}/validation/preflight_pass.json" "${archive}/"
      mv "${ROOT}/validation/preflight_outputs.sha256" "${archive}/" ;;
    parity_probe)
      if test -e "${ROOT}/validation/JERC/parity_probe.json"; then
        mv "${ROOT}/validation/JERC/parity_probe.json" "${archive}/"
      fi ;;
    site)
      for directory in diagnostics likelihood preparation; do
        if test -e "${ROOT}/${directory}/${SITE}"; then
          mv "${ROOT}/${directory}/${SITE}" "${archive}/${directory}_${SITE}"
        fi
        mkdir -p "${ROOT}/${directory}/${SITE}"
      done ;;
    site_prepare)
      test "$(sha256sum "${ROOT}/likelihood/JERC/retained_rescore.json" | cut -d' ' -f1)" = b972ea9386bfecd4c9deba9287875cf7a1e05820b8507651c6a93e23f67bda97
      mv "${ROOT}/likelihood/JERC/retained_rescore.json" "${archive}/"
      if test -e "${ROOT}/preparation/JERC"; then
        mv "${ROOT}/preparation/JERC" "${archive}/preparation_JERC"
      fi
      mkdir -p "${ROOT}/preparation/JERC" ;;
    validate)
      if test -e "${ROOT}/validation/${SITE}/fixtures"; then
        mv "${ROOT}/validation/${SITE}/fixtures" "${archive}/fixtures"
      fi
      if test -e "${ROOT}/validation/${SITE}/likelihood_fixture.json"; then
        mv "${ROOT}/validation/${SITE}/likelihood_fixture.json" "${archive}/"
      fi ;;
    synthesis)
      for file in "${OUTPUTS[@]}"; do
        if test -e "${file}"; then
          relative="${file#${ROOT}/}"
          mkdir -p "${archive}/$(dirname "${relative}")"
          mv "${file}" "${archive}/${relative}"
        fi
      done ;;
  esac
  for file in "${ROOT}/validation/${KEY}_outputs.sha256" "${ROOT}/validation/${KEY}_pass.json.tmp"; do
    if test -e "${file}"; then mv "${file}" "${archive}/$(basename "${file}")"; fi
  done
fi

for file in "${OUTPUTS[@]}"; do
  if [[ "${STAGE}" = site_prepare ]] && [[ "${file}" = "${ROOT}/diagnostics/JERC/temporal.json" ||
      "${file}" = "${ROOT}/diagnostics/JERC/sensitivity.json" ||
      "${file}" = "${ROOT}/diagnostics/JERC/proposal_influence.json" ||
      "${file}" = "${ROOT}/likelihood/JERC/routing.json" ]]; then
    test -s "${file}"
  else
    test ! -e "${file}"
  fi
done
case "${STAGE}" in
  preflight) "${PYTHON}" "${PACKAGE}/preflight_iter011.py" ;;
  parity_probe) "${PYTHON}" "${PACKAGE}/parity_probe_iter011.py" ;;
  site)
    "${PYTHON}" "${PACKAGE}/diagnose_iter011.py" --site "${SITE}"
    "${PYTHON}" "${PACKAGE}/prepare_iter011.py" --site "${SITE}" ;;
  site_prepare) "${PYTHON}" "${PACKAGE}/prepare_iter011.py" --site JERC ;;
  validate) "${PYTHON}" "${PACKAGE}/validate_iter011.py" --site "${SITE}" ;;
  sample) "${PYTHON}" "${PACKAGE}/sample_iter011.py" --site "${SITE}" --task "${TASK}" --attempt "${ATTEMPT}" ;;
  synthesis) "${PYTHON}" "${PACKAGE}/synthesize_iter011.py" ;;
esac

for file in "${OUTPUTS[@]}"; do test -s "${file}"; done
if [[ "${STAGE}" = site || "${STAGE}" = site_prepare ]]; then
  for population in 0 1 2 3 4 5; do
    OUTPUTS+=("${ROOT}/preparation/${SITE}/population_${population}.npz")
  done
  mapfile -t routed_targets < <(jq -r '.retained[]' "${ROOT}/likelihood/${SITE}/routing.json")
  test "${#routed_targets[@]}" -eq 3
  for target in "${routed_targets[@]}"; do
    OUTPUTS+=("${ROOT}/preparation/${SITE}/target_${target}.json")
  done
elif [[ "${STAGE}" = validate ]]; then
  while IFS= read -r path; do OUTPUTS+=("${path}"); done < <(
    find "${ROOT}/validation/${SITE}/fixtures" -type f | sort)
elif [[ "${STAGE}" = sample ]]; then
  run="${ROOT}/validation/${SITE}/chains/task_$(printf '%02d' "${TASK}")/attempt_$(printf '%03d' "${ATTEMPT}")"
  while IFS= read -r path; do OUTPUTS+=("${path}"); done < <(
    find "${run}" -type f | sort)
fi
for file in "${OUTPUTS[@]}"; do test -s "${file}"; done
check_storage_cap
manifest="${ROOT}/validation/${KEY}_outputs.sha256"
test ! -e "${manifest}"
sha256sum "${OUTPUTS[@]}" > "${manifest}"
sha256sum -c "${manifest}" >/dev/null
gate="${ROOT}/validation/${KEY}_pass.json"
test ! -e "${gate}"
jq -n --arg key "${KEY}" --arg job "${SLURM_JOB_ID}" \
  --arg source "${SOURCE_SHA}" --arg package "${PACKAGE_SHA}" \
  --arg output "$(sha256sum "${manifest}" | cut -d' ' -f1)" \
  '{schema:"iter011-work-gate-v1",result:"pass",work:$key,job_id:$job,
    source_manifest_sha256:$source,package_manifest_sha256:$package,
    output_manifest_sha256:$output}' > "${gate}.tmp"
check_storage_cap
mv "${gate}.tmp" "${gate}"
printf 'ITER011_WORK_GATE_PASS work=%s job=%s\n' "${KEY}" "${SLURM_JOB_ID}"
