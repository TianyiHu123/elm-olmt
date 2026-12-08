#!/usr/bin/env bash
# Static iteration-record and immutable-artifact validation; no model execution.
set -euo pipefail

readonly REPO=/xdisk/chopinsong/tianyihu/elm-olmt-mcmc
readonly ROOT=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter015_ppe2_four_site_production_calibration
readonly PLAN_SHA=c3fdf7b8cd9ee4e158b4221056a6d673d0d3a4d1e5e43ee329d18be38d12aea8
readonly WORKFLOW_SHA=5d55cbfd76aeee00d36f5e98629a2f41815c84ed324f8de41ecb3bc8b7547b10
readonly BASE_COMMIT=792ea611185d9e680625df09f63ac9c8c193d34c
readonly FINAL_SHA=454fc747ecc8d9980681e629a2d9534af12e7146ecc7c0f51386417d7998698c
readonly TERMINAL_MANIFEST_SHA=4d0e8d15abea2d8d54d2b9f8361027bc5820c766ee174e49ccb2980d8d48596f
readonly FINAL_REVIEW_SHA=0d21cab418540a62c530f0b8fe3c4ab812a7f42e9331e9581b44a8bca875bf6b
readonly POST_TERMINAL_LEDGER_SHA=8bba8372927bdd15c747e0150c91914b61ecda157f10f1f91adb0160d00af000

test "${1:-}" = --active-job-count
test "${2:-}" = 0
cd "${REPO}"
test "$(git branch --show-current)" = feature/mcmc-optimization
test "$(git rev-parse HEAD)" = "${BASE_COMMIT}"
git diff --check
test "$(sha256sum development/mcmc_optimization/MCMC_OPTIMIZATION_PLAN.md | cut -d' ' -f1)" = "${PLAN_SHA}"
test "$(sha256sum development/mcmc_optimization/WORKFLOW.md | cut -d' ' -f1)" = "${WORKFLOW_SHA}"
test "$(sha256sum "${ROOT}/validation/final_integrity/final_integrity.json" | cut -d' ' -f1)" = "${FINAL_SHA}"
test "$(sha256sum "${ROOT}/accounting/all_iter015_terminal_files.sha256" | cut -d' ' -f1)" = "${TERMINAL_MANIFEST_SHA}"
test "$(sha256sum "${ROOT}/reviews/final_integrity_result_review.json" | cut -d' ' -f1)" = "${FINAL_REVIEW_SHA}"
test "$(sha256sum "${ROOT}/accounting/execution_budget_ledger.json" | cut -d' ' -f1)" = "${POST_TERMINAL_LEDGER_SHA}"
(cd "${ROOT}" && sha256sum -c accounting/all_iter015_terminal_files.sha256 >/dev/null)
test "$(du -sb "${ROOT}" | cut -f1)" -le 68719476736

python - "${REPO}" "${ROOT}" <<'PY'
import csv
import json
import sys
from pathlib import Path

repo, root = map(Path, sys.argv[1:])
campaign = repo / 'development/mcmc_optimization'
decision = 'ppe2_four_site_production_calibration_candidates_released'
acceptance = 'pass_with_scientific_limits'
plan = 'c3fdf7b8cd9ee4e158b4221056a6d673d0d3a4d1e5e43ee329d18be38d12aea8'
config_sha = '8352205e9ce983c7c2738af8199e8da7dc249a22f2e9d44c3f4028826cc8176e'
closed = '2026-12-07T20:33:45-07:00'
work_type = 'implementation | initialization | production sampling | scientific assessment | parameter export'

def content(path):
    return path.read_text(encoding='utf-8')

report = content(campaign / 'iterations/iter015.md')
summary = content(campaign / 'summaries/iter015/summary.md')
cumulative = content(campaign / 'ITERATION_SUMMARY.md')
handoff = content(campaign / 'handoff/CURRENT.md')
with (campaign / 'registry.csv').open(newline='', encoding='utf-8') as stream:
    registry = list(csv.DictReader(stream))
matching = [row for row in registry if row['iteration_id'] == 'iter015']
assert len(matching) == 1, 'exactly one Iter015 registry row'
row = matching[0]
assert row['closed_at'] == closed and row['status'] == 'completed'
assert row['work_type'] == work_type and row['acceptance_result'] == acceptance
assert row['decision'] == decision and row['closeout_mode'] == 'one_local_no_push_commit'
assert row['summary_path'] == 'development/mcmc_optimization/summaries/iter015/summary.md'
assert row['output_root'] == str(root)
assert 'expected_parent=792ea611185d9e680625df09f63ac9c8c193d34c' in row['closeout_identity']
assert 'validator=validate_closeout_iter015.sh' in row['closeout_identity']
assert config_sha in row['upstream_dependencies'] and plan in row['upstream_dependencies']
assert '13_submissions_255_terminal_rows' in row['notes']
assert 'no_next_iteration_authorized' in row['notes']
assert '48 M3 chains' in row['bounded_scope']

live = handoff.split('## Live State', 1)[1].split('## ', 1)[0]
assert 'Current status: `closed`; last completed iteration: `iter015`' in live
assert 'Active Slurm job: none' in live
for name, text in [('report', report), ('summary', summary),
                   ('cumulative', cumulative), ('handoff', live)]:
    assert decision in text and acceptance in text and plan in text, name
    assert closed in text, f'{name} closed timestamp'
    assert '6,291,456' in text and '48,189' in text, f'{name} budget'
assert 'Status: `completed`; phase: `closed`' in report
assert 'Status `completed`; phase `closed`' in summary
assert '## iter015 - four-site PPE2 production calibration candidates released' in cumulative
assert work_type in report and work_type in summary and work_type in cumulative
assert 'No ELM simulation' in summary
assert 'no ELM' in report.lower() or 'ELM simulations 0' in report
assert 'No converged posterior' in live

final = json.loads(content(root / 'validation/final_integrity/final_integrity.json'))
assert final['result'] == 'pass' and final['scientific_configuration_sha256'] == config_sha
assert final['fresh_initialization_evaluations'] == 16384
assert final['fixture_startup_evaluations'] == 1024
assert final['production_startup_evaluations_conservative'] == 3072
assert final['postprocessing_evaluations'] == 25097
assert final['cross_site_evaluations'] == 36
assert final['nonproposal_evaluations_total'] == 46933
assert final['nonproposal_evaluations_all_attempts'] == 48189
assert final['fixture_proposals_all_attempts'] == 8192
assert final['production_proposals_all_attempts'] == 6291456
assert final['submission_count'] == 13 and final['shared_retry_submission_count'] == 6
assert final['figure_groups'] == [f'F{number:02d}' for number in range(1, 12)]
assert set(final['export_sites']) == {'ABBY', 'JERC', 'OSBS', 'SOAP'}
assert final['external_root_apparent_size_bytes'] <= 68719476736
assert final['execution_budget_ledger_sha256'] == '1cde34cec280c2a50a7d2363e5d3d3598c70170de1a6f182b3bbe22300fca5d7'

budget = json.loads(content(root / 'accounting/execution_budget_ledger.json'))
assert len(budget['submissions']) == 13
assert all(item['status'].startswith('terminal_') for item in budget['submissions'])
assert budget['nonproposal_evaluations_total'] == 48189
assert budget['fixture_proposals_total'] == 8192
assert budget['production_proposals_total'] == 6291456
assert budget['production_leaf_repeats'] == 0 and budget['new_ELM_simulations'] == 0
assert budget['submissions'][-1]['job_id'] == '24992946'
assert budget['submissions'][-1]['final_integrity_report_sha256'] == '454fc747ecc8d9980681e629a2d9534af12e7146ecc7c0f51386417d7998698c'

terminal_files = sorted((root / 'accounting').glob('*_terminal.psv'))
assert len(terminal_files) == 13
states = {}
rows = 0
for path in terminal_files:
    for line in content(path).splitlines():
        values = line.split('|')
        state = values[3]
        states[state] = states.get(state, 0) + 1
        rows += 1
assert rows == 255 and states == {'COMPLETED': 223, 'FAILED': 32}, states

plot = json.loads(content(root / 'synthesis/attempt_001/figures/plotting_manifest.json'))
figures = sum(len(items) for items in plot['figures'].values())
assert figures == 60 and set(plot['figures']) == set(final['figure_groups'])
for site in final['export_sites']:
    exported = root / 'exports/attempt_001' / site
    validation = json.loads(content(exported / 'validation.json'))
    manifest = json.loads(content(exported / 'export_manifest.json'))
    selection = json.loads(content(root / 'products' / site / 'selection.json'))
    assert validation['result'] == 'pass' and validation['physical_round_trip'] is True
    assert validation['unrelated_variables_and_elements_unchanged'] is True
    assert manifest['row_mapping'][0]['candidate_id'] == selection['site_balanced_winner']
    assert len(manifest['row_mapping']) == 3 and len({item['candidate_id'] for item in manifest['row_mapping']}) == 3
    assert (exported / 'clm_params_opt.nc').is_file()

review = json.loads(content(root / 'reviews/final_integrity_result_review.json'))
assert review['result'] == acceptance and review['terminal_jobs'] == 13
assert review['final_batch_memory_headroom_kib'] == 2200
assert review['post_terminal_budget_ledger_sha256'] == '8bba8372927bdd15c747e0150c91914b61ecda157f10f1f91adb0160d00af000'
print('ITER015_FOUR_RECORD_VALIDATE_PASS jobs=13 rows=255 figures=60 exports=4')
PY
