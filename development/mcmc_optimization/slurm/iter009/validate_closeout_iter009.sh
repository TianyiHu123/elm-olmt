#!/usr/bin/env bash
# Static, read-only reconciliation of Iter009 closeout records and frozen evidence.
set -euo pipefail

readonly REPO=/xdisk/chopinsong/tianyihu/elm-olmt-mcmc
readonly CAMPAIGN="${REPO}/development/mcmc_optimization"
readonly ROOT=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter009_extended_mcmc_comparison
readonly PLAN_SHA=5ee74c5208f489c540f21a8c13ce0fbe0ed84ea1d6c9043d6eece2293a0860c0
readonly POOLED_SHA=2695b394f2ab09dfe642bdf2036ce885f3d8de73c82abca2f3c3b631d68aeeae
readonly COMPARISON_SHA=336fb53855691f81a0b8a9e95cb49bad9543e46afc8ab5214d599a3b3c2bb05a
readonly ORIGINAL_SUMMARY_SHA=090e9eb152460e4d16c18d656a9976423069176a436f66c0774ac0377f353827
readonly FINAL_SUMMARY_SHA=e6ee00ea241e003be9c6e7f48060c098c52e130919c9eee87a8fbe2b57f1fc42
readonly ACCOUNTING_SHA=1b9a750fabfba95e965079edbce24ef67e13a00ecd4ef3614a409e76b20023ac
readonly DECISION=extended_sampling_complete_ranking_inconclusive

cd "${REPO}"
test "$(git branch --show-current)" = feature/mcmc-optimization
git diff --check
git diff --exit-code -- "${CAMPAIGN}/MCMC_OPTIMIZATION_PLAN.md" >/dev/null
test "$(sha256sum "${CAMPAIGN}/MCMC_OPTIMIZATION_PLAN.md" | cut -d' ' -f1)" = "${PLAN_SHA}"
for pair in \
  "${POOLED_SHA} ${ROOT}/validation/pooled_iqr_attempt_001.json" \
  "${COMPARISON_SHA} ${ROOT}/diagnostics/attempt_001/comparison.json" \
  "${ORIGINAL_SUMMARY_SHA} ${ROOT}/diagnostics/attempt_001/summary.md" \
  "${FINAL_SUMMARY_SHA} ${ROOT}/diagnostics/summary.md" \
  "${ACCOUNTING_SHA} ${ROOT}/accounting/all_iter009_jobs_final.psv"; do
  read -r expected path <<<"${pair}"
  test "$(sha256sum "${path}" | cut -d' ' -f1)" = "${expected}"
done
sha256sum -c "${ROOT}/submitted/source.sha256" >/dev/null
sha256sum -c "${ROOT}/submitted/package.sha256" >/dev/null
sha256sum -c "${ROOT}/submitted/pooled_iqr_attempt_001/package.sha256" >/dev/null

readonly REPORT="${CAMPAIGN}/iterations/iter009.md"
readonly SUMMARY="${CAMPAIGN}/summaries/iter009/summary.md"
readonly CUMULATIVE="${CAMPAIGN}/ITERATION_SUMMARY.md"
readonly REGISTRY="${CAMPAIGN}/registry.csv"
readonly HANDOFF="${CAMPAIGN}/handoff/CURRENT.md"
for file in "${REPORT}" "${SUMMARY}" "${CUMULATIVE}" "${REGISTRY}" "${HANDOFF}"; do
  test -s "${file}"
done
rg -Fq 'Status `completed`; phase `closeout`' "${REPORT}"
rg -Fq "${DECISION}" "${REPORT}"
rg -Fq '## Terminal declaration' "${REPORT}"
rg -Fq 'Status `completed`' "${SUMMARY}"
rg -Fq "${DECISION}" "${SUMMARY}"
rg -Fq '## iter009 - extended MCMC comparison completed' "${CUMULATIVE}"
rg -Fq "${DECISION}" "${CUMULATIVE}"
rg -Fq -- '- Current status: `closed`.' "${HANDOFF}"
rg -Fq -- '- Current phase: `closed`.' "${HANDOFF}"
rg -Fq -- '- Active iteration: none.' "${HANDOFF}"
rg -Fq -- '- Last completed iteration: `iter009`' "${HANDOFF}"
rg -Fq -- '- Active Iter009 job: none.' "${HANDOFF}"
rg -Fq "${DECISION}" "${HANDOFF}"
rg -Fq 'Terminal declaration:' "${HANDOFF}"

readonly ROW="$(tail -n 1 "${REGISTRY}")"
test "$(awk 'BEGIN{q=0;n=1} {for(i=1;i<=length($0);i++){c=substr($0,i,1); if(c=="\""){if(q && substr($0,i+1,1)=="\""){i++}else{q=!q}}else if(c=="," && !q){n++}}} END{print n}' <<<"${ROW}")" = 14
[[ "${ROW}" == iter009,*,completed,* ]]
rg -Fq "${DECISION}" <<<"${ROW}"
rg -Fq 'development/mcmc_optimization/summaries/iter009/summary.md' <<<"${ROW}"
rg -Fq 'validator=validate_closeout_iter009.sh' <<<"${ROW}"

jq -e '(.attempts|length)==7 and all(.attempts[];.status=="terminal_completed") and
  ([.attempts[].repeated_sampler_leaves]|add)==0 and
  (.attempts[-1].work=="pooled_iqr") and (.attempts[-1].job_id=="24915285")' \
  "${ROOT}/accounting/submission_ledger.json" >/dev/null
test "$(wc -l < "${ROOT}/accounting/all_iter009_jobs_final.psv")" = 195
test "$(awk -F'|' '$3!="COMPLETED" || $4!="0:0" {n++} END{print n+0}' "${ROOT}/accounting/all_iter009_jobs_final.psv")" = 0
for parent in 24888861 24888862; do
  for task in $(seq 0 29); do
    for suffix in '' '.batch' '.extern'; do
      awk -F'|' -v id="${parent}_${task}${suffix}" \
        '$1==id && $3=="COMPLETED" && $4=="0:0" {n++} END{exit n==1?0:1}' \
        "${ROOT}/accounting/all_iter009_jobs_final.psv"
    done
  done
done
for job in 24888605 24888741 24888793 24914904 24915285; do
  for suffix in '' '.batch' '.extern'; do
    awk -F'|' -v id="${job}${suffix}" \
      '$1==id && $3=="COMPLETED" && $4=="0:0" {n++} END{exit n==1?0:1}' \
      "${ROOT}/accounting/all_iter009_jobs_final.psv"
  done
done
jq -e '(.result=="pass") and (.runs==60) and (.proposals==15728640) and
  ((.tasks|length)==60) and ((.configurations|length)==6) and
  (.site_decisions.ABBY.status=="inconclusive") and
  (.site_decisions.JERC.status=="inconclusive") and
  ([.tasks[].audit.transition_counts.generated]|add==15728640) and
  ([.tasks[].audit.transition_counts.examined]|add==15728640) and
  ([.tasks[].audit.transition_counts.completed]|add==15728640)' \
  "${ROOT}/diagnostics/attempt_001/comparison.json" >/dev/null
jq -e '(.result=="pass") and (.decision=="extended_sampling_complete_ranking_inconclusive") and
  (.total_primary_draws_across_configurations==7864320) and
  ((.configurations|length)==6) and
  all(.configurations[]; .pooled_primary_draws==1310720 and
      .maximum_pooled_cross_run_ratio > 0.25 and
      (.cross_start_adequate|not) and (.convergence_eligible|not) and
      ([.run_checks[]|select(.frozen_median_iqr_parity)]|length)==10)' \
  "${ROOT}/validation/pooled_iqr_attempt_001.json" >/dev/null
jq -e '(.outcome=="pass") and
  (.approved_pooled_iqr_validation_sha256=="2695b394f2ab09dfe642bdf2036ce885f3d8de73c82abca2f3c3b631d68aeeae")' \
  "${ROOT}/reviews/final_result_review.json" >/dev/null
test "$(du -sb "${ROOT}" | cut -f1)" -le 171798691840

echo "ITER009_FOUR_RECORD_VALIDATE_PASS records=report,summary,registry,handoff decision=${DECISION} submissions=7 terminal_rows=195 runs=60 proposals=15728640 active_jobs=0"
