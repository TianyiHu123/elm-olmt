#!/usr/bin/env bash
set -euo pipefail

readonly REPO=/xdisk/chopinsong/tianyihu/elm-olmt-mcmc
readonly CAMPAIGN="${REPO}/development/mcmc_optimization"
readonly ROOT=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter008_initialization_move_matrix
readonly PLAN_SHA=5ee74c5208f489c540f21a8c13ce0fbe0ed84ea1d6c9043d6eece2293a0860c0
readonly SOURCE_SHA=b97a1a15b37a3f528efdef952c210b7bc0c3d9783731a6f8c7cb6c7d0b671c5b
readonly PACKAGE_SHA=f98dd00b64b412801f547d69ebc79aff931086c7ea14aac1260ac354ffbd8ab1
readonly POPULATION_SHA=7fe2215ce96d04c7ec31f4563c8e13308aa6e25e21b4aee3ab49bac0e549b4bc
readonly ACCOUNTING_GATE_SHA=efd6195b25e361c251466349b78c6c631ad745967456d5fb6782b6b04c35ae9f
readonly ALL_ACCOUNTING_SHA=4a129259fc9def5b1dcf5604f40c8c26c3c6b19be410ed9d3876be37b66a51ae
readonly COMPARISON_SHA=f239c543a6faf90208d8e207db795eba8fa12e7b2025534c9df74d46a99da280
readonly COMPACT_SHA=0ef810fc437978e1c6d0d665c718172b6570b18c707a61382bf33ab51cdde203
readonly RESULT_REVIEW_SHA=29b3b249a34f236642d0c30e7d9a50077862474e1d39f2075737764d8e667f22
readonly DECISION=fixed_screen_complete_ranking_inconclusive

cd "${REPO}"
test "$(git branch --show-current)" = feature/mcmc-optimization
test "$(git rev-parse HEAD)" = 62e2ffa69c4d35b90208080b5a880079223e6b37
git diff --check
git diff --exit-code -- "${CAMPAIGN}/MCMC_OPTIMIZATION_PLAN.md" >/dev/null
test "$(sha256sum "${CAMPAIGN}/MCMC_OPTIMIZATION_PLAN.md" | cut -d' ' -f1)" = "${PLAN_SHA}"
for pair in \
  "${SOURCE_SHA} ${ROOT}/submitted/source.sha256" \
  "${PACKAGE_SHA} ${ROOT}/submitted/package.sha256" \
  "${POPULATION_SHA} ${ROOT}/validation/approved_population_gate.json" \
  "${ACCOUNTING_GATE_SHA} ${ROOT}/validation/all_sampling_tasks_accounted.json" \
  "${ALL_ACCOUNTING_SHA} ${ROOT}/accounting/all_iter008_jobs.psv" \
  "${COMPARISON_SHA} ${ROOT}/diagnostics/comparison.json" \
  "${COMPACT_SHA} ${ROOT}/diagnostics/comparison_compact.json" \
  "${RESULT_REVIEW_SHA} ${ROOT}/reviews/result_review.json"; do
  read -r expected path <<<"${pair}"
  test "$(sha256sum "${path}" | cut -d' ' -f1)" = "${expected}"
done
sha256sum -c "${ROOT}/submitted/source.sha256" >/dev/null
sha256sum -c "${ROOT}/submitted/package.sha256" >/dev/null

readonly REPORT="${CAMPAIGN}/iterations/iter008.md"
readonly SUMMARY="${CAMPAIGN}/summaries/iter008/summary.md"
readonly CUMULATIVE="${CAMPAIGN}/ITERATION_SUMMARY.md"
readonly REGISTRY="${CAMPAIGN}/registry.csv"
readonly HANDOFF="${CAMPAIGN}/handoff/CURRENT.md"
for file in "${REPORT}" "${SUMMARY}" "${CUMULATIVE}" "${REGISTRY}" "${HANDOFF}"; do
  test -s "${file}"
done
rg -Fq 'Status `completed`; phase `closeout`' "${REPORT}"
rg -Fq "Decision:** \`${DECISION}\`" "${REPORT}"
rg -Fq '## One planning-only next proposal' "${REPORT}"
rg -Fq 'Status `completed`' "${SUMMARY}"
rg -Fq "decision \`${DECISION}\`" "${SUMMARY}"
rg -Fq '## iter008 - replicated initialization and move comparison completed' "${CUMULATIVE}"
rg -Fq "decision \`${DECISION}\`" "${CUMULATIVE}"
rg -Fq -- '- Current status: `closed`.' "${HANDOFF}"
rg -Fq -- '- Current phase: `closed`.' "${HANDOFF}"
rg -Fq -- '- Active iteration: none.' "${HANDOFF}"
rg -Fq -- '- Last completed iteration: `iter008`' "${HANDOFF}"
rg -Fq -- '- Active Iter008 job: none.' "${HANDOFF}"
rg -Fq "${DECISION}" "${HANDOFF}"
rg -Fq 'Planning-only next proposal:' "${HANDOFF}"

readonly REGISTRY_ROW="$(tail -n 1 "${REGISTRY}")"
test "$(awk 'BEGIN{q=0;n=1} {for(i=1;i<=length($0);i++){c=substr($0,i,1); if(c=="\""){if(q && substr($0,i+1,1)=="\""){i++}else{q=!q}}else if(c=="," && !q){n++}}} END{print n}' <<<"${REGISTRY_ROW}")" = 14
[[ "${REGISTRY_ROW}" == iter008,*,completed,* ]]
rg -Fq "${DECISION}" <<<"${REGISTRY_ROW}"
rg -Fq 'development/mcmc_optimization/summaries/iter008/summary.md' <<<"${REGISTRY_ROW}"
rg -Fq 'validator=validate_closeout_iter008.sh' <<<"${REGISTRY_ROW}"

test "$(jq '.attempts | length' "${ROOT}/accounting/submission_ledger.json")" = 8
jq -e 'all(.attempts[]; (.status == "terminal_completed" or .status == "terminal_failed")) and
  ([.attempts[].repeated_sampler_leaves] | add == 0)' "${ROOT}/accounting/submission_ledger.json" >/dev/null
test "$(wc -l < "${ROOT}/accounting/all_iter008_jobs.psv")" = 207
for parent in 24859016 24859017; do
  for task in $(seq 0 29); do
    for suffix in '' '.batch' '.extern'; do
      awk -F'|' -v id="${parent}_${task}${suffix}" \
        '$1==id && $3=="COMPLETED" && $4=="0:0" {n++} END{exit n==1?0:1}' \
        "${ROOT}/accounting/all_iter008_jobs.psv"
    done
  done
done
for job in 24852623 24881758; do
  for suffix in '' '.batch' '.extern'; do
    awk -F'|' -v id="${job}${suffix}" \
      '$1==id && $3=="COMPLETED" && $4=="0:0" {n++} END{exit n==1?0:1}' \
      "${ROOT}/accounting/all_iter008_jobs.psv"
  done
done
test "$(jq '.selected_attempts | length' "${ROOT}/validation/all_sampling_tasks_accounted.json")" = 60
jq -e '(.schema == "mcmc-iter008-comparison-v1") and (.result == "pass") and
  (.screen_tasks == 60) and (.screen_proposals == 1966080) and
  ((.comparison | length) == 6) and ((.paired_move_contrasts | length) == 20) and
  ((.tasks | length) == 60) and
  ([.tasks[].audit.transition_counts.completed] | add == 1966080) and
  ([.tasks[].audit.transition_counts.generated] | add == 1966080) and
  ([.tasks[].audit.transition_counts.examined] | add == 1966080)' \
  "${ROOT}/diagnostics/comparison.json" >/dev/null
jq -e '(.outcome == "pass_with_concerns") and
  (.comparison_sha256 == "f239c543a6faf90208d8e207db795eba8fa12e7b2025534c9df74d46a99da280")' \
  "${ROOT}/reviews/result_review.json" >/dev/null
test "$(du -sb "${ROOT}" | cut -f1)" -le 25769803776

echo "ITER008_FOUR_RECORD_VALIDATE_PASS records=report,summary,registry,handoff decision=${DECISION} submissions=8 terminal_rows=207 screen_tasks=60 active_jobs=0"
