#!/usr/bin/env bash
# Read-only cross-record and retained-evidence closeout validation.
set -euo pipefail

readonly REPO=/xdisk/chopinsong/tianyihu/elm-olmt-mcmc
readonly CAMPAIGN="${REPO}/development/mcmc_optimization"
readonly ROOT=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter011_likelihood_production_preparation
readonly PLAN_HASH=fbdf858b7254ac81962ddd81942e8f74ce8eb81f52cedad6d51838a34a8872f2
readonly SOURCE_HASH=0c6de639cf44f584a9564759311142941eeebb10910eb707fb7b1f22f3c9ae7d
readonly PACKAGE_HASH=dedffd8a98a6ad66f81dde97d3f778fbb21049431ad36965ff978be419a73a7b

test "${1:-}" = --active-job-count
test "${2:-}" = 0
cd "${REPO}"
test "$(git branch --show-current)" = feature/mcmc-optimization
git diff --check
test "$(sha256sum "${CAMPAIGN}/MCMC_OPTIMIZATION_PLAN.md" | cut -d' ' -f1)" = "${PLAN_HASH}"
sha256sum -c "${ROOT}/submitted/source.sha256" >/dev/null
(cd "${ROOT}" && sha256sum -c submitted/package.sha256 >/dev/null)
test "$(sha256sum "${ROOT}/submitted/source.sha256" | cut -d' ' -f1)" = "${SOURCE_HASH}"
test "$(sha256sum "${ROOT}/submitted/package.sha256" | cut -d' ' -f1)" = "${PACKAGE_HASH}"
test "$(jq -r '.verdict' "${ROOT}/reviews/recovery_package_review_002.json")" = pass
test "$(jq -r '.outcome' "${ROOT}/reviews/result_review.json")" = pass

check_gate() {
  local key="$1" gate="${ROOT}/validation/${1}_pass.json" manifest="${ROOT}/validation/${1}_outputs.sha256"
  test "$(jq -r '.result' "${gate}")" = pass
  test "$(jq -r '.work' "${gate}")" = "${key}"
  test "$(jq -r '.source_manifest_sha256' "${gate}")" = "${SOURCE_HASH}"
  test "$(jq -r '.package_manifest_sha256' "${gate}")" = "${PACKAGE_HASH}"
  test "$(jq -r '.output_manifest_sha256' "${gate}")" = "$(sha256sum "${manifest}" | cut -d' ' -f1)"
  (cd "${ROOT}" && sha256sum -c "${manifest}" >/dev/null)
}

for key in preflight site_ABBY site_JERC validate_ABBY validate_JERC synthesis; do
  check_gate "${key}"
done

for site in ABBY JERC; do
  test "$(jq -r '.result' "${ROOT}/validation/${site}/likelihood_fixture.json")" = pass
  test "$(jq -r '.fixture_proposals' "${ROOT}/validation/${site}/likelihood_fixture.json")" = 3072
  test "$(jq '.populations | length' "${ROOT}/preparation/${site}/populations.json")" = 6
  test "$(jq '.candidates | length' "${ROOT}/preparation/${site}/inventory.json")" -le 512
  test "$(jq -r '.within_approved_bounds' "${ROOT}/likelihood/${site}/source_parity_audit.json")" = true
  test "$(jq '.retained | length' "${ROOT}/likelihood/${site}/routing.json")" = 3
  test "$(jq -r '.retained | join(",")' "${ROOT}/likelihood/${site}/routing.json")" = L0,L1,W8
  test "$(jq -r '.window_proposals' "${ROOT}/diagnostics/${site}/proposal_influence.json")" = 81920
  test "$(jq -r '.perturbation_evaluations' "${ROOT}/diagnostics/${site}/sensitivity.json")" -le 1008
  test -s "${ROOT}/diagnostics/${site}/families.json"
  test -s "${ROOT}/diagnostics/${site}/pareto.json"
  test -s "${ROOT}/diagnostics/${site}/family_daily_predictions.npz"
  test -s "${ROOT}/figures/${site}_iter011_science.png"
  test -s "${ROOT}/figures/${site}_parameter_families.png"
  for task in 0 1 2 3 4 5; do
    passing=0
    for attempt in 1 2 3 4 5 6 7; do
      key="sample_${site}_${task}_attempt_${attempt}"
      if test -e "${ROOT}/validation/${key}_pass.json"; then
        check_gate "${key}"
        jq -e '.result == "pass" and .walkers == 64 and .steps == 128 and .proposals == 8192 and .checkpoint_steps == [64,128]' \
          "${ROOT}/validation/${site}/chains/task_$(printf '%02d' "${task}")/attempt_$(printf '%03d' "${attempt}")/sample_report.json" >/dev/null
        passing=$((passing + 1))
      fi
    done
    test "${passing}" -eq 1
  done
done

test "$(jq -r '.result' "${ROOT}/validation/synthesis_report.json")" = pass
test "$(jq -r '.extra_science_evaluations' "${ROOT}/validation/synthesis_report.json")" -le 54
test "$(du -sb "${ROOT}" | awk '{print $1}')" -le 8589934592
test -s "${ROOT}/summary.md"
rg -Fq '## Compact hypothesis assessment' "${ROOT}/summary.md"
rg -Fq '## Proposed Iter012 production design — not executed' "${ROOT}/summary.md"

readonly REPORT="${CAMPAIGN}/iterations/iter011.md"
readonly SUMMARY="${CAMPAIGN}/summaries/iter011/summary.md"
readonly REGISTRY="${CAMPAIGN}/registry.csv"
readonly CUMULATIVE="${CAMPAIGN}/ITERATION_SUMMARY.md"
readonly HANDOFF="${CAMPAIGN}/handoff/CURRENT.md"
for file in "${REPORT}" "${SUMMARY}" "${REGISTRY}" "${CUMULATIVE}" "${HANDOFF}"; do
  test -s "${file}"
done
test "$(awk '/^## Status$/ {in_status=1; next} /^## / {in_status=0} in_status && /^- Status: / {print; exit}' "${REPORT}")" = \
  '- Status: `completed`; phase: `closed`; work type: `diagnostics | implementation | validation | scientific assessment`.'
rg -Fq 'Status `completed`' "${SUMMARY}"
rg -Fq '## iter011' "${CUMULATIVE}"
rg -Fq 'iter011' "${REGISTRY}"
rg -Fq 'Last completed iteration: `iter011`' "${HANDOFF}"
rg -Fq 'Current status: `closed`' "${HANDOFF}"
rg -Fq 'Iter012' "${REPORT}"
rg -Fq 'Iter012' "${SUMMARY}"
rg -Fq 'Iter012' "${HANDOFF}"
test -s "${ROOT}/accounting/all_iter011_jobs_final.psv"
awk -F'|' '
  NR == 1 {if ($1 != "JobID" || $3 != "State" || $4 != "ExitCode") bad=1; next}
  NF < 11 {bad=1; next}
  {
    rows++
    id=$1
    if (id ~ /\.batch$/) {sub(/\.batch$/, "", id); batch[id]++}
    else if (id ~ /\.extern$/) {sub(/\.extern$/, "", id); external[id]++}
    else {leaf[id]++; roots++}
    if ($3 != "COMPLETED" && $3 != "FAILED") bad=1
    if ($3 == "FAILED") {
      failed++
      if (id != "24950156" && id != "24950157") bad=1
      if ($4 != "1:0") bad=1
    } else if ($4 != "0:0") bad=1
  }
  END {
    if (bad || rows != 66 || roots != 22 || failed != 4) exit 1
    for (id in leaf) if (leaf[id] != 1 || batch[id] != 1 || external[id] != 1) exit 1
    split("24950135 24950156 24950157 24950250 24950346 24950370 24950371 24950415 24950416 24950775", jobs, " ")
    for (i in jobs) if (leaf[jobs[i]] != 1) exit 1
    for (i=0; i<6; i++) if (leaf["24950500_" i] != 1 || leaf["24950501_" i] != 1) exit 1
  }
' "${ROOT}/accounting/all_iter011_jobs_final.psv"
printf 'ITER011_FOUR_RECORD_VALIDATE_PASS\n'
