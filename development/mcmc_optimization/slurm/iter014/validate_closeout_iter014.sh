#!/usr/bin/env bash
# Static four-record and immutable-artifact validation; no model execution.
set -euo pipefail

readonly REPO=/xdisk/chopinsong/tianyihu/elm-olmt-mcmc
readonly ROOT=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter014_ppe2_integration_validation
readonly RELEASE=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/observation_products/release_0003
readonly PLAN_SHA=c3fdf7b8cd9ee4e158b4221056a6d673d0d3a4d1e5e43ee329d18be38d12aea8
readonly WORKFLOW_SHA=5d55cbfd76aeee00d36f5e98629a2f41815c84ed324f8de41ecb3bc8b7547b10
readonly BASE_COMMIT=7659b5f77d062a2f73e6f9c0d284547ba101d57d
readonly FINAL_SHA=95643bb783b1a6c8732ea262be07cc0de0289c41c99925a18d367af407f3c274
readonly ACCOUNTING_MANIFEST_SHA=5cbf5d8338887835e750fe98b51ed772840df0538c1bb1289d25a0fe0913029d

test "${1:-}" = --active-job-count
test "${2:-}" = 0
cd "${REPO}"
test "$(git branch --show-current)" = feature/mcmc-optimization
test "$(git rev-parse HEAD)" = "${BASE_COMMIT}"
git diff --check
test "$(sha256sum development/mcmc_optimization/MCMC_OPTIMIZATION_PLAN.md | cut -d' ' -f1)" = "${PLAN_SHA}"
test "$(sha256sum development/mcmc_optimization/WORKFLOW.md | cut -d' ' -f1)" = "${WORKFLOW_SHA}"
test "$(sha256sum "${ROOT}/validation/final_integrity.json" | cut -d' ' -f1)" = "${FINAL_SHA}"
test "$(sha256sum "${ROOT}/accounting/all_iter014_terminal_files.sha256" | cut -d' ' -f1)" = "${ACCOUNTING_MANIFEST_SHA}"
sha256sum -c "${ROOT}/accounting/all_iter014_terminal_files.sha256" >/dev/null
test "$(jq -r .result "${ROOT}/reviews/final_integrity_001_result_review.json")" = pass
test "$(du -sb "${ROOT}" "${RELEASE}" | awk '{total += $1} END {print total}')" -le 17179869184
test "$(du -sb "${RELEASE}" | cut -f1)" -le 268435456

python - "${REPO}" "${ROOT}" <<'PY'
import csv
import hashlib
import json
import sys
from pathlib import Path

repo, root = map(Path, sys.argv[1:])
campaign = repo / 'development/mcmc_optimization'
decision = 'ppe2_four_site_calibration_framework_integrated_and_validated'
acceptance = 'pass_with_scientific_limits'
plan = 'c3fdf7b8cd9ee4e158b4221056a6d673d0d3a4d1e5e43ee329d18be38d12aea8'
observation = '599b3151e07e8904d3dcdeed698be559186011d97d005772b2f7e5f979474f60'
closed = '2026-12-06T21:55:03-07:00'
work_type = 'implementation | branch integration | observation release | numerical validation | benchmark'

def text(path):
    return path.read_text(encoding='utf-8')

def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()

report = text(campaign / 'iterations/iter014.md')
summary = text(campaign / 'summaries/iter014/summary.md')
cumulative = text(campaign / 'ITERATION_SUMMARY.md')
handoff = text(campaign / 'handoff/CURRENT.md')
detail = text(campaign / 'summaries/iter014/PPE2_INTEGRATION_VALIDATION.md')
with (campaign / 'registry.csv').open(newline='', encoding='utf-8') as stream:
    registry = list(csv.DictReader(stream))
matching = [row for row in registry if row['iteration_id'] == 'iter014']
assert len(matching) == 1, 'exactly one Iter014 registry row'
row = matching[0]
assert row['closed_at'] == closed and row['status'] == 'completed'
assert row['work_type'] == work_type and row['acceptance_result'] == acceptance
assert row['decision'] == decision and row['closeout_mode'] == 'one_local_no_push_commit'
assert row['summary_path'] == 'development/mcmc_optimization/summaries/iter014/summary.md'
assert row['output_root'] == str(root)
assert 'expected_parent=7659b5f77d062a2f73e6f9c0d284547ba101d57d' in row['closeout_identity']
assert 'validator=validate_closeout_iter014.sh' in row['closeout_identity']
assert 'production MCMC' in row['bounded_scope']
assert plan in row['upstream_dependencies'] and observation in row['upstream_dependencies']
assert '19_submissions_129_terminal_rows' in row['notes']
assert 'next_PPE2_production_planning_only' in row['notes']

assert 'status `completed`; phase `closed`' in report
assert 'Status `completed`; phase `closed`' in summary
assert 'Current status: `closed`; last completed iteration: `iter014`' in handoff
live = handoff.split('## Live State', 1)[1].split('## ', 1)[0]
assert 'Active Slurm job: none' in live
proposal_marker = '### Next planning-only proposal — Iter015'
assert proposal_marker in report and proposal_marker in handoff
report_proposal = proposal_marker + report.split(proposal_marker, 1)[1].strip()
handoff_proposal = proposal_marker + handoff.split(proposal_marker, 1)[1].split('- Planned final read-only integrity job', 1)[0].strip()
assert report_proposal == handoff_proposal, 'handoff must copy complete next proposal unchanged'
for required in ('6,291,456', '12,582,912', '60,000', '32 GiB',
                 'five-minute', 'fresh user', 'Iter023', 'release_0003'):
    assert required in report_proposal, f'next proposal missing {required}'
assert '## Final scientific and operational closeout' in report
assert '## iter014 - PPE2 four-site framework integration and validation' in cumulative
for name, content in [('report', report), ('summary', summary),
                      ('cumulative', cumulative), ('handoff', handoff), ('detail', detail)]:
    assert decision in content and acceptance in content and plan in content, name
    assert observation in content, f'{name} observation identity'
    assert '13,524' in content and '16,384' in content, f'{name} scientific work'
    assert 'Next planning-only proposal' in content or 'next milestone' in content, f'{name} next direction'
for name, content in [('report', report), ('summary', summary),
                      ('cumulative', cumulative), ('handoff', handoff)]:
    assert closed in content, f'{name} closed time'
assert work_type in report and work_type in summary
assert 'four-site' in row['objective'].lower() and 'four-site' in summary.lower()
assert 'No production iteration is initialized' in detail
assert 'No push' in report and 'No push' in summary

final = json.loads(text(root / 'validation/final_integrity.json'))
assert final['result'] == 'pass' and final['run_kind'] == 'integration_validation_fixture'
assert final['release']['observation_release_files'] == 23
assert final['release']['direct_historical_copies'] == 8
assert final['release']['soap_gpp_daily'] == 252
assert final['inference']['ppe1_regression_sites'] == 2
assert final['inference']['accepted_ppe2_preflight_sites'] == 4
assert final['inference']['initialization_sobol_vectors'] == 4096
assert final['products']['m3_fixture_proposals'] == 16384
assert final['products']['postprocess_unique_evaluations'] == 2344
assert final['products']['cross_site_evaluations'] == 36
assert final['products']['figure_pairs'] == 60
assert final['products']['fixture_export_sites'] == 4
assert final['accounting']['completed_nonproposal_evaluations'] == 13524
assert final['accounting']['pre_final_submissions'] == 18

accounting = sorted((root / 'accounting').glob('*_terminal.psv'))
assert len(accounting) == 19, '19 terminal submission files'
terminal = {'COMPLETED', 'FAILED', 'CANCELLED', 'TIMEOUT', 'OUT_OF_MEMORY', 'NODE_FAIL', 'PREEMPTED'}
states = {}
rows = 0
for path in accounting:
    for line in text(path).splitlines():
        values = line.split('|')
        if values[0] in {'JobID', 'JobIDRaw'}:
            continue
        found = [value for value in values if value in terminal]
        assert len(found) == 1, (path, line)
        states[found[0]] = states.get(found[0], 0) + 1
        rows += 1
assert rows == 129 and states == {'COMPLETED': 105, 'FAILED': 24}, states
assert sha(root / 'validation/final_integrity.json') == '95643bb783b1a6c8732ea262be07cc0de0289c41c99925a18d367af407f3c274'
assert sha(root / 'reviews/final_integrity_001_result_review.json') == '376609b40d0a9b0b8aaa418474d48198206974ff773af2fecdbb8dfde87696c4'
assert 'No production MCMC' in detail or 'no PPE2 production MCMC' in detail
print('ITER014_FOUR_RECORD_VALIDATE_PASS jobs=19 rows=129 figures=60 exports=4')
PY
