#!/usr/bin/env bash
# Job-scoped, quota-bounded submission from the frozen external package.
set -euo pipefail
readonly REPO_ROOT=/xdisk/chopinsong/tianyihu/elm-olmt-mcmc
readonly RUN_ROOT=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter009_extended_mcmc_comparison
readonly SUBMITTED_ROOT="${RUN_ROOT}/submitted"
readonly SOURCE_MANIFEST="${SUBMITTED_ROOT}/source.sha256"
readonly PACKAGE_MANIFEST="${SUBMITTED_ROOT}/package.sha256"
readonly REVIEW="${RUN_ROOT}/reviews/package_review.json"
readonly LEDGER="${RUN_ROOT}/accounting/submission_ledger.json"
readonly LOCK="${RUN_ROOT}/accounting/submission_ledger.lock"
readonly WORK="${1:?work is required}"
readonly ATTEMPT="${2:?attempt is required}"
readonly INDICES="${3:-}"
[[ "${ATTEMPT}" =~ ^[0-9]+$ ]]
(( ATTEMPT >= 1 && ATTEMPT <= 11 ))
test "$(hostname -f)" = junonia.hpc.arizona.edu
test "$(git -C "${REPO_ROOT}" branch --show-current)" = feature/mcmc-optimization
test "$(git -C "${REPO_ROOT}" rev-parse HEAD)" = 94bf1273ffc73e772932236809fee37a9600f22d
source_sha="$(sha256sum "${SOURCE_MANIFEST}" | cut -d' ' -f1)"
package_sha="$(sha256sum "${PACKAGE_MANIFEST}" | cut -d' ' -f1)"
sha256sum -c "${SOURCE_MANIFEST}"
sha256sum -c "${PACKAGE_MANIFEST}"
test "$(jq -r '.outcome' "${REVIEW}")" = pass
test "$(jq -r '.source_manifest_sha256' "${REVIEW}")" = "${source_sha}"
test "$(jq -r '.package_manifest_sha256' "${REVIEW}")" = "${package_sha}"
case "${WORK}" in
  preflight|cleanup|prepare|sample_abby|sample_jerc|diagnose)
    readonly SCRIPT="${SUBMITTED_ROOT}/${WORK}_iter009.slurm" ;;
  *) printf 'invalid work unit: %s\n' "${WORK}" >&2; exit 2 ;;
esac
test -f "${SCRIPT}"
if (( ATTEMPT == 1 )); then
  test -z "${INDICES}"
else
  retry_review="${RUN_ROOT}/validation/retry_${WORK}_attempt_$(printf '%03d' "${ATTEMPT}").json"
  test -f "${retry_review}"
  test "$(jq -r '.outcome' "${retry_review}")" = pass
  test "$(jq -r '.work' "${retry_review}")" = "${WORK}"
  test "$(jq -r '.attempt' "${retry_review}")" = "${ATTEMPT}"
  test "$(jq -r '.source_manifest_sha256' "${retry_review}")" = "${source_sha}"
  test "$(jq -r '.package_manifest_sha256' "${retry_review}")" = "${package_sha}"
fi
if [[ "${WORK}" == cleanup || "${WORK}" == prepare ]]; then
  preflight_selector="${RUN_ROOT}/preflight/preflight_report.json"
  test "$(jq -r '.result' "${preflight_selector}")" = pass
  preflight_attempt="$(jq -r '.attempt' "${preflight_selector}")"
  preflight_sha="$(jq -r '.report_sha256' "${preflight_selector}")"
  printf '%s  %s\n' "${preflight_sha}" "${RUN_ROOT}/preflight/attempt_$(printf '%03d' "${preflight_attempt}")/preflight_report.json" | sha256sum -c -
fi
if [[ "${WORK}" == prepare ]]; then
  test -f "${RUN_ROOT}/validation/iter008_ledger_archive.tsv"
fi
preparation_gate_sha=""
if [[ "${WORK}" == sample_abby || "${WORK}" == sample_jerc ]]; then
  preparation_gate="${RUN_ROOT}/validation/approved_preparation_gate.json"
  test -f "${preparation_gate}"
  test "$(jq -r '.outcome' "${preparation_gate}")" = pass
  preparation_gate_sha="$(sha256sum "${preparation_gate}" | cut -d' ' -f1)"
  if (( ATTEMPT > 1 )); then
    [[ "${INDICES}" =~ ^[0-9]+(,[0-9]+)*$ ]]
  fi
fi
if [[ "${WORK}" == diagnose ]]; then
  test -f "${RUN_ROOT}/validation/all_sampling_tasks_accounted.json"
fi
leaf_repeats=0
if [[ "${WORK}" == sample_abby || "${WORK}" == sample_jerc ]] && (( ATTEMPT > 1 )); then
  IFS=, read -r -a requested <<< "${INDICES}"
  declare -A seen=()
  for index in "${requested[@]}"; do
    (( index >= 0 && index < 30 ))
    test -z "${seen[$index]:-}"
    seen[$index]=1
  done
  leaf_repeats="${#requested[@]}"
fi
exec 9>"${LOCK}"
flock -x 9
if [[ ! -f "${LEDGER}" ]]; then
  jq -n '{schema:"mcmc-iter009-submission-ledger-v1",attempts:[]}' > "${LEDGER}"
fi
used="$(jq '.attempts | length' "${LEDGER}")"
repeated="$(jq '[.attempts[].repeated_sampler_leaves] | add // 0' "${LEDGER}")"
(( used < 16 && repeated + leaf_repeats <= 20 ))
test "$(jq --arg work "${WORK}" --argjson attempt "${ATTEMPT}" \
  '[.attempts[] | select(.work==$work and .attempt==$attempt)] | length' "${LEDGER}")" = 0
prior_count="$(jq --arg work "${WORK}" '[.attempts[] | select(.work==$work)] | length' "${LEDGER}")"
(( prior_count == ATTEMPT - 1 ))
temporary="$(mktemp "${RUN_ROOT}/accounting/ledger.XXXXXX")"
jq --arg work "${WORK}" --arg indices "${INDICES}" --arg at "$(date -Iseconds)" \
   --argjson attempt "${ATTEMPT}" --argjson repeats "${leaf_repeats}" \
   '.attempts += [{work:$work,attempt:$attempt,indices:$indices,
                   repeated_sampler_leaves:$repeats,submitted_at:$at,
                   status:"submission_unknown",job_id:null}]' "${LEDGER}" > "${temporary}"
mv "${temporary}" "${LEDGER}"
array_options=()
if [[ -n "${INDICES}" ]]; then
  array_options=(--array="${INDICES}")
fi
export_argument="ALL,ITER009_MANIFEST_SHA=${source_sha},ITER009_PACKAGE_SHA=${package_sha},ITER009_ATTEMPT=${ATTEMPT}"
if [[ -n "${preparation_gate_sha}" ]]; then
  export_argument+=",ITER009_PREPARATION_GATE_SHA=${preparation_gate_sha}"
fi
if ! response="$(sbatch --parsable --chdir="${RUN_ROOT}" \
    --export="${export_argument}" "${array_options[@]}" "${SCRIPT}" </dev/null 2>&1)"; then
  printf 'submission state unknown: %s\n' "${response}" >&2
  exit 3
fi
if [[ ! "${response}" =~ ^[0-9]+(;[A-Za-z0-9_.-]+)?$ ]]; then
  printf 'submission returned no parseable parent ID: %s\n' "${response}" >&2
  exit 3
fi
job_id="${response%%;*}"
temporary="$(mktemp "${RUN_ROOT}/accounting/ledger.XXXXXX")"
jq --arg job "${job_id}" '.attempts[-1].job_id=$job | .attempts[-1].status="submitted"' \
   "${LEDGER}" > "${temporary}"
mv "${temporary}" "${LEDGER}"
identity_path="${RUN_ROOT}/accounting/submission_identity_${WORK}_${job_id}.txt"
if ! scontrol show job "${job_id}" > "${identity_path}" 2>&1; then
  printf 'submitted parent=%s; identity query failed, state unknown\n' "${job_id}" >&2
  exit 4
fi
rg -q 'Account=chopinsong' "${identity_path}"
rg -q 'Partition=standard' "${identity_path}"
rg -q 'QOS=qual_qos_chopinsong' "${identity_path}"
rg -q 'NumCPUs=4|NumCPUs=120' "${identity_path}"
printf 'submitted work=%s attempt=%s parent=%s indices=%s submission=%s/16 repeats=%s/20 identity=%s\n' \
  "${WORK}" "${ATTEMPT}" "${job_id}" "${INDICES:-script_default}" \
  "$((used+1))" "$((repeated+leaf_repeats))" "${identity_path}"
