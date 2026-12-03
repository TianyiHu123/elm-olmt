#!/usr/bin/env bash
# Read-only cross-record and retained-evidence closeout validation.
set -euo pipefail
readonly REPO=/xdisk/chopinsong/tianyihu/elm-olmt-mcmc
readonly CAMPAIGN="${REPO}/development/mcmc_optimization"
readonly ROOT=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter010_topology_equifinality
readonly REPORT="${CAMPAIGN}/iterations/iter010.md"
readonly SUMMARY="${CAMPAIGN}/summaries/iter010/summary.md"
readonly REGISTRY="${CAMPAIGN}/registry.csv"
readonly CUMULATIVE="${CAMPAIGN}/ITERATION_SUMMARY.md"
readonly HANDOFF="${CAMPAIGN}/handoff/CURRENT.md"
test "${1:-}" = --active-job-count
test "${2:-}" = 0
cd "${REPO}"
test "$(git branch --show-current)" = feature/mcmc-optimization
git diff --check
test "$(sha256sum "${CAMPAIGN}/MCMC_OPTIMIZATION_PLAN.md" | cut -d' ' -f1)" = 5ee74c5208f489c540f21a8c13ce0fbe0ed84ea1d6c9043d6eece2293a0860c0
sha256sum -c "${ROOT}/submitted/source.sha256" >/dev/null
(cd "${ROOT}" && sha256sum -c submitted/package.sha256 >/dev/null)
test "$(jq -r '.outcome' "${ROOT}/reviews/package_review.json")" = pass
test "$(jq -r '.outcome' "${ROOT}/reviews/result_review.json")" = pass
test "$(jq -r '.outcome' "${ROOT}/reviews/result_review_original_block.json")" = block
test "$(jq -r '.outcome' "${ROOT}/reviews/summary_correction_package_review.json")" = pass
test "$(jq -r '.outcome' "${ROOT}/reviews/result_review_attempt_002_block.json")" = block
test "$(jq -r '.outcome' "${ROOT}/reviews/wu3_correction_package_review.json")" = pass
test "$(sha256sum "${ROOT}/failed_attempts/synthesis/attempt_001/summary.md" | cut -d' ' -f1)" = ddf6fa8d3eb12e310dd5ac6bcc117756fcfcd0eb807e9d1ee93ef4bc8164b19a
test "$(sha256sum "${ROOT}/failed_attempts/synthesis/attempt_002/summary.md" | cut -d' ' -f1)" = c17d7fd3dd10ece06257307a8b8040eb135b5aed93fb94ebbd63a79401594a5f
(cd "${ROOT}" && sha256sum -c submitted/summary_correction.sha256 >/dev/null)
(cd "${ROOT}" && sha256sum -c submitted/wu3_correction.sha256 >/dev/null)
test "$(jq '.attempt' "${ROOT}/validation/synthesis_pass.json")" = 3
for key in preflight topology_ABBY topology_JERC predict_ABBY predict_JERC synthesis; do
  gate="${ROOT}/validation/${key}_pass.json"
  manifest="${ROOT}/validation/${key}_outputs.sha256"
  test "$(jq -r '.outcome' "${gate}")" = pass
  test "$(jq -r '.source_manifest_sha256' "${gate}")" = 8dd4e5e5cc461a52eb3a40177157e4658a2b9f8b55f69345b107b88678e695d0
  test "$(jq -r '.package_manifest_sha256' "${gate}")" = b1117fed3222314b83360195b8fe96da8a9422b9c3cfa78d0ba1ccaa2d1447ea
  test "$(jq -r '.output_manifest_sha256' "${gate}")" = "$(sha256sum "${manifest}" | cut -d' ' -f1)"
  sha256sum -c "${manifest}" >/dev/null
done
test "$(jq '.runs|length' "${ROOT}/preflight/source_inventory.json")" = 60
test "$(jq '.source_evaluations' "${ROOT}/preflight/source_inventory.json")" = 4
science=0
for site in ABBY JERC; do
  test "$(jq '.source_runs' "${ROOT}/diagnostics/${site}/topology.json")" = 30
  count="$(jq '.evaluations' "${ROOT}/diagnostics/${site}/predictions.json")"
  (( count >= 1 && count <= 10 ))
  science="$((science + count))"
  for figure in topology trajectories_transitions weight_sensitivity predictions likelihood_tradeoffs; do
    test -s "${ROOT}/figures/${site}_${figure}.png"
  done
done
(( science <= 20 ))
test -s "${ROOT}/summary.md"
rg -Fq '### Offline likelihood sensitivity and four-observable balance' "${ROOT}/summary.md"
test "$(du -sb "${ROOT}" | awk '{print $1}')" -le 8589934592
test -s "${ROOT}/accounting/all_iter010_jobs_final.psv"
awk -F'|' '
  NF < 9 || $3 != "COMPLETED" || $4 != "0:0" {bad=1}
  $1 !~ /\./ {jobs++; count[$1]++; next}
  $1 ~ /\.batch$/ {sub(/\.batch$/, "", $1); batch[$1]++; next}
  $1 ~ /\.extern$/ {sub(/\.extern$/, "", $1); ext[$1]++; next}
  {bad=1}
  END {
    if (bad || jobs < 8 || jobs > 12) exit 1
    for (id in count) if (count[id] != 1 || batch[id] != 1 || ext[id] != 1) exit 1
  }
' "${ROOT}/accounting/all_iter010_jobs_final.psv"
for file in "${REPORT}" "${SUMMARY}" "${REGISTRY}" "${CUMULATIVE}" "${HANDOFF}"; do test -s "${file}"; done
rg -Fq 'Status `completed`' "${REPORT}"
rg -Fq 'Status `completed`' "${SUMMARY}"
rg -Fq '## iter010' "${CUMULATIVE}"
rg -Fq 'iter010' "${REGISTRY}"
rg -Fq 'Last completed iteration: `iter010`' "${HANDOFF}"
rg -Fq 'Current status: `closed`' "${HANDOFF}"
printf 'ITER010_FOUR_RECORD_VALIDATE_PASS evaluations=%s jobs=%s\n' \
  "$((4 + science))" "$(awk -F'|' '$1 !~ /\./ {n++} END{print n+0}' "${ROOT}/accounting/all_iter010_jobs_final.psv")"
