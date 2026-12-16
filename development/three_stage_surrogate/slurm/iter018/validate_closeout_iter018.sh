#!/usr/bin/env bash
set -euo pipefail

readonly REPO_ROOT=/xdisk/chopinsong/tianyihu/elm-olmt
readonly BASE=development/three_stage_surrogate
readonly REPORT=${BASE}/iterations/iter018.md
readonly SUMMARY=${BASE}/summaries/iter018/summary.md
readonly HANDOFF=${BASE}/handoff/CURRENT.md
readonly CUMULATIVE=${BASE}/ITERATION_SUMMARY.md
readonly REGISTRY=${BASE}/registry.csv
readonly EVIDENCE=${BASE}/summaries/iter018/evidence.sha256
readonly ACCOUNTING=${BASE}/summaries/iter018/job_accounting.psv
readonly OUTPUT=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter018_hardening_resources
readonly PREFLIGHT=${OUTPUT}/runs/preflight/attempt_1/results/preflight_report.json
readonly FIXTURE=${OUTPUT}/runs/fixture/attempt_1/results/fixture_report.json
readonly EXTENSION=${OUTPUT}/runs/fixture/attempt_1/results/iter018_fixture_extension.json
readonly PARITY=${OUTPUT}/runs/parity/attempt_1/results/parity_report.json
readonly PARITY_EXTENSION=${OUTPUT}/runs/parity/attempt_1/results/iter018_parity_extension.json
readonly BENCHMARK=${OUTPUT}/runs/benchmark/attempt_1/results/benchmark_report.json

cd "$REPO_ROOT"
git diff --check
sha256sum -c "$EVIDENCE" >/dev/null
sha256sum -c "${BASE}/slurm/iter018/iter018_execution_manifest.sha256" >/dev/null
bash -n "${BASE}/slurm/iter018/"*.slurm "${BASE}/slurm/iter018/validate_closeout_iter018.sh"
test "$(sha256sum "${BASE}/PLAN.md" | cut -d' ' -f1)" = 4c1856e1ec9979b6ecb95f27e26f1717b0c8617c0f504410617f696d875b9ec0
for file in "$REPORT" "$SUMMARY" "$HANDOFF" "$CUMULATIVE" "$REGISTRY" "$ACCOUNTING"; do
  test -s "$file"
done
for file in "$REPORT" "$SUMMARY" "$HANDOFF" "$CUMULATIVE"; do
  rg -q 'generalized_hardening_validated' "$file"
  rg -q 'iter018|Iter018' "$file"
done
for file in "$REPORT" "$SUMMARY" "$HANDOFF"; do
  rg -q '4c1856e1ec9979b6ecb95f27e26f1717b0c8617c0f504410617f696d875b9ec0' "$file"
  rg -q '66074f4034dbcb691afb5fc6639ec10382611509bcd0e1aec622a5fa100573bf' "$file"
done
rg -q 'Status: `completed`; Phase: `closed`' "$REPORT"
rg -q 'Status: `completed`; Phase: `closed`' "$HANDOFF"
rg -q 'Active job scope: none' "$HANDOFF"
rg -q 'Active monitoring: none' "$HANDOFF"
rg -qi 'No subsequent iteration or production/MCMC runtime is authorized' "$REPORT"
rg -qi 'No subsequent iteration or production/MCMC runtime is authorized' "$HANDOFF"
for job in 24887259 24887289 24887363 24887402; do
  rg -q "$job" "$REPORT" "$SUMMARY" "$HANDOFF" "$ACCOUNTING"
  rg -q "^${job}\\|[^|]*\\|COMPLETED\\|0:0\\|" "$ACCOUNTING"
  rg -q "^${job}\\.batch\\|batch\\|COMPLETED\\|0:0\\|" "$ACCOUNTING"
  rg -q "^${job}\\.extern\\|extern\\|COMPLETED\\|0:0\\|" "$ACCOUNTING"
done
test "$(wc -l < "$ACCOUNTING")" -eq 13
test "$(jq -r '.result' "$PREFLIGHT")" = pass
test "$(jq -r '.training_performed,.production_ppe2_ingestion' "$PREFLIGHT")" = $'false\nfalse'
test "$(jq -r '.result' "$FIXTURE")" = pass
test "$(jq -r '.negative_cases|length' "$FIXTURE")" -eq 22
test "$(jq -r '.result' "$EXTENSION")" = pass
test "$(jq -r '.negative_cases|length' "$EXTENSION")" -eq 12
test "$(jq -r '.scientific_scan.total_checked_values' "$EXTENSION")" -eq 4037548
test "$(jq -r '.array_parity_max_abs|length' "$EXTENSION")" -eq 20
jq -e '([.array_parity_max_abs[]]|max) == 0 and .member_chunk == 16' "$EXTENSION" >/dev/null
test "$(jq -r '.result' "$PARITY")" = pass
test "$(jq -r '.comparisons|length' "$PARITY")" -eq 45
test "$(jq -r '[.comparisons[]|.failed]|add' "$PARITY")" -eq 0
jq -e '[.comparisons[]|.max_abs]|max == 0' "$PARITY" >/dev/null
jq -e '.rtol == 0.000001 and .atol == 0.000001' "$PARITY" >/dev/null
test "$(jq -r '.result' "$PARITY_EXTENSION")" = pass
jq -e '.member_count == 16 and .member_chunk == 16 and .target_free == true and .gpp_gate_exact == true and ([.array_parity_max_abs[]]|max == 0)' "$PARITY_EXTENSION" >/dev/null
test "$(jq -r '.result' "$BENCHMARK")" = pass
test "$(jq -r '.records|length' "$BENCHMARK")" -eq 4
jq -e '.production_training == false and .release_publication == false and .peak_scratch_bytes == 2880000000 and ([.records[]|.rows]|sort == [2000000,2000000,16000000,16000000]) and all(.records[]; .max_iter == 2 and .scientific_fit == false)' "$BENCHMARK" >/dev/null
test "$(du -sb "$OUTPUT" | cut -f1)" -lt 2147483648
cmp -s "${BASE}/summaries/iter018/mcmc_compatibility_handoff.md" "$OUTPUT/handoff/mcmc_compatibility_handoff.md"
test "$(awk 'BEGIN{q=0;n=1} {for(i=1;i<=length($0);i++){c=substr($0,i,1); if(c=="\""){if(q && substr($0,i+1,1)=="\""){i++}else{q=!q}}else if(c=="," && !q){n++}}} END{print n}' <<<"$(tail -n 1 "$REGISTRY")")" -eq 14
test "$(tail -n 1 "$REGISTRY" | cut -d, -f1)" = iter018
rg -q 'validator=validate_closeout_iter018.sh' "$REGISTRY"
echo 'ITER018_FOUR_RECORD_VALIDATE_PASS records=report,summary,registry,handoff result=pass decision=generalized_hardening_validated active_jobs=0'
