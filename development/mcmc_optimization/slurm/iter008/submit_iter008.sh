#!/usr/bin/env bash
# Submit one reviewed Iter008 work unit and reserve its bounded work atomically.
set -euo pipefail

readonly REPO_ROOT=/xdisk/chopinsong/tianyihu/elm-olmt-mcmc
readonly RUN_ROOT=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter008_initialization_move_matrix
readonly SOURCE_MANIFEST="${RUN_ROOT}/submitted/source.sha256"
readonly PACKAGE_MANIFEST="${RUN_ROOT}/submitted/package.sha256"
readonly REVIEW="${RUN_ROOT}/reviews/package_review.json"
readonly LEDGER="${RUN_ROOT}/accounting/submission_ledger.json"
readonly LOCK="${RUN_ROOT}/accounting/submission_ledger.lock"

if [[ $# -lt 2 || $# -gt 3 ]]; then
  printf 'usage: submit_iter008.sh WORK ATTEMPT [COMMA_SEPARATED_RETRY_INDICES]\n' >&2
  exit 2
fi
readonly WORK="$1"
readonly ATTEMPT="$2"
readonly INDICES="${3:-}"
[[ "${ATTEMPT}" =~ ^[0-9]+$ ]] && (( ATTEMPT >= 1 && ATTEMPT <= 11 ))
[[ "$(hostname -f)" == *.hpc.arizona.edu ]]
test "$(git -C "${REPO_ROOT}" branch --show-current)" = feature/mcmc-optimization
test "$(git -C "${REPO_ROOT}" rev-parse HEAD)" = 62e2ffa69c4d35b90208080b5a880079223e6b37
test "$(jq -r '.outcome' "${REVIEW}")" = pass
readonly SOURCE_SHA="$(jq -er '.source_manifest_sha256' "${REVIEW}")"
readonly PACKAGE_SHA="$(jq -er '.package_manifest_sha256' "${REVIEW}")"
printf '%s  %s\n' "${SOURCE_SHA}" "${SOURCE_MANIFEST}" | sha256sum -c -
printf '%s  %s\n' "${PACKAGE_SHA}" "${PACKAGE_MANIFEST}" | sha256sum -c -
sha256sum -c "${SOURCE_MANIFEST}"
sha256sum -c "${PACKAGE_MANIFEST}"

case "${WORK}" in
  preflight)
    readonly SCRIPT="${RUN_ROOT}/submitted/preflight_iter008.slurm"
    [[ -z "${INDICES}" ]]
    ;;
  prepare)
    readonly SCRIPT="${RUN_ROOT}/submitted/prepare_iter008.slurm"
    ;;
  abby)
    readonly SCRIPT="${RUN_ROOT}/submitted/sample_abby_iter008.slurm"
    ;;
  jerc)
    readonly SCRIPT="${RUN_ROOT}/submitted/sample_jerc_iter008.slurm"
    ;;
  diagnose)
    readonly SCRIPT="${RUN_ROOT}/submitted/diagnose_iter008.slurm"
    [[ -z "${INDICES}" ]]
    ;;
  *) printf 'invalid work unit: %s\n' "${WORK}" >&2; exit 2 ;;
esac

if (( ATTEMPT == 1 )); then
  [[ -z "${INDICES}" ]]
else
  readonly RETRY_REVIEW="${RUN_ROOT}/validation/retry_${WORK}_attempt_$(printf '%03d' "${ATTEMPT}").json"
  test -f "${RETRY_REVIEW}"
  test "$(jq -r '.outcome' "${RETRY_REVIEW}")" = pass
fi
if [[ "${WORK}" == prepare ]]; then
  test -f "${RUN_ROOT}/preflight/preflight_report.json"
  if (( ATTEMPT > 1 )); then
    [[ "${INDICES}" =~ ^[01](,[01])?$ ]]
  fi
fi

readonly POPULATION_GATE="${RUN_ROOT}/validation/approved_population_gate.json"
population_gate_sha=""
leaf_repeats=0
if [[ "${WORK}" == abby || "${WORK}" == jerc ]]; then
  test -f "${POPULATION_GATE}"
  test "$(jq -r '.outcome' "${POPULATION_GATE}")" = pass
  population_gate_sha="$(sha256sum "${POPULATION_GATE}" | cut -d' ' -f1)"
  if (( ATTEMPT > 1 )); then
    [[ "${INDICES}" =~ ^[0-9]+(,[0-9]+)*$ ]]
    IFS=, read -r -a retry_indices <<< "${INDICES}"
    declare -A seen=()
    for index in "${retry_indices[@]}"; do
      (( index >= 0 && index < 30 ))
      [[ -z "${seen[$index]:-}" ]]
      seen[$index]=1
    done
    leaf_repeats="${#retry_indices[@]}"
  fi
fi
if [[ "${WORK}" == diagnose ]]; then
  test -f "${RUN_ROOT}/validation/all_sampling_tasks_accounted.json"
fi

exec 9>"${LOCK}"
flock -x 9
if [[ ! -f "${LEDGER}" ]]; then
  jq -n '{schema:"mcmc-iter008-submission-ledger-v1",attempts:[]}' > "${LEDGER}"
fi
used="$(jq '.attempts | length' "${LEDGER}")"
repeated="$(jq '[.attempts[].repeated_sampler_leaves] | add // 0' "${LEDGER}")"
(( used < 15 && repeated + leaf_repeats <= 20 ))
test "$(jq --arg work "${WORK}" --argjson attempt "${ATTEMPT}" \
  '[.attempts[] | select(.work==$work and .attempt==$attempt)] | length' "${LEDGER}")" = 0
prior_count="$(jq --arg work "${WORK}" '[.attempts[] | select(.work==$work)] | length' "${LEDGER}")"
(( prior_count == ATTEMPT - 1 ))
if (( ATTEMPT > 1 )); then
  test "$(jq -r '.work' "${RETRY_REVIEW}")" = "${WORK}"
  test "$(jq -r '.attempt' "${RETRY_REVIEW}")" = "${ATTEMPT}"
  test "$(jq -r '.indices' "${RETRY_REVIEW}")" = "${INDICES}"
  test "$(jq -r '.source_manifest_sha256' "${RETRY_REVIEW}")" = "${SOURCE_SHA}"
  test "$(jq -r '.package_manifest_sha256' "${RETRY_REVIEW}")" = "${PACKAGE_SHA}"
  previous_job="$(jq -r '.previous_job_id' "${RETRY_REVIEW}")"
  test "$(jq --arg work "${WORK}" --arg job "${previous_job}" \
    '[.attempts[] | select(.work==$work and .job_id==$job)] | length' "${LEDGER}")" = 1
  reconciliation="$(jq -er '.previous_reconciliation_path' "${RETRY_REVIEW}")"
  reconciliation_sha="$(jq -er '.previous_reconciliation_sha256' "${RETRY_REVIEW}")"
  printf '%s  %s\n' "${reconciliation_sha}" "${reconciliation}" | sha256sum -c -
fi
if [[ "${WORK}" == preflight ]]; then
  dependent_count="$(jq '[.attempts[] | select(.work=="prepare" or .work=="abby" or .work=="jerc")] | length' "${LEDGER}")"
  if (( dependent_count > 0 )); then
    (( ATTEMPT > 1 ))
    test "$(jq -r '.post_sampling_technical_correction' "${RETRY_REVIEW}")" = true
    terminal_path="$(jq -er '.all_prior_sampling_terminal_path' "${RETRY_REVIEW}")"
    terminal_sha="$(jq -er '.all_prior_sampling_terminal_sha256' "${RETRY_REVIEW}")"
    printf '%s  %s\n' "${terminal_sha}" "${terminal_path}" | sha256sum -c -
    population_sha="$(jq -er '.approved_population_gate_sha256' "${RETRY_REVIEW}")"
    printf '%s  %s\n' "${population_sha}" "${POPULATION_GATE}" | sha256sum -c -
    for site in ABBY JERC; do
      target_sha="$(jq -er --arg site "${site}" '.site_target_sha256[$site]' "${RETRY_REVIEW}")"
      test "$(jq -r '.target_sha256' "${RUN_ROOT}/manifests/${site}_tasks.json")" = "${target_sha}"
    done
  fi
fi
if [[ "${WORK}" == prepare ]]; then
  test "$(jq '[.attempts[] | select(.work=="abby" or .work=="jerc")] | length' "${LEDGER}")" = 0
fi

tmp="$(mktemp "${RUN_ROOT}/accounting/ledger.XXXXXX")"
jq --arg work "${WORK}" --arg indices "${INDICES}" --arg at "$(date -Iseconds)" \
   --argjson attempt "${ATTEMPT}" --argjson repeats "${leaf_repeats}" \
   '.attempts += [{work:$work,attempt:$attempt,indices:$indices,repeated_sampler_leaves:$repeats,
                   submitted_at:$at,status:"submission_unknown",job_id:null}]' \
   "${LEDGER}" > "${tmp}"
mv "${tmp}" "${LEDGER}"

array_options=()
if [[ -n "${INDICES}" ]]; then
  array_options=(--array="${INDICES}")
fi
export_arg="ALL,ITER008_MANIFEST_SHA=${SOURCE_SHA},ITER008_PACKAGE_SHA=${PACKAGE_SHA},ITER008_ATTEMPT=${ATTEMPT}"
if [[ -n "${population_gate_sha}" ]]; then
  export_arg+=",ITER008_POPULATION_GATE_SHA=${population_gate_sha}"
fi
if ! response="$(sbatch --parsable --chdir="${RUN_ROOT}" --export="${export_arg}" "${array_options[@]}" "${SCRIPT}" </dev/null 2>&1)"; then
  printf 'submission state unknown: %s\n' "${response}" >&2
  exit 3
fi
if [[ ! "${response}" =~ ^[0-9]+(;[A-Za-z0-9_.-]+)?$ ]]; then
  printf 'submission returned no parseable parent ID: %s\n' "${response}" >&2
  exit 3
fi
job_id="${response%%;*}"
tmp="$(mktemp "${RUN_ROOT}/accounting/ledger.XXXXXX")"
jq --arg job "${job_id}" '.attempts[-1].job_id=$job | .attempts[-1].status="submitted"' \
   "${LEDGER}" > "${tmp}"
mv "${tmp}" "${LEDGER}"
printf 'submitted work=%s attempt=%s parent=%s indices=%s submission=%s/15 repeated_sampler_leaves=%s/20\n' \
  "${WORK}" "${ATTEMPT}" "${job_id}" "${INDICES:-script_default}" "$((used+1))" "$((repeated+leaf_repeats))"
identity_path="${RUN_ROOT}/accounting/submission_identity_${WORK}_${job_id}.txt"
if squeue --job="${job_id}" -r -o '%i|%T|%C|%m|%M|%j' > "${identity_path}" 2>&1; then
  printf 'immediate_identity_path=%s\n' "${identity_path}"
else
  printf 'immediate squeue identity query failed; state unknown, inspect %s\n' "${identity_path}" >&2
  exit 4
fi
