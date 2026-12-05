#!/usr/bin/env bash
# Read-only four-record, terminal-accounting, release and retention validation.
set -euo pipefail

readonly repo=/xdisk/chopinsong/tianyihu/elm-olmt
readonly campaign="${repo}/development/three_stage_surrogate"
readonly root=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter024_ppe2_four_site_final_release
readonly stable=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe2_vertc/surrogate_products/three_stage_abby_jerc_osbs_soap/release_0001
readonly family=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe2_vertc/surrogate_products/three_stage_abby_jerc_osbs_soap
readonly report="${campaign}/iterations/iter024.md"
readonly summary="${campaign}/summaries/iter024/summary.md"
readonly cumulative="${campaign}/ITERATION_SUMMARY.md"
readonly registry="${campaign}/registry.csv"
readonly handoff="${campaign}/handoff/CURRENT.md"
readonly decision=four_site_ppe2_final_surrogate_release_published
readonly plan_sha=4c1856e1ec9979b6ecb95f27e26f1717b0c8617c0f504410617f696d875b9ec0
readonly snapshot_sha=469bd37871f1ba88bf74b7fd670291c8645548b1cbec550017d63f339cbcd334
readonly split_sha=27ac2e43bc531b73359233a56c5cc57a139531626db17f2b3247c50381216936
readonly release_sha=be9950efeb8644e2226df23be3c3fecb656880e40bafc3a11deac63628acc3ff
readonly catalog_sha=fb46b29747343fc96044edb384a0361656ea8ac2d1cb5000d9973d12211103d3
readonly active_jobs="${1:?Pass authoritative active Iter024 job count}"
test "${active_jobs}" = 0
cd "${repo}"
test "$(git rev-parse --abbrev-ref HEAD)" = feature/three-stage-surrogate
test "$(git rev-parse HEAD)" = 0c97bb4e5daa5bc9f749b2811f1faabc745930a7
test "$(sha256sum "${campaign}/PLAN.md" | cut -d' ' -f1)" = "${plan_sha}"
sha256sum -c "${campaign}/slurm/iter024/iter024_execution_manifest.sha256" >/dev/null
bash -n "${campaign}/slurm/iter024/run_job_iter024.sh" "${campaign}/slurm/iter024/validate_closeout_iter024.sh"
git diff --check

for record in "${report}" "${summary}" "${cumulative}" "${handoff}"; do
  test -s "${record}"
  for token in iter024 completed release "${decision}" ABBY JERC OSBS SOAP 819 205 fixed-test 'one numerical-library thread' 'No next iteration or runtime is proposed or authorized'; do
    rg -qi "${token}" "${record}"
  done
done
for record in "${report}" "${summary}" "${handoff}"; do
  for token in "${plan_sha}" "${snapshot_sha}" "${split_sha}" "${root}" "${release_sha}" "${catalog_sha}"; do rg -q "${token}" "${record}"; done
  rg -q 'aligned' "${record}"
  rg -q 'amendment.*none|No campaign-plan amendment' "${record}"
done
rg -q 'status `completed`.*phase `closed`' "${report}"
rg -q 'status `completed`.*phase `closed`' "${handoff}"
rg -q 'Active job scope: none' "${handoff}"
readonly section="$(sed -n '/^## iter024 - /,$p' "${cumulative}")"
test -n "${section}"
for token in iter024 completed release "${decision}" ABBY JERC OSBS SOAP 819 205 fixed-test "${release_sha}"; do rg -q "${token}" <<< "${section}"; done
test "$(rg -c '^iter024,' "${registry}")" = 1
rg -q '^iter024,.*completed,release,.*pass,.*four_site_ppe2_final_surrogate_release_published' "${registry}"
rg -q 'validate_closeout_iter024.sh' "${registry}"
test "$(awk -F, '/^iter024,/{print NF}' "${registry}")" = 14

while IFS='|' read -r unit job digest state; do
  file="${root}/evidence/${unit}_${job}_sacct.psv"
  test -f "${file}"
  test "$(sha256sum "${file}" | cut -d' ' -f1)" = "${digest}"
  awk -F'|' -v job="${job}" -v state="${state}" 'NR==1{next} {rows++; if ($1==job || $1==job ".batch") {if ($3!=state || $4!="0:0" && state=="COMPLETED" || $4!="1:0" && state=="FAILED") bad++} else if ($1==job ".extern") {if ($3!="COMPLETED" || $4!="0:0") bad++} else bad++} END {if (rows!=3 || bad) exit 1}' "${file}"
done <<'ACCOUNTING'
preflight|24949845|fcf150276fc52668e4743dbab3b0afce047d80164274fd3463b228f7235342f2|FAILED
preflight|24949864|4b2a2d496f50d94530e944b969bd6e74cc91dea286661e9f036fe92701e9d70f|FAILED
preflight|24949890|7f50ab93808fcdf5c6ec4dd47975b86926bd1ee53637f52581966c029f1f3346|COMPLETED
fit|24949912|325cb4cbad73d952c68f17569094e5ac85c3af6d2cb7c233ba961d1bc5c06b7e|COMPLETED
evaluation|24956769|eced25a220743c85d24860450dabbbd43b74c030a7b162cf05ae4712178a18b3|FAILED
evaluation|24957049|44a12172f894dd9018780d2e8b465fe24fa89178209d7383a3d619302fde231b|COMPLETED
staging|24957264|39eec6c66bbc1a7f1f336aa9c9b8e9bfaed5e33d3662ea8125c9ef20e55efa7b|COMPLETED
validation|24957321|9e35377e903a68dfa222451b945bd71cd355e00e7f0ec2da51cc1854191d1bcb|COMPLETED
publication|24957392|9f3ddf33be77218485e1ad7b0f8267a883fc11e68367672ddadd95bb64e153c1|COMPLETED
ACCOUNTING
test "$(find "${root}/manifests" -maxdepth 1 -name 'job_*.psv' -type f | wc -l)" = 9

while IFS='|' read -r path digest; do test "$(sha256sum "${path}" | cut -d' ' -f1)" = "${digest}"; done <<REPORTS
${root}/runs/fit/attempt_1/results/fit_acceptance.json|d5910d7e087dec53a9e016150e3c99652db586125b7f53439ab6b89a72fdcc03
${root}/runs/evaluation/attempt_2/results/evaluation_report.json|c153d560a07656f4f881bf869fca3f9102a6e6b0f80e3d558959322d18febb79
${root}/runs/validation/attempt_1/results/validation_report.json|3023e36774d0a00d3e080644b402ffd1f2bfbf1368e203496292662db5a9263a
${root}/runs/publication/attempt_1/results/publication_report.json|810649a750f931ed2b3dab2c156023496a45f88616d90d2d60c0c73edfdcdc8d
REPORTS
jq -e '.result=="pass" and .payload_count==76 and .artifact_reload_replay==true and .independent_evaluation_replay==true and .uncertainty_extraction==true and .uncertainty_payload_count==36 and .depth_replay=="pass" and .candidate_validated_byte_identical==true and .stable_published==false' "${root}/runs/validation/attempt_1/results/validation_report.json" >/dev/null
jq -e '.result=="pass" and .payload_count==76 and .catalog_written_last==true and .staging_stable_byte_identical==true and .historical_ppe1_modified==false' "${root}/runs/publication/attempt_1/results/publication_report.json" >/dev/null
for tree in "${root}/staging/candidate/attempt_1/release_0001" "${root}/staging/validated/attempt_1/release_0001" "${stable}"; do
  test "$(sha256sum "${tree}/release_manifest.json" | cut -d' ' -f1)" = "${release_sha}"
  while IFS=$'\t' read -r rel digest size; do
    file="${tree}/${rel}"
    test -f "${file}"
    test "$(stat -c %s "${file}")" = "${size}"
    test "$(sha256sum "${file}" | cut -d' ' -f1)" = "${digest}"
  done < <(jq -r '.files[] | [.path,.sha256,.size_bytes] | @tsv' "${tree}/release_manifest.json")
done
test "$(jq '.files|length' "${stable}/release_manifest.json")" = 76
diff -qr "${root}/staging/candidate/attempt_1/release_0001" "${root}/staging/validated/attempt_1/release_0001" >/dev/null
diff -qr "${root}/staging/validated/attempt_1/release_0001" "${stable}" >/dev/null
test "$(sha256sum "${family}/catalog.json" | cut -d' ' -f1)" = "${catalog_sha}"
jq -e --arg sha "${release_sha}" '.current_release=="release_0001" and .current_manifest_sha256==$sha and .training_partition=="development_819" and .evaluation_partition=="fixed_test_205" and .uncertainty_source=="iter023_development_only" and .performance_threshold_applied==false' "${family}/catalog.json" >/dev/null
for spec in 'uncertainty/handoff/products_manifest.json|9beec32fd523262b4f80b4571542ac7bc81490e253a06b6f307d2eb59983d703' 'uncertainty/handoff/uncertainty_handoff.json|d21b5b73a25d8af788d895960900fdabdf8577a851bdc473606bd57917c86178' 'uncertainty/handoff/final_validation_report.json|aacc80c439cc93726e3093b23b2c15546f11d7420904843f5c1fa66343f4da5e'; do
  rel="${spec%%|*}"; sha="${spec#*|}"; test "$(sha256sum "${stable}/${rel}" | cut -d' ' -f1)" = "${sha}"
done
test "$(jq '.files|length' "${stable}/uncertainty/products/products_manifest.json")" = 36
test ! -e "${root}/runs/evaluation/attempt_2/scratch"
test "$(sha256sum "${root}/evidence/successful_evaluation_scratch_removed_2026-12-04.sha256" | cut -d' ' -f1)" = fce2a8e8d24dafef07e57d4f16b9e28e3b56a45b8d4e6a0bac6a2fec969fff16
readonly total_bytes="$(find "${root}" -type f -printf '%s\n' | awk '{s+=$1} END {printf "%.0f",s}')"
readonly failed_bytes="$(find "${root}/runs/evaluation/attempt_1" -type f -printf '%s\n' | awk '{s+=$1} END {printf "%.0f",s}')"
readonly stable_bytes="$(find "${stable}" -type f -printf '%s\n' | awk '{s+=$1} END {printf "%.0f",s}')"
test "${failed_bytes}" -le $((150*1024*1024*1024))
test "$((total_bytes-failed_bytes+stable_bytes))" -le $((5*1024*1024*1024))

printf 'ITER024_FOUR_RECORD_VALIDATE_PASS records=report,summary,registry,handoff result=pass decision=%s active_jobs=0 payloads=76\n' "${decision}"
