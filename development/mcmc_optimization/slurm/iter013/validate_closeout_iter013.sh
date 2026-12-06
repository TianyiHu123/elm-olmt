#!/usr/bin/env bash
# Static four-record and published-artifact validation. No model or scheduler work.
set -euo pipefail

readonly REPO=/xdisk/chopinsong/tianyihu/elm-olmt-mcmc
readonly ROOT=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter013_ppe1_finalization_ppe2_readiness
readonly PLAN_SHA=73b4771779f0fc8e5c74123aa25c4ff061770b3825f40f9017633e9daeae59f8
readonly BASE_COMMIT=bfd0afa06dc22757a41cd5299a6fae4ed86547c5
readonly SOURCE_MANIFEST_SHA=516d29c8a5f7fe93d27085c0fad2d5dadea454d764be9b8e68b42ea32c1d8918
readonly PACKAGE_MANIFEST_SHA=33b49b443bbc9f194b31f98f987e2065af71d94db3efd1100f35ef0984396f6c

test "${1:-}" = --active-job-count
test "${2:-}" = 0
cd "${REPO}"
test "$(git branch --show-current)" = feature/mcmc-optimization
test "$(git rev-parse HEAD)" = "${BASE_COMMIT}"
git diff --check
test "$(sha256sum development/mcmc_optimization/MCMC_OPTIMIZATION_PLAN.md | cut -d' ' -f1)" = "${PLAN_SHA}"
test "$(sha256sum "${ROOT}/submitted/source.sha256" | cut -d' ' -f1)" = "${SOURCE_MANIFEST_SHA}"
test "$(sha256sum "${ROOT}/submitted/package.sha256" | cut -d' ' -f1)" = "${PACKAGE_MANIFEST_SHA}"
sha256sum -c "${ROOT}/submitted/source.sha256" >/dev/null
sha256sum -c "${ROOT}/submitted/package.sha256" >/dev/null
test "$(du -sb "${ROOT}" | cut -f1)" -le 4294967296

python - "${REPO}" "${ROOT}" <<'PY'
import csv
import hashlib
import json
import sys
from pathlib import Path

repo, root = map(Path, sys.argv[1:])
campaign = repo / 'development/mcmc_optimization'
decision = 'ppe1_products_finalized_parameter_exports_validated_and_ppe2_integration_plan_ready'
acceptance = 'pass_with_scientific_limits'
plan = '73b4771779f0fc8e5c74123aa25c4ff061770b3825f40f9017633e9daeae59f8'
jobs = ('24973930', '24973949', '24973956', '24973963', '24973977',
        '24973989', '24974011', '24974032', '24974037')

def read(path):
    return json.loads(path.read_text(encoding='utf-8'))

def sha(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()

report = (campaign / 'iterations/iter013.md').read_text(encoding='utf-8')
summary = (campaign / 'summaries/iter013/summary.md').read_text(encoding='utf-8')
cumulative = (campaign / 'ITERATION_SUMMARY.md').read_text(encoding='utf-8')
handoff = (campaign / 'handoff/CURRENT.md').read_text(encoding='utf-8')
with (campaign / 'registry.csv').open(newline='', encoding='utf-8') as stream:
    rows = list(csv.DictReader(stream))
matching = [row for row in rows if row['iteration_id'] == 'iter013']
assert len(matching) == 1, 'registry entry count'
row = matching[0]
assert row['status'] == 'completed' and row['acceptance_result'] == acceptance
assert row['decision'] == decision and row['closeout_mode'] == 'one_local_no_push_commit'
assert row['output_root'] == str(root)
assert row['summary_path'] == 'development/mcmc_optimization/summaries/iter013/summary.md'
assert 'Status `completed`; phase `closed`' in report
assert '## Final scientific and operational closeout' in report
assert '## iter013 - PPE1 scientific-product finalization' in cumulative
live = handoff.split('## Live State', 1)[1].split('## ', 1)[0]
assert 'Current status: `closed`' in live and 'Last completed iteration: `iter013`' in live
assert 'Active Slurm job: none' in live
for label, value in [('decision', decision), ('acceptance', acceptance), ('plan', plan)]:
    assert all(value in content for content in (report, summary, cumulative, handoff)), label
assert all('Terminal declaration' in content for content in (report, summary, cumulative, handoff))
assert 'SOAP' in summary and 'release_0003' in summary

staged = read(root / 'validation/staged_integrity.json')
final = read(root / 'validation/final_integrity.json')
assert staged['result'] == final['result'] == 'pass'
for gate in (staged, final):
    assert gate['figure_pairs'] == 30 and gate['figure_data_sources_verified'] == 44
    assert gate['gap_color_fixture'] == 'pass'
    assert gate['new_surrogate_evaluations'] == gate['new_proposals'] == 0
    assert set(gate['sites']) == {'ABBY', 'JERC'}
    for site, expected in [('ABBY', 'abby_c05703'), ('JERC', 'jerc_c05803')]:
        entry = gate['sites'][site]
        assert entry['balanced_winner'] == expected and entry['text_rows'] == 3
        assert entry['netcdf_round_trip'] == 'pass' and entry['unrelated_values'] == 'unchanged'
assert sha(root / 'products/ppe1_derived/release_0001/manifest.json') == 'ff8e83a9592f060fd3ed332938350b6c7d9239895bd72752d92b328710879a9a'
assert sha(root / 'products/parameter_exports/manifest.json') == '10d1ddc6efab71ca51438d03018bb24bf23e0a64173a2484c964b28c086bf3e5'
assert sha(root / 'PPE2_INTEGRATION_READINESS.md') == '7502837a3e217d5e9cd76236a16a1d7e0d42abfb4045ae8b856c725ac5580fcf'
review = read(root / 'reviews/staged_products_exports_report.json')
assert review['publication_gate'] == 'pass'
assert set(review['decisions'].values()) == {'pass', 'pass_for_iter013'}
accounting = (root / 'accounting/all_iter013_jobs_final.psv').read_text().splitlines()
assert len(accounting) == 33, 'terminal accounting row count'
seen = {line.split('|')[0].split('.')[0].split('_')[0] for line in accounting}
assert seen == set(jobs), 'terminal accounting job inventory'
for line in accounting:
    fields = line.split('|')
    assert fields[2] == 'COMPLETED' and fields[3] == '0:0', line
assert '9/10' in report and '2/3' in report
print('ITER013_FOUR_RECORD_VALIDATE_PASS jobs=9 rows=33 figures=30 exports=2')
PY
