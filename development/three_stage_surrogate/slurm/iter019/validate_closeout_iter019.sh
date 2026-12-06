#!/usr/bin/env bash
# Static four-record and published-artifact closeout check; run only after terminal accounting.
set -euo pipefail
readonly repo=/xdisk/chopinsong/tianyihu/elm-olmt
readonly campaign=${repo}/development/three_stage_surrogate
readonly dataset=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe2_vertc/surrogate_input_data
readonly run=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter019_ppe2_data_init
readonly active_job_count=${1:?Pass authoritative active Iter019 job count}
test "${active_job_count}" = 0
readonly report=${campaign}/iterations/iter019.md
readonly summary=${campaign}/summaries/iter019/summary.md
readonly handoff=${campaign}/handoff/CURRENT.md
readonly cumulative=${campaign}/ITERATION_SUMMARY.md
readonly registry=${campaign}/registry.csv
readonly validation=${run}/evidence/scientific_validation.json
readonly catalog=${dataset}/catalog.json
test -f "${report}" && test -f "${summary}" && test -f "${handoff}" && test -f "${cumulative}" && test -f "${registry}"
test -f "${validation}" && test -f "${catalog}"
for record in "${report}" "${summary}" "${handoff}" "${cumulative}"; do
  rg -q 'Iter019|iter019' "${record}"
  rg -q 'data_initialization' "${record}"
  rg -q 'ABBY' "${record}" && rg -q 'JERC' "${record}" && rg -q 'OSBS' "${record}" && rg -q 'SOAP' "${record}"
  rg -q '819' "${record}" && rg -q '205' "${record}"
  rg -q 'no training|No training|no surrogate training' "${record}"
done
rg -q 'Status: `completed`' "${report}"
rg -q 'Phase: `closed`' "${report}"
rg -q 'Status: `completed`' "${handoff}"
rg -q 'Phase: `closed`' "${handoff}"
rg -q 'Active job scope: none' "${handoff}"
rg -q '24888738' "${report}" && rg -q '24888767' "${report}" && rg -q '24888812' "${report}" && rg -q '24888890' "${report}" && rg -q '24889200' "${report}"
rg -q '4c1856e1ec9979b6ecb95f27e26f1717b0c8617c0f504410617f696d875b9ec0' "${report}"
rg -q '4c1856e1ec9979b6ecb95f27e26f1717b0c8617c0f504410617f696d875b9ec0' "${handoff}"
test "$(rg -c '^iter019,' "${registry}")" = 1
jq -e '.result == "pass" and .dataset_id == "NEON_ppe2_vertc" and .no_training == true and .fixed_test_use == "structural only" and .development_count == 819 and .fixed_test_count == 205 and .site_hour_sum == 242400 and .rows.training_655 == 158772000 and .rows.validation_164 == 39753600 and .rows.all_development_819 == 198525600 and .rows.fixed_test_205 == 49692000 and .split_sha256 == "27ac2e43bc531b73359233a56c5cc57a139531626db17f2b3247c50381216936"' "${validation}" >/dev/null
snapshot_rel=$(jq -r '.current_snapshot' "${catalog}")
snapshot_sha=$(jq -r '.current_snapshot_sha256' "${catalog}")
test "$(sha256sum "${dataset}/${snapshot_rel}" | awk '{print $1}')" = "${snapshot_sha}"
test "$(jq -r '.schema' "${catalog}")" = three-stage-surrogate-catalog-v2
test "$(jq -r '.sites | join(",")' "${dataset}/${snapshot_rel}")" = ABBY,JERC,OSBS,SOAP
test "$(jq -r '.member_count' "${dataset}/${snapshot_rel}")" = 1024
test "$(jq -r '.revision' "${dataset}/${snapshot_rel}")" = r0001
test "$(jq -r '.snapshot_sha256' "${validation}")" = "${snapshot_sha}"
scan_sha=$(jq -r '.scientific_scan_sha256' "${catalog}")
test "$(sha256sum "${dataset}/manifests/scientific_scan.json" | awk '{print $1}')" = "${scan_sha}"
jq -e '.result == "pass" and .total_checked_values == 504077036' "${dataset}/manifests/scientific_scan.json" >/dev/null
test "$(sha256sum "${dataset}/splits/member_split.json" | awk '{print $1}')" = "$(jq -r '.split_sha256' "${validation}")"
for site in ABBY JERC OSBS SOAP; do
  test -f "${dataset}/auxiliary/${site}_spinup_preprocessing.nc"
  test -f "${dataset}/manifests/sources/${site}_v1.json"
  test -f "${dataset}/forcing_raw/${site}/2018-01.nc"
  test -f "${dataset}/forcing_raw/${site}/2024-12.nc"
done
printf 'ITER019_FOUR_RECORD_VALIDATE_PASS records=report,summary,registry,handoff snapshot=r0001 sites=ABBY,JERC,OSBS,SOAP members=1024 split=819/205 active_jobs=0\n'
