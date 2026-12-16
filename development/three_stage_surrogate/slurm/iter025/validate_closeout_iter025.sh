#!/usr/bin/env bash
# Read-only four-record, terminal-accounting, release and retention gate.
set -euo pipefail

readonly repo=/xdisk/chopinsong/tianyihu/elm-olmt
readonly campaign="${repo}/development/three_stage_surrogate"
readonly root=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter025_ppe2_efc_l3s3_full_release
readonly family=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe2_vertc_efc_l3s3/surrogate_products/three_stage_abby_jerc_osbs_soap
readonly stable="${family}/release_0001"
readonly plan_sha=ef71ea0e8ecbc67a14a1ed6380da6a9860c0e5622474f7c67d2acc6a8eb5aab3
readonly snapshot_sha=c9e4285860638ca5e5e9e2a1750c6d8c16f775bcc0b6721a2a09c8d9b7c0296b
readonly split_sha=dffedca095ee5d90d096fe183c5f88db08dc477836e6e7282e05c55a6df3b553
readonly release_sha=71cda7829e19680ecb3e28db9715ce181541e2d9072408bafd3c177844a9df6f
readonly catalog_sha=e8717fc9d79a7262a1ffeca20ce436d1aebf6105ae7855f75a7623deb103a4c0
readonly decision=four_site_efc_ppe2_surrogate_release_published
readonly report="${campaign}/iterations/iter025.md"
readonly summary="${campaign}/summaries/iter025/summary.md"
readonly cumulative="${campaign}/ITERATION_SUMMARY.md"
readonly registry="${campaign}/registry.csv"
readonly handoff="${campaign}/handoff/CURRENT.md"
readonly active_jobs="${1:?Pass authoritative active Iter025 job count}"

test "${active_jobs}" = 0
cd "${repo}"
test "$(hostname)" = junonia.hpc.arizona.edu
test "$(git rev-parse --abbrev-ref HEAD)" = feature/three-stage-surrogate
test "$(git rev-parse HEAD)" = 16c752f78850335be79c4b89bf0a917da5c51f96
test "$(sha256sum "${campaign}/PLAN.md" | cut -d' ' -f1)" = "${plan_sha}"
sha256sum -c "${campaign}/slurm/iter025/iter025_execution_manifest.sha256" >/dev/null
bash -n "${campaign}/slurm/iter025/validate_closeout_iter025.sh" "${campaign}/slurm/iter025/run_job_iter025.sh"
git diff --check

for record in "${report}" "${summary}" "${cumulative}" "${handoff}"; do
  test -s "${record}"
  for token in iter025 completed release pass "${decision}" ABBY JERC OSBS SOAP 819 205 fixed-test "${plan_sha}" "${snapshot_sha}" "${release_sha}"; do
    rg -qi "${token}" "${record}"
  done
done
for record in "${report}" "${summary}" "${handoff}"; do
  for token in "${split_sha}" "${root}" "${stable}" "${catalog_sha}"; do rg -q "${token}" "${record}"; done
  rg -qi 'alignment `aligned`|aligned' "${record}"
  rg -qi 'amendment recommendation `none`|further amendment recommendation `none`' "${record}"
done
rg -q 'status `completed`; phase `closed`' "${report}"
rg -q 'status `completed`; phase `closed`' "${handoff}"
rg -q 'Active job scope: none' "${handoff}"
rg -q 'No next iteration or runtime is proposed or authorized' "${report}"
rg -q 'No next iteration or runtime is proposed or authorized' "${summary}"
rg -q 'No next iteration or runtime is proposed or authorized' "${cumulative}"
rg -q 'No next iteration or runtime is proposed or authorized' "${handoff}"

python3 - "${registry}" "${decision}" "${root}" <<'PY'
import csv
import sys
with open(sys.argv[1], newline="") as stream:
    reader = csv.DictReader(stream)
    assert len(reader.fieldnames) == 14
    rows = [row for row in reader if row["iteration_id"] == "iter025"]
assert len(rows) == 1
row = rows[0]
assert None not in row and None not in row.values()
assert row["status"] == "completed" and row["work_type"] == "release"
assert row["acceptance_result"] == "pass" and sys.argv[2] in row["decision"]
assert row["output_root"] == sys.argv[3]
assert row["summary_path"] == "development/three_stage_surrogate/summaries/iter025"
assert row["closeout_mode"] == "committed"
assert "validate_closeout_iter025.sh" in row["closeout_identity"]
PY

readonly accounting="${root}/manifests/all_terminal_accounting.psv"
test "$(sha256sum "${accounting}" | cut -d' ' -f1)" = 26328894bf5f3a766bf9f8d5d6978d733eff38e62258848f70acd812945c6526
awk -F'|' 'NR==1 {next} {rows++; if ($3=="COMPLETED" && $4=="0:0") ok++; else if ($3=="FAILED" && $4=="1:0" && ($1=="24984663" || $1=="24984663.batch")) failed++; else bad++} END {exit !(rows==93 && ok==91 && failed==2 && bad==0)}' "${accounting}"
test "$(rg -c '^24991412_[0-9]+\|' "${accounting}")" = 18

for spec in \
  "${root}/runs/fit/attempt_1/results/fit_acceptance.json|565a058e376774882b47e844f964717817db524be00a9b873a0b1e1963838105" \
  "${root}/runs/evaluation/attempt_1/results/evaluation_report.json|4a7c98aec9612be7e67fa8091f2f92e6fe7724d55204b7d61aece5faf744b672" \
  "${root}/runs/validation/attempt_1/results/validation_report.json|9243a30aae49a393992c46e68c6cdd115521931e08599dd7d6ed19588116b8a3" \
  "${root}/runs/validation/attempt_1/consumer_validation/consumer_validation_report.json|eab5fce2c7d917a35c8dd2b03584e2a4df70946d202df438a92a6774b6adc18a" \
  "${root}/runs/publication/attempt_1/results/publication_report.json|e07c970991ff7536e085481b65f9286892a116f985785f2b56766767288416e7"; do
  path="${spec%%|*}"; expected="${spec#*|}"
  test "$(sha256sum "${path}" | cut -d' ' -f1)" = "${expected}"
done
jq -e '.result=="pass" and .payload_count==76 and .artifact_reload_replay==true and .independent_evaluation_replay==true and .uncertainty_extraction==true and .uncertainty_payload_count==36 and .depth_replay=="pass" and .candidate_validated_byte_identical==true' "${root}/runs/validation/attempt_1/results/validation_report.json" >/dev/null
jq -e '.result=="pass" and .member_chunk==16 and .library_threads==4 and .mcmc_sampling_performed==false and .mcmc_source_head=="b12308822574510f58a534e90975b0abc892c6b4" and ([.target_free_predictions[]|select(.members==16 and .hours==48 and .finite==true and .gpp_gate_exact==true)]|length)==4' "${root}/runs/validation/attempt_1/consumer_validation/consumer_validation_report.json" >/dev/null
jq -e '.result=="pass" and .payload_count==76 and .catalog_written_last==true and .staging_stable_byte_identical==true and .historical_ppe1_modified==false' "${root}/runs/publication/attempt_1/results/publication_report.json" >/dev/null

test "$(sha256sum "${stable}/release_manifest.json" | cut -d' ' -f1)" = "${release_sha}"
test "$(sha256sum "${family}/catalog.json" | cut -d' ' -f1)" = "${catalog_sha}"
jq -e --arg sha "${release_sha}" '.current_release=="release_0001" and .current_manifest_sha256==$sha and .training_partition=="development_819" and .evaluation_partition=="fixed_test_205" and .performance_threshold_applied==false' "${family}/catalog.json" >/dev/null
diff -qr "${root}/staging/candidate/attempt_1/release_0001" "${root}/staging/validated/attempt_1/release_0001" >/dev/null
diff -qr "${root}/staging/validated/attempt_1/release_0001" "${stable}" >/dev/null
test "$(jq '.files|length' "${stable}/release_manifest.json")" = 76
test "$(sha256sum "${root}/handoff/efc_consumer_config.json" | cut -d' ' -f1)" != ""
test "$(jq -r '.surrogate.release_root' "${root}/handoff/efc_consumer_config.json")" = "${stable}"
test "$(jq -r '.surrogate.uncertainty_root' "${root}/handoff/efc_consumer_config.json")" = "${stable}/uncertainty/handoff"
test "$(sha256sum /xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe2_vertc/surrogate_products/three_stage_abby_jerc_osbs_soap/release_0001/release_manifest.json | cut -d' ' -f1)" = be9950efeb8644e2226df23be3c3fecb656880e40bafc3a11deac63628acc3ff
test "$(sha256sum /xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe2_vertc/surrogate_products/three_stage_abby_jerc_osbs_soap/catalog.json | cut -d' ' -f1)" = fb46b29747343fc96044edb384a0361656ea8ac2d1cb5000d9973d12211103d3

test "$(find "${root}/runs/evaluation/attempt_1/scratch" -type f | wc -l)" = 0
test -s "${root}/runs/snapshot_validation/attempt_1/failure_evidence/validate_input_iter025_original.py"
readonly run_bytes="$(du -sb "${root}" | cut -f1)"
readonly release_bytes="$(du -sb "${stable}" | cut -f1)"
readonly failed_bytes="$(du -sb "${root}/runs/snapshot_validation/attempt_1/failure_evidence" | cut -f1)"
test "$((run_bytes+release_bytes))" -le $((5*1024*1024*1024))
test "$((run_bytes+release_bytes))" -le $((10*1024*1024*1024))
test "${failed_bytes}" -le $((10*1024*1024*1024))

printf 'ITER025_FOUR_RECORD_VALIDATE_PASS records=report,summary,registry,handoff result=pass decision=%s active_jobs=0 payloads=76 submissions=14 retries=1\n' "${decision}"
