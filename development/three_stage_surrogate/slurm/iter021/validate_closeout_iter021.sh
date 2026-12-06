#!/usr/bin/env bash
# Static four-record and retained-evidence closeout check; pass authoritative active job count.
set -euo pipefail
readonly repo=/xdisk/chopinsong/tianyihu/elm-olmt
readonly campaign=${repo}/development/three_stage_surrogate
readonly run=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter021_ppe2_spinup_optimization_attribution
readonly dataset=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe2_vertc/surrogate_input_data
readonly active_jobs=${1:?Pass authoritative active Iter021 job count}
test "${active_jobs}" = 0
readonly report=${campaign}/iterations/iter021.md
readonly summary=${campaign}/summaries/iter021/summary.md
readonly resource=${campaign}/summaries/iter021/resource_characterization.md
readonly cumulative=${campaign}/ITERATION_SUMMARY.md
readonly registry=${campaign}/registry.csv
readonly handoff=${campaign}/handoff/CURRENT.md
readonly decision=iter021_screen_no_winner_baseline_retained
readonly plan_sha=4c1856e1ec9979b6ecb95f27e26f1717b0c8617c0f504410617f696d875b9ec0
readonly snapshot_sha=469bd37871f1ba88bf74b7fd670291c8645548b1cbec550017d63f339cbcd334
readonly split_sha=27ac2e43bc531b73359233a56c5cc57a139531626db17f2b3247c50381216936
readonly ranking_sha=cdd95865bebf90ea6ff947c63989e062175adaafb425a6265eea6d6e40fffcbf
readonly attribution_sha=ffa590502109149ee4b923ee9ee09782547964ff38e7e1fd13dfe57fa65436e9
readonly ranking=${run}/runs/aggregate/attempt_1/results/ranking.json
readonly attribution=${run}/runs/attribution/attempt_1/results/attribution_report.json

for record in "${report}" "${summary}" "${cumulative}" "${handoff}"; do
  test -s "${record}"
  rg -qi 'iter021' "${record}"
  rg -q 'completed' "${record}"
  rg -q 'experiment' "${record}"
  rg -q "${decision}" "${record}"
  rg -q 'ABBY' "${record}" && rg -q 'JERC' "${record}" && rg -q 'OSBS' "${record}" && rg -q 'SOAP' "${record}"
  rg -q '655' "${record}" && rg -q '164' "${record}" && rg -q '205' "${record}"
  rg -q 'no_winner|no winner|No candidate' "${record}"
  rg -q 'baseline|Baseline' "${record}"
  rg -q 'fixed-test' "${record}"
done
for record in "${report}" "${summary}" "${handoff}"; do
  rg -q "${plan_sha}" "${record}"
  rg -q 'aligned' "${record}"
  rg -q "${run}" "${record}"
  rg -q 'amendment.*none|amendment.*\`none\`|No campaign-plan amendment' "${record}"
  rg -q 'conditional.*skipped|benchmark.*skipped|benchmark.*not run' "${record}"
  for job in 24910285 24910363 24910882 24911004; do rg -q "${job}" "${record}"; done
done
test -s "${resource}"
rg -q 'Status \`completed\`|Status: \`completed\`' "${report}"
rg -q 'phase \`closed\`|Phase: \`closed\`' "${report}"
rg -q 'status \`completed\`|Status: \`completed\`' "${handoff}"
rg -q 'phase \`closed\`|Phase: \`closed\`' "${handoff}"
rg -q 'Active job scope:.*none' "${handoff}"
rg -q 'No next iteration or runtime is proposed or authorized' "${handoff}"
test "$(rg -c '^iter021,' "${registry}")" = 1
rg -q '^iter021,2026-12-02T00:08:24-07:00,completed,experiment,' "${registry}"
rg -q "pass,\"${decision}" "${registry}"
rg -q 'expected_parent=a2ac9c8fd0fb93aaf0d9671aee53b1253b568eef' "${registry}"
rg -q 'validate_closeout_iter021.sh' "${registry}"
test "$(sha256sum "${campaign}/PLAN.md" | cut -d' ' -f1)" = "${plan_sha}"
test "$(sha256sum "${dataset}/manifests/dataset_snapshot_r0001.json" | cut -d' ' -f1)" = "${snapshot_sha}"
test "$(sha256sum "${dataset}/splits/member_split.json" | cut -d' ' -f1)" = "${split_sha}"
test "$(sha256sum "${ranking}" | cut -d' ' -f1)" = "${ranking_sha}"
test "$(sha256sum "${attribution}" | cut -d' ' -f1)" = "${attribution_sha}"
jq -e '.result=="pass" and .selection_status=="no_screen_winner" and .selected_candidate_id==null and .baseline_candidate_id==12 and (.candidates|length)==24 and ([.candidates[].eligible]|all(.==false))' "${ranking}" >/dev/null
jq -e '.result=="pass" and .screen_candidates_checked==24 and .screen_splits_checked==120 and .screen_selected_candidate_id==null' "${run}/runs/aggregate/attempt_1/results/independent_validation.json" >/dev/null
jq -e '.result=="pass" and .partition=="Iter020_development_validation" and .case_A_exact_baseline_replay==true and .truth_substitutions_are_production_inference==false and .truth_substitutions_supply_deployment_uncertainty==false and .metric_rows==40 and .member_rows==656 and (.site_evidence|length)==4 and ([.site_evidence[].negative_elm_gpp_count]|all(.==0))' "${attribution}" >/dev/null
jq -e '.result=="pass" and .attribution_site_case_resolution_rows_checked==40 and .attribution_metric_fields_checked==600' "${run}/runs/attribution/attempt_1/results/independent_validation.json" >/dev/null
test "$(wc -l < "${run}/runs/attribution/attempt_1/results/sr_case_metrics.csv")" = 41
test "$(wc -l < "${run}/runs/attribution/attempt_1/results/member_error_relationships.csv")" = 657
test "$(wc -l < "${run}/runs/aggregate/attempt_1/results/per_split_scores.csv")" = 121
for unit in benchmark fit evaluation; do test ! -e "${run}/runs/${unit}/attempt_1"; done
test "$(find "${run}/manifests" -maxdepth 1 -name 'job_*.psv' -type f | wc -l)" = 4
for job in 24910285 24910363 24910882 24911004; do test -s "${run}/manifests/job_${job}.psv"; done
printf 'ITER021_FOUR_RECORD_VALIDATE_PASS records=report,summary,registry,handoff result=pass decision=%s active_jobs=0\n' "${decision}"
