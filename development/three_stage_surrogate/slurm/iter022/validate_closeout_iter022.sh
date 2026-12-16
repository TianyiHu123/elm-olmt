#!/usr/bin/env bash
# Static four-record, source and retained-evidence validation; supply authoritative active job count.
set -euo pipefail
readonly repo=/xdisk/chopinsong/tianyihu/elm-olmt
readonly campaign=${repo}/development/three_stage_surrogate
readonly run=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter022_ppe2_final_spinup_threading
readonly active_jobs=${1:?Pass authoritative active Iter022 job count}
readonly report=${campaign}/iterations/iter022.md
readonly summary=${campaign}/summaries/iter022/summary.md
readonly resource=${campaign}/summaries/iter022/resource_characterization.md
readonly cumulative=${campaign}/ITERATION_SUMMARY.md
readonly registry=${campaign}/registry.csv
readonly handoff=${campaign}/handoff/CURRENT.md
readonly decision=final_ppe2_spinup_configuration_selected
readonly plan_sha=4c1856e1ec9979b6ecb95f27e26f1717b0c8617c0f504410617f696d875b9ec0
readonly snapshot_sha=469bd37871f1ba88bf74b7fd670291c8645548b1cbec550017d63f339cbcd334
readonly ranking_sha=c06f96f6f37f74f5f247177333987c2232dbf7c5e6493c8a4199346370405679
readonly validation_sha=66de6117aba69423c0ee3fbe04d2b17c13b5e8a65f3c54846ca236bfcab23d36
readonly benchmark_sha=120bafc76d22b1107e5ae94c91134f7dba41b38244e406dab36fb1e8b2c07dcc
readonly product_sha=4ce6f62dc90fa26ebab9e83efa8bf4afffd594baa23135a54877f51c6a023c35

test "${active_jobs}" = 0
for record in "${report}" "${summary}" "${cumulative}" "${handoff}"; do
  test -s "${record}"
  rg -q 'iter022' "${record}"
  rg -q 'completed' "${record}"
  rg -q 'experiment' "${record}"
  rg -q "${decision}" "${record}"
  rg -q 'ABBY' "${record}" && rg -q 'JERC' "${record}" && rg -q 'OSBS' "${record}" && rg -q 'SOAP' "${record}"
  rg -q '655' "${record}" && rg -q '164' "${record}" && rg -q '205' "${record}"
  rg -q 'fixed-test' "${record}"
  rg -q 'one thread|one-thread|1 thread' "${record}"
done
for record in "${report}" "${summary}" "${handoff}"; do
  rg -q "${plan_sha}" "${record}"
  rg -q 'aligned' "${record}"
  rg -q "${run}" "${record}"
  rg -q 'amendment.*none|amendment.*`none`|No campaign-plan amendment' "${record}"
  for job in 24913052 24913126 24913339 24913455; do rg -q "${job}" "${record}"; done
done
test -s "${resource}"
rg -q 'Status `completed`|status `completed`' "${report}"
rg -q 'phase `closed`|Phase: `closed`' "${report}"
rg -q 'status `completed`|Status: `completed`' "${handoff}"
rg -q 'phase `closed`|Phase: `closed`' "${handoff}"
rg -q 'Active job scope: none' "${handoff}"
rg -q 'No next iteration or runtime is proposed or authorized' "${handoff}"
test "$(rg -c '^iter022,' "${registry}")" = 1
rg -q "^iter022,.*completed,experiment,.*pass,\"${decision}" "${registry}"
rg -q 'validate_closeout_iter022.sh' "${registry}"
test "$(sha256sum "${campaign}/PLAN.md" | cut -d' ' -f1)" = "${plan_sha}"
test "$(sha256sum "${run}/runs/aggregate/attempt_1/results/ranking.json" | cut -d' ' -f1)" = "${ranking_sha}"
test "$(sha256sum "${run}/runs/aggregate/attempt_1/results/independent_validation.json" | cut -d' ' -f1)" = "${validation_sha}"
test "$(sha256sum "${run}/runs/benchmark/attempt_1/results/benchmark_report.json" | cut -d' ' -f1)" = "${benchmark_sha}"
test "$(sha256sum "${run}/products/final_configuration.json" | cut -d' ' -f1)" = "${product_sha}"
cd "${repo}"
sha256sum -c "${campaign}/slurm/iter022/iter022_execution_manifest.sha256" >/dev/null
sha256sum -c "${run}/products/evidence.sha256" >/dev/null
jq -e '.result=="pass" and .selected_candidate_id==27 and .baseline_candidate_id==28 and (.candidates|length)==30 and ([.candidates[]|select(.eligible)|.candidate_id]==[27])' "${run}/runs/aggregate/attempt_1/results/ranking.json" >/dev/null
jq -e '.result=="pass" and .screen_candidates_checked==30 and .screen_splits_checked==150 and .screen_selected_candidate_id==27' "${run}/runs/aggregate/attempt_1/results/independent_validation.json" >/dev/null
jq -e '.result=="pass" and .trial_count==24 and .selection.gpp.selected_threads==1 and .selection.sr.selected_threads==1 and .production_training_performed==false and .fixed_test_access==false' "${run}/runs/benchmark/attempt_1/results/benchmark_report.json" >/dev/null
jq -e '.selected_spinup_candidate_id==27 and .numerical_library_threads.gpp==1 and .numerical_library_threads.sr==1 and .fixed_test_used==false and .full_chain_confirmation_performed==false' "${run}/products/final_configuration.json" >/dev/null
test "$(find "${run}/runs/benchmark/attempt_1/results" -maxdepth 1 -name 'trial_*.json' -type f | wc -l)" = 24
test "$(find "${run}/runs/screen/attempt_1/results" -maxdepth 2 -name 'result.json' -type f | wc -l)" = 30
test "$(find "${run}/manifests" -maxdepth 1 -name 'job_*.psv' -type f | wc -l)" = 4
for job in 24913052 24913126 24913339 24913455; do test -s "${run}/manifests/job_${job}.psv"; done
printf 'ITER022_FOUR_RECORD_VALIDATE_PASS records=report,summary,registry,handoff result=pass decision=%s active_jobs=0\n' "${decision}"
