#!/usr/bin/env bash
# Static four-record, source, accounting, product and scope validation.
set -euo pipefail

readonly repo=/xdisk/chopinsong/tianyihu/elm-olmt
readonly campaign="${repo}/development/three_stage_surrogate"
readonly root=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter023_ppe2_four_site_full_chain_robustness
readonly active_jobs="${1:?Pass authoritative active Iter023 job count}"
readonly report="${campaign}/iterations/iter023.md"
readonly summary="${campaign}/summaries/iter023/summary.md"
readonly cumulative="${campaign}/ITERATION_SUMMARY.md"
readonly registry="${campaign}/registry.csv"
readonly handoff="${campaign}/handoff/CURRENT.md"
readonly decision=ppe2_four_site_full_chain_robustness_characterized
readonly plan_sha=4c1856e1ec9979b6ecb95f27e26f1717b0c8617c0f504410617f696d875b9ec0
readonly snapshot_sha=469bd37871f1ba88bf74b7fd670291c8645548b1cbec550017d63f339cbcd334
readonly split_sha=592c9efa5e95a9365141637487cfcb8979dfeab2f088c03a6a58884b5741af48
readonly array_accounting_sha=50b526e95365e375a4fc6e031bc0ee711c10ea3099eaf37c81cbecff8f6f9475
readonly aggregate_accounting_sha=b0d18e9b0863722b37f22bdfd730ab402385e9713b4bb4ad4664c70021d6d7b7
readonly validation_accounting_sha=b0e4de21a7a15caae5c82ad6221deb90069006055274125b62e38c5da1f74e40
readonly aggregate_report_sha=07c0ed3bad503b305f4452fbff6d0f804d048658f7fa7fc79d005dab1547762b
readonly final_report_sha=aacc80c439cc93726e3093b23b2c15546f11d7420904843f5c1fa66343f4da5e
readonly manifest_sha=9beec32fd523262b4f80b4571542ac7bc81490e253a06b6f307d2eb59983d703
readonly uncertainty_sha=d21b5b73a25d8af788d895960900fdabdf8577a851bdc473606bd57917c86178

test "${active_jobs}" = 0
for record in "${report}" "${summary}" "${cumulative}" "${handoff}"; do
  test -s "${record}"
  rg -q 'iter023' "${record}"
  rg -q 'completed' "${record}"
  rg -q 'experiment' "${record}"
  rg -q "${decision}" "${record}"
  for site in ABBY JERC OSBS SOAP; do rg -q "${site}" "${record}"; done
  rg -q '655' "${record}" && rg -q '164' "${record}" && rg -q '205' "${record}"
  rg -q 'fixed-test' "${record}"
  rg -q 'one.*thread|one-thread|1 thread' "${record}"
  rg -q 'No next iteration or runtime is proposed or authorized' "${record}"
done
readonly cumulative_section="$(sed -n '/^## iter023 - /,$p' "${cumulative}")"
test -n "${cumulative_section}"
for token in iter023 completed experiment "${decision}" ABBY JERC OSBS SOAP 655 164 205 fixed-test "${final_report_sha}"; do
  rg -q "${token}" <<< "${cumulative_section}"
done
rg -q 'No next iteration or runtime is proposed or authorized' <<< "${cumulative_section}"
for record in "${report}" "${summary}" "${handoff}"; do
  rg -q "${plan_sha}" "${record}"
  rg -q 'aligned' "${record}"
  rg -q 'amendment.*none|amendment.*`none`|No campaign-plan amendment' "${record}"
  rg -q "${root}" "${record}"
  rg -q "${snapshot_sha}" "${record}"
  rg -q "${split_sha}" "${record}"
  rg -q "${final_report_sha}" "${record}"
  for job in 24914353 24914512 24914603 24914604 24926058 24935172 24935476; do
    rg -q "${job}" "${record}"
  done
done
rg -q 'status `completed`|Status: `completed`' "${report}"
rg -q 'phase `closed`|Phase: `closed`' "${report}"
rg -q 'status `completed`|Status: `completed`' "${handoff}"
rg -q 'phase `closed`|Phase: `closed`' "${handoff}"
rg -q 'Active job scope: none' "${handoff}"
rg -q 'No next iteration or runtime is proposed or authorized' "${handoff}"
test "$(rg -c '^iter023,' "${registry}")" = 1
rg -q "^iter023,.*completed,experiment,.*pass,\"${decision}" "${registry}"
rg -q 'validate_closeout_iter023.sh' "${registry}"
test "$(sha256sum "${campaign}/PLAN.md" | cut -d' ' -f1)" = "${plan_sha}"
cd "${repo}"
sha256sum -c "${campaign}/slurm/iter023/iter023_execution_manifest.sha256" >/dev/null
test "$(sha256sum "${root}/evidence/production_array_sacct.psv" | cut -d' ' -f1)" = "${array_accounting_sha}"
test "$(sha256sum "${root}/evidence/aggregate_sacct.psv" | cut -d' ' -f1)" = "${aggregate_accounting_sha}"
test "$(sha256sum "${root}/evidence/validation_sacct.psv" | cut -d' ' -f1)" = "${validation_accounting_sha}"
awk -F'|' 'NR>1 {if ($3!="COMPLETED" || $4!="0:0") bad++; if ($1 ~ /^24926058_[0-9]+$/) parents++; if ($1 ~ /^24926058_[0-9]+\.batch$/) batches++; if ($1 ~ /^24926058_[0-9]+\.extern$/) externs++} END {if (bad || parents!=18 || batches!=18 || externs!=18) exit 1}' "${root}/evidence/production_array_sacct.psv"
for accounting in aggregate validation; do
  awk -F'|' 'NR>1 {if ($3!="COMPLETED" || $4!="0:0") bad++; rows++} END {if (bad || rows!=3) exit 1}' "${root}/evidence/${accounting}_sacct.psv"
done
test "$(sha256sum "${root}/runs/aggregate/attempt_1/results/aggregate_report.json" | cut -d' ' -f1)" = "${aggregate_report_sha}"
test "$(sha256sum "${root}/runs/validation/attempt_1/results/final_validation_report.json" | cut -d' ' -f1)" = "${final_report_sha}"
test "$(sha256sum "${root}/products/products_manifest.json" | cut -d' ' -f1)" = "${manifest_sha}"
test "$(sha256sum "${root}/handoff/uncertainty_handoff.json" | cut -d' ' -f1)" = "${uncertainty_sha}"
jq -e '.result=="pass" and .repetitions==20 and .metric_distribution_rows==1600 and .cn_member_rows==13120 and .cn_member_balanced_rows==3276 and .cn_covariance_rows==320 and .cn_member_balanced_covariance_rows==16 and .gpp_gate_rows==200' "${root}/runs/aggregate/attempt_1/results/aggregate_report.json" >/dev/null
jq -e '.result=="pass" and .repetitions==20 and .cn_occurrences==13120 and .member_balanced_rows==3276 and .metric_rows==1600 and .MCMC_compact_extraction=="pass" and .hourly_model_replay==false and .fixed_test_access==false' "${root}/runs/validation/attempt_1/results/final_validation_report.json" >/dev/null
test "$(jq '.files|length' "${root}/products/products_manifest.json")" = 36
while IFS=$'\t' read -r name digest size; do
  file="${root}/products/${name}"
  test -f "${file}"
  test "$(sha256sum "${file}" | cut -d' ' -f1)" = "${digest}"
  test "$(stat -c %s "${file}")" = "${size}"
  cmp -s "${root}/runs/aggregate/attempt_1/results/${name}" "${file}"
done < <(jq -r '.files|to_entries[]|[.key,.value.sha256,.value.size_bytes]|@tsv' "${root}/products/products_manifest.json")
for name in products_manifest.json uncertainty_handoff.json; do
  cmp -s "${root}/runs/aggregate/attempt_1/results/${name}" "${root}/products/${name}"
  cmp -s "${root}/runs/aggregate/attempt_1/results/${name}" "${root}/handoff/${name}"
done
cmp -s "${root}/runs/validation/attempt_1/results/final_validation_report.json" "${root}/handoff/final_validation_report.json"
test "$(find "${root}" -type f -printf '%s\n' | awk '{s+=$1} END {printf "%.0f",s}')" -le $((5*1024*1024*1024))
test "$(find "${root}/manifests" -maxdepth 1 -name 'job_*.psv' -type f | wc -l)" = 7

printf 'ITER023_FOUR_RECORD_VALIDATE_PASS records=report,summary,registry,handoff result=pass decision=%s active_jobs=0\n' "${decision}"
