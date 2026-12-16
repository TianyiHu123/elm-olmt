#!/usr/bin/env bash
set -euo pipefail

readonly REPO_ROOT=/xdisk/chopinsong/tianyihu/elm-olmt
readonly BASE=development/three_stage_surrogate
readonly REPORT=${BASE}/iterations/iter017.md
readonly SUMMARY=${BASE}/summaries/iter017/summary.md
readonly HANDOFF=${BASE}/handoff/CURRENT.md
readonly CUMULATIVE=${BASE}/ITERATION_SUMMARY.md
readonly REGISTRY=${BASE}/registry.csv
readonly EVIDENCE=${BASE}/summaries/iter017/evidence.sha256
readonly ACCOUNTING=${BASE}/summaries/iter017/job_accounting.psv
readonly OUTPUT=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter017_generalize_mcmc_compatibility
readonly PARITY=${OUTPUT}/runs/ppe1_parity/attempt_1/results/parity_report.json
readonly FIXTURE=${OUTPUT}/runs/four_site_fixture/attempt_1/results/fixture_report.json
readonly PREFLIGHT=${OUTPUT}/runs/preflight/attempt_1/results/preflight_report.json

cd "$REPO_ROOT"
git diff --check
sha256sum -c "$EVIDENCE" >/dev/null
sha256sum -c "${BASE}/slurm/iter017/iter017_execution_manifest.sha256" >/dev/null
bash -n "${BASE}/slurm/iter017/"*.slurm "${BASE}/slurm/iter017/validate_closeout_iter017.sh"
test "$(sha256sum "${BASE}/PLAN.md" | cut -d' ' -f1)" = 5d2ef1572cf7d3643fa270ad8f65e10820eba70b44a59215046c35c918c5e2d5
for file in "$REPORT" "$SUMMARY" "$HANDOFF" "$CUMULATIVE" "$REGISTRY" "$ACCOUNTING"; do
  test -s "$file"
done
for file in "$REPORT" "$SUMMARY" "$HANDOFF" "$CUMULATIVE"; do
  rg -q 'generalized_implementation_validated' "$file"
  rg -q 'iter017|Iter017' "$file"
done
rg -q 'Status: `completed`' "$REPORT"
rg -q 'Phase: `closed`' "$REPORT"
rg -q 'Status: `completed`' "$HANDOFF"
rg -q 'Phase: `closed`' "$HANDOFF"
rg -q 'Active job scope: none' "$HANDOFF"
rg -q 'Active monitoring: none' "$HANDOFF"
rg -q 'No Iter018 runtime or kickoff is authorized' "$REPORT"
rg -q 'No Iter018 runtime or kickoff is authorized' "$HANDOFF"
for file in "$REPORT" "$SUMMARY" "$HANDOFF"; do
  rg -q '5d2ef1572cf7d3643fa270ad8f65e10820eba70b44a59215046c35c918c5e2d5' "$file"
  rg -q '926b06a5619ad876c005180e835c80d3d366ab53f23e7e3b920c733e206a9121' "$file"
done
for job in 24872456 24872514 24872547; do
  rg -q "$job" "$REPORT" "$SUMMARY" "$HANDOFF" "$ACCOUNTING"
  rg -q "^${job}\\|COMPLETED\\|0:0\\|" "$ACCOUNTING"
done
test "$(wc -l < "$ACCOUNTING")" -eq 9
test "$(jq -r '.result' "$PREFLIGHT")" = pass
test "$(jq -r '.training_performed,.production_ppe2_preparation' "$PREFLIGHT")" = $'false\nfalse'
test "$(jq -r '.result' "$PARITY")" = pass
test "$(jq -r '[.comparisons[]|.failed]|add' "$PARITY")" = 0
jq -e '[.comparisons[]|.max_abs]|max == 0' "$PARITY" >/dev/null
test "$(jq -r '.comparisons|length' "$PARITY")" = 45
jq -e '.rtol == 0.000001 and .atol == 0.000001' "$PARITY" >/dev/null
test "$(jq -r '.result' "$FIXTURE")" = pass
test "$(jq -r '.repetition_count' "$FIXTURE")" = 2
test "$(jq -r '.negative_cases|length' "$FIXTURE")" = 22
test "$(jq -r '.target_free,.gpp_gate_exact,.production_ppe2_preparation,.fixed_test_fit_access' "$FIXTURE")" = $'true\ntrue\nfalse\nfalse'
test "$(jq -r '.sites|join(",")' "$FIXTURE")" = ABBY,JERC,OSBS,SOAP
test "$(du -sb "$OUTPUT" | cut -f1)" -lt 1073741824
cmp -s "${BASE}/summaries/iter017/mcmc_compatibility_handoff.md" "$OUTPUT/handoff/mcmc_compatibility_handoff.md"
test "$(awk 'BEGIN{q=0;n=1} {for(i=1;i<=length($0);i++){c=substr($0,i,1); if(c=="\""){if(q && substr($0,i+1,1)=="\""){i++}else{q=!q}}else if(c=="," && !q){n++}}} END{print n}' <<<"$(tail -n 1 "$REGISTRY")")" -eq 14
test "$(tail -n 1 "$REGISTRY" | cut -d, -f1)" = iter017
rg -q 'validator=validate_closeout_iter017.sh' "$REGISTRY"
echo 'ITER017_FOUR_RECORD_VALIDATE_PASS records=report,summary,registry,handoff result=pass decision=generalized_implementation_validated active_jobs=0'
