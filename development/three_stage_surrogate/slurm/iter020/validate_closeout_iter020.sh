#!/usr/bin/env bash
# Static four-record and retained-result closeout check; pass authoritative active job count.
set -euo pipefail
readonly repo=/xdisk/chopinsong/tianyihu/elm-olmt
readonly campaign=${repo}/development/three_stage_surrogate
readonly run=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter020_ppe2_four_site_baseline
readonly dataset=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe2_vertc/surrogate_input_data
readonly active_jobs=${1:?Pass authoritative active Iter020 job count}
test "${active_jobs}" = 0
readonly report=${campaign}/iterations/iter020.md
readonly summary=${campaign}/summaries/iter020/summary.md
readonly resource=${campaign}/summaries/iter020/resource_characterization.md
readonly cumulative=${campaign}/ITERATION_SUMMARY.md
readonly registry=${campaign}/registry.csv
readonly handoff=${campaign}/handoff/CURRENT.md
readonly fit=${run}/runs/fit/attempt_1/results
readonly evaluation=${run}/runs/evaluation/attempt_1/results
readonly fit_report_sha=55ec6fbba579180fa811c4bcdf4b43113a9d6540a003aeeb93b47aea0c114694
readonly artifact_sha=cf9cfe90f88fd5efe8495e28bb6f46c1c96fa94c755c68c043a42e84f1a1142e
readonly evaluation_sha=ac6ea45ddf8a8aeb27f94ea6c7b5df0c097060cba840a2a75860262bd19ce97f
readonly plan_sha=4c1856e1ec9979b6ecb95f27e26f1717b0c8617c0f504410617f696d875b9ec0
readonly snapshot_sha=469bd37871f1ba88bf74b7fd670291c8645548b1cbec550017d63f339cbcd334
readonly split_sha=27ac2e43bc531b73359233a56c5cc57a139531626db17f2b3247c50381216936

for record in "${report}" "${summary}" "${cumulative}" "${handoff}"; do
  test -f "${record}"
  rg -qi 'iter020' "${record}"
  rg -q 'experiment' "${record}"
  rg -q 'four_site_ppe2_baseline_characterized' "${record}"
  rg -q 'ABBY' "${record}" && rg -q 'JERC' "${record}" && rg -q 'OSBS' "${record}" && rg -q 'SOAP' "${record}"
  rg -q '655' "${record}" && rg -q '164' "${record}" && rg -q '205' "${record}"
  rg -q 'no.*fixed-test|fixed-test.*excluded|No fixed-test' "${record}"
  rg -q 'optimization' "${record}"
done
test -f "${resource}"
rg -q 'Status: `completed`' "${report}"
rg -q 'Phase: `closed`' "${report}"
rg -q 'Status: `completed`' "${handoff}"
rg -q 'Phase: `closed`' "${handoff}"
rg -q 'Active job scope: none' "${handoff}"
for record in "${report}" "${handoff}"; do
  rg -q "${plan_sha}" "${record}"
  rg -q 'aligned' "${record}"
  rg -q "${run}" "${record}"
  for job in 24890064 24890206 24890246 24906585; do rg -q "${job}" "${record}"; done
done
test "$(rg -c '^iter020,' "${registry}")" = 1
rg -q '^iter020,.*completed,experiment,.*pass,.*four_site_ppe2_baseline_characterized' "${registry}"
rg -q 'expected_parent=ef1468b32d5fcbe9eb1a9feacf7dcda659efd7db' "${registry}"
rg -q 'validate_closeout_iter020.sh' "${registry}"
test "$(sha256sum "${campaign}/PLAN.md" | awk '{print $1}')" = "${plan_sha}"
test "$(sha256sum "${dataset}/manifests/dataset_snapshot_r0001.json" | awk '{print $1}')" = "${snapshot_sha}"
test "$(sha256sum "${dataset}/splits/member_split.json" | awk '{print $1}')" = "${split_sha}"
test "$(sha256sum "${fit}/fit_report.json" | awk '{print $1}')" = "${fit_report_sha}"
test "$(sha256sum "${fit}/artifact_package/artifact_manifest.json" | awk '{print $1}')" = "${artifact_sha}"
test "$(sha256sum "${evaluation}/evaluation_report.json" | awk '{print $1}')" = "${evaluation_sha}"
test "$(jq -r '.result' "${fit}/fit_acceptance.json")" = pass
test "$(jq -r '.fit_report_sha256' "${fit}/fit_acceptance.json")" = "${fit_report_sha}"
test "$(jq -r '.artifact_manifest_sha256' "${fit}/fit_acceptance.json")" = "${artifact_sha}"
jq -e --arg snapshot "${snapshot_sha}" --arg split "${split_sha}" \
  '.result == "pass" and .fixed_test_fit_access == false and .fixture_only == false and .gpp_gate_exact == true and .gpp_output_policy == "hard_zero_v1" and .resolved_config.snapshot_sha256 == $snapshot and .resolved_config.global_split_sha256 == $split and (.training_member_ids | length) == 655 and (.validation_member_ids | length) == 164 and .site_row_offsets.SOAP.end == 158772000' \
  "${fit}/fit_report.json" >/dev/null
jq -e --arg snapshot "${snapshot_sha}" --arg split "${split_sha}" \
  '.result == "pass" and .partition == "validation" and .target_free_inference == true and .fixed_test_access == false and .gpp_gate_exact == true and .snapshot_sha256 == $snapshot and .global_split_sha256 == $split and .hourly_rows == 39753600 and (.training_member_ids | length) == 655 and (.validation_member_ids | length) == 164 and (.site_evidence | length) == 4 and .metric_rows.cn == 20 and .metric_rows.cn_low_stock == 20 and .metric_rows.flux == 20 and .metric_rows.joint == 10' \
  "${evaluation}/evaluation_report.json" >/dev/null
jq -e --arg sha "${evaluation_sha}" \
  '.result == "pass" and .partition == "validation" and .fixed_test_access == false and .compared_fields == 1084 and .rtol == 0.000001 and .atol == 0.000001 and .evaluation_report_sha256 == $sha' \
  "${evaluation}/metric_validation.json" >/dev/null
test "$(jq '.files | length' "${evaluation}/evaluation_report.json")" = 18
while IFS=$'\t' read -r path sha size; do
  test -f "${evaluation}/${path}"
  test "$(stat -c %s "${evaluation}/${path}")" = "${size}"
  test "$(sha256sum "${evaluation}/${path}" | awk '{print $1}')" = "${sha}"
done < <(jq -r '.files[] | [.path, .sha256, .size_bytes] | @tsv' "${evaluation}/evaluation_report.json")
while IFS=$'\t' read -r path sha size; do
  test -f "${fit}/artifact_package/${path}"
  test "$(stat -c %s "${fit}/artifact_package/${path}")" = "${size}"
  test "$(sha256sum "${fit}/artifact_package/${path}" | awk '{print $1}')" = "${sha}"
done < <(jq -r '.files[] | [.path, .sha256, .size_bytes] | @tsv' "${fit}/artifact_package/artifact_manifest.json")
test -z "$(find "${fit}" "${evaluation}" -maxdepth 1 -name '*.dat' -print -quit)"
printf 'ITER020_FOUR_RECORD_VALIDATE_PASS records=report,summary,registry,handoff result=pass decision=four_site_ppe2_baseline_characterized active_jobs=0\n'
