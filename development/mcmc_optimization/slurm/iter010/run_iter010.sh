#!/usr/bin/env bash
set -euo pipefail
readonly REPO=/xdisk/chopinsong/tianyihu/elm-olmt-mcmc
readonly ROOT=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter010_topology_equifinality
readonly PACKAGE="${ROOT}/submitted"
readonly PYTHON=/home/u32/tianyihu/.local/share/mamba/envs/OLMT_puma/bin/python
test -n "${SLURM_JOB_ID:-}"
test -n "${SLURM_JOB_NODELIST:-}"
test "$(pwd -P)" = "${ROOT}"
test "$(git -C "${REPO}" branch --show-current)" = feature/mcmc-optimization
test "$(git -C "${REPO}" rev-parse HEAD)" = e7c597939139c1c50a90d4acfd5b00091c94c27c
test "$(sha256sum "${REPO}/development/mcmc_optimization/MCMC_OPTIMIZATION_PLAN.md" | cut -d' ' -f1)" = 5ee74c5208f489c540f21a8c13ce0fbe0ed84ea1d6c9043d6eece2293a0860c0
sha256sum -c "${PACKAGE}/source.sha256"
sha256sum -c "${PACKAGE}/package.sha256"
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export PYTHONPATH="${REPO}"
export ITER010_CONFIG="${PACKAGE}/iter010_config.json"
readonly STAGE="${ITER010_STAGE:?}"
readonly SITE="${ITER010_SITE:-}"
readonly ATTEMPT="${ITER010_ATTEMPT:-1}"
[[ "${ATTEMPT}" =~ ^[1-7]$ ]]
readonly KEY="${STAGE}${SITE:+_${SITE}}"
readonly SOURCE_SHA="$(sha256sum "${PACKAGE}/source.sha256" | cut -d' ' -f1)"
readonly PACKAGE_SHA="$(sha256sum "${PACKAGE}/package.sha256" | cut -d' ' -f1)"
require_gate() {
  local key="$1" gate="${ROOT}/validation/${1}_pass.json" manifest="${ROOT}/validation/${1}_outputs.sha256"
  test -s "${gate}" && test -s "${manifest}"
  test "$(jq -r '.outcome' "${gate}")" = pass
  test "$(jq -r '.source_manifest_sha256' "${gate}")" = "${SOURCE_SHA}"
  test "$(jq -r '.package_manifest_sha256' "${gate}")" = "${PACKAGE_SHA}"
  test "$(jq -r '.output_manifest_sha256' "${gate}")" = "$(sha256sum "${manifest}" | cut -d' ' -f1)"
  sha256sum -c "${manifest}" >/dev/null
}
case "${STAGE}" in
  preflight) outputs=("${ROOT}/preflight/source_inventory.json") ;;
  topology) outputs=("${ROOT}/diagnostics/${SITE}/topology.json" "${ROOT}/diagnostics/${SITE}/selected_states.json"
                    "${ROOT}/figures/${SITE}_topology.png" "${ROOT}/figures/${SITE}_trajectories_transitions.png"
                    "${ROOT}/figures/${SITE}_weight_sensitivity.png") ;;
  predict) outputs=("${ROOT}/diagnostics/${SITE}/predictions.json" "${ROOT}/figures/${SITE}_predictions.png"
                   "${ROOT}/figures/${SITE}_likelihood_tradeoffs.png") ;;
  synthesis) outputs=("${ROOT}/summary.md") ;;
  *) echo "invalid Iter010 stage" >&2; exit 2 ;;
esac
if (( ATTEMPT > 1 )); then
  test ! -e "${ROOT}/validation/${KEY}_pass.json"
  archive="${ROOT}/failed_attempts/${KEY}/attempt_$(printf '%03d' "$((ATTEMPT-1))")"
  mkdir -p "${archive}"
  for file in "${outputs[@]}"; do
    if test -e "${file}"; then
      mv "${file}" "${archive}/$(basename "${file}")"
    fi
  done
  for file in "${ROOT}/validation/${KEY}_outputs.sha256" "${ROOT}/validation/${KEY}_pass.json.tmp"; do
    if test -e "${file}"; then
      mv "${file}" "${archive}/$(basename "${file}")"
    fi
  done
fi
for file in "${outputs[@]}"; do test ! -e "${file}"; done
case "${STAGE}" in
  preflight)
    test -z "${SITE}"
    "${PYTHON}" "${PACKAGE}/analyze_iter010.py" preflight ;;
  topology)
    test "${SITE}" = ABBY -o "${SITE}" = JERC
    require_gate preflight
    "${PYTHON}" "${PACKAGE}/analyze_iter010.py" topology --site "${SITE}" ;;
  predict)
    test "${SITE}" = ABBY -o "${SITE}" = JERC
    require_gate "topology_${SITE}"
    "${PYTHON}" "${PACKAGE}/analyze_iter010.py" predict --site "${SITE}" ;;
  synthesis)
    test -z "${SITE}"
    for site in ABBY JERC; do
      require_gate "predict_${site}"
    done
    "${PYTHON}" "${PACKAGE}/analyze_iter010.py" synthesis ;;
  *) echo "invalid Iter010 stage" >&2; exit 2 ;;
esac
for file in "${outputs[@]}"; do test -s "${file}"; done
readonly OUTPUT_MANIFEST="${ROOT}/validation/${KEY}_outputs.sha256"
test ! -e "${OUTPUT_MANIFEST}"
sha256sum "${outputs[@]}" > "${OUTPUT_MANIFEST}"
sha256sum -c "${OUTPUT_MANIFEST}" >/dev/null
readonly OUTPUT_SHA="$(sha256sum "${OUTPUT_MANIFEST}" | cut -d' ' -f1)"
readonly GATE="${ROOT}/validation/${KEY}_pass.json"
test ! -e "${GATE}"
jq -n --arg key "${KEY}" --argjson attempt "${ATTEMPT}" --arg source "${SOURCE_SHA}" \
  --arg package "${PACKAGE_SHA}" --arg outputs "${OUTPUT_SHA}" --arg job "${SLURM_JOB_ID}" \
  '{schema:"iter010-work-gate-v1",outcome:"pass",work:$key,attempt:$attempt,job_id:$job,
    source_manifest_sha256:$source,package_manifest_sha256:$package,output_manifest_sha256:$outputs}' > "${GATE}.tmp"
mv "${GATE}.tmp" "${GATE}"
printf 'ITER010_WORK_GATE_PASS work=%s attempt=%s job=%s\n' "${KEY}" "${ATTEMPT}" "${SLURM_JOB_ID}"
