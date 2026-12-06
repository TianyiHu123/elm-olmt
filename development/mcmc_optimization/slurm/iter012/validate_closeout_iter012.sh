#!/usr/bin/env bash
# Read-only scientific-artifact and four-record closeout validation.
set -euo pipefail

readonly REPO=/xdisk/chopinsong/tianyihu/elm-olmt-mcmc
readonly ROOT=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter012_reusable_pipeline_production
readonly PLAN_HASH=73b4771779f0fc8e5c74123aa25c4ff061770b3825f40f9017633e9daeae59f8
readonly SOURCE_HASH=d1d3a4a3c99844474714e859854cf3045a0f8db57ff3fb5945acfdbf8ab28795
readonly PACKAGE_HASH=90f9d1ef5e2ac706542e800ce2b766d3d4a261450daf6c54100f8a442edbb1de
readonly OUTPUT_HASH=f588784207defaf7e8c207caef8b8015c89d22b16e1a8a5de0e0b60b787435b9

test "${1:-}" = --active-job-count
test "${2:-}" = 0
cd "${REPO}"
test "$(git branch --show-current)" = feature/mcmc-optimization
test "$(git rev-parse HEAD)" = 9f506e49d197315c1ca5ff25e8f7fc45b161c80b
git diff --check
test "$(sha256sum development/mcmc_optimization/MCMC_OPTIMIZATION_PLAN.md | cut -d' ' -f1)" = "${PLAN_HASH}"
test "$(sha256sum "${ROOT}/submitted/source.sha256" | cut -d' ' -f1)" = "${SOURCE_HASH}"
test "$(sha256sum "${ROOT}/submitted/package.sha256" | cut -d' ' -f1)" = "${PACKAGE_HASH}"
sha256sum -c "${ROOT}/submitted/source.sha256" >/dev/null
sha256sum -c "${ROOT}/submitted/package.sha256" >/dev/null
test "$(sha256sum "${ROOT}/validation/figure_correction_outputs.sha256" | cut -d' ' -f1)" = "${OUTPUT_HASH}"
sha256sum -c "${ROOT}/validation/figure_correction_outputs.sha256" >/dev/null
test "$(du -sb "${ROOT}" | cut -f1)" -lt 68719476736

python - "${REPO}" "${ROOT}" <<'PY'
import csv
import hashlib
import json
import sys
from pathlib import Path

repo, root = map(Path, sys.argv[1:])
campaign = repo / 'development/mcmc_optimization'
plan = '73b4771779f0fc8e5c74123aa25c4ff061770b3825f40f9017633e9daeae59f8'
decision = 'reusable_pipeline_and_two_site_calibration_candidates_released'
acceptance = 'pass_with_scientific_limits'

def read(path):
    return json.loads(path.read_text())

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

report = (campaign / 'iterations/iter012.md').read_text()
summary = (campaign / 'summaries/iter012/summary.md').read_text()
cumulative = (campaign / 'ITERATION_SUMMARY.md').read_text()
handoff = (campaign / 'handoff/CURRENT.md').read_text()
with (campaign / 'registry.csv').open(newline='') as stream:
    rows = list(csv.DictReader(stream))
assert len([row for row in rows if row['iteration_id'] == 'iter012']) == 1
row = next(row for row in rows if row['iteration_id'] == 'iter012')
assert row['status'] == 'completed' and row['acceptance_result'] == acceptance
assert row['decision'] == decision and row['closeout_mode'] == 'one_local_no_push_commit'
assert row['output_root'] == str(root)
assert row['summary_path'] == 'development/mcmc_optimization/summaries/iter012/summary.md'
assert '- Status: `completed`; phase: `closed`;' in report
assert '## Final scientific and operational closeout' in report
assert '## iter012 - reusable calibration pipeline' in cumulative
assert '- Current status: `closed`.' in handoff.split('## Live State', 1)[1].split('## ', 1)[0]
assert 'Last completed iteration: `iter012`' in handoff.split('## Live State', 1)[1].split('## ', 1)[0]
for label, value in [('decision', decision), ('acceptance', acceptance), ('plan', plan)]:
    assert all(value in content for content in (report, summary, cumulative, handoff)), label
assert 'Terminal declaration' in report and 'Terminal declaration' in cumulative
assert 'No next iteration' in summary or 'no next iteration' in summary

gate = read(root / 'validation/figure_correction_pass.json')
assert gate['result'] == 'pass' and gate['job_id'] == '24972304'
assert gate['source_manifest_sha256'] == 'd1d3a4a3c99844474714e859854cf3045a0f8db57ff3fb5945acfdbf8ab28795'
assert gate['package_manifest_sha256'] == '90f9d1ef5e2ac706542e800ce2b766d3d4a261450daf6c54100f8a442edbb1de'
assert gate['output_manifest_sha256'] == 'f588784207defaf7e8c207caef8b8015c89d22b16e1a8a5de0e0b60b787435b9'
figures = read(root / 'figures/plotting_manifest.json')['figures']
assert set(figures) == {f'F{i:02d}' for i in range(1, 12)}
assert sum(map(len, figures.values())) == 32
for group in figures.values():
    for item in group:
        assert sha(Path(item['png'])) == item['png_sha256']
        assert sha(Path(item['svg'])) == item['svg_sha256']
assert 'centered within target' in (root / 'summary.md').read_text().lower() or 'within-target centering' in (root / 'summary.md').read_text().lower()
correction = read(root / 'cross_site/f11_correction_report.json')
assert correction['new_surrogate_evaluations'] == correction['new_sampler_proposals'] == 0
assert correction['plotting_manifest_sha256'] == sha(root / 'figures/plotting_manifest.json')
assert correction['summary_sha256'] == sha(root / 'summary.md')
assert correction['synthesis_report_sha256'] == sha(root / 'cross_site/synthesis_report.json')
assert read(root / 'cross_site/transferability.json')['evaluations'] == 6
for site, unique in [('ABBY', 6304), ('JERC', 6120)]:
    product = read(root / 'products' / site / 'postprocessing_report.json')
    assert product['unique_candidates'] == unique and not product['family_partition_eligible']
    baseline = read(root / 'cross_site/site_supplements' / site / 'sobol_comparison.json')
    assert baseline['sobol_count'] == 2048 and baseline['explored_count'] == unique
    outliers = read(root / 'cross_site/site_supplements' / site / 'descriptive_outliers.json')
    assert set(item['k'] for item in outliers['groups']) == set(range(2, 7))
    site_gate = read(root / f'validation/postprocess_{site}_pass.json')
    manifest = root / f'validation/postprocess_{site}_outputs.sha256'
    assert site_gate['result'] == 'pass' and site_gate['output_manifest_sha256'] == sha(manifest)
    for task in range(12):
        key = f'production_{site}_{task}_attempt_1'
        run_gate = read(root / f'validation/{key}_pass.json')
        assert run_gate['result'] == 'pass'
        assert run_gate['output_manifest_sha256'] == sha(root / f'validation/{key}_outputs.sha256')

archive = root / 'failed_attempts/synthesis_f11_original_completed_output'
assert sha(archive / 'synthesis_outputs.sha256') == '65c69ea9823b4b574ead5cbfdc9c721ca92005ab0f22dbf2e9447486959d6ce6'
archived = (archive / 'synthesis_outputs.sha256').read_text().splitlines()
assert len(archived) == 73
for line in archived:
    digest, path = line.split('  ', 1)
    relative = Path(path).relative_to(root)
    actual = archive / ('selected_parameter_vectors.json' if str(relative) == 'products/selected_parameter_vectors.json' else str(relative))
    assert sha(actual) == digest
assert sha(archive / 'mcmc_calibration_figures_before_correction.py') == '2d8a24cb9c01cf69d52d470196eef0b62ab031d614a184883a59361b5b395f1c'
assert read(root / 'reviews/final_result_review.json')['verdict'] == 'pass_with_limits'

lines = (root / 'accounting/all_iter012_jobs_final_v2.tsv').read_text().splitlines()
assert len(lines) == 111
assert sha(root / 'accounting/all_iter012_jobs_final_v2.tsv') == '28938efcd8608108861aa3d068e77e64e86d77d92ff65cec905ad40d4c691b03'
parents, states = set(), []
for line in lines:
    fields = line.split('|')
    assert len(fields) == 9
    job, state, exit_code = fields[0], fields[2], fields[3]
    parents.add(job.split('.')[0].split('_')[0])
    states.append(state)
    if state == 'FAILED':
        assert job.split('.')[0] in {'24969038', '24969041', '24969243'} and exit_code == '1:0'
    else:
        assert state == 'COMPLETED' and exit_code == '0:0'
assert len(parents) == 15 and states.count('FAILED') == 6
print('ITER012_FOUR_RECORD_VALIDATE_PASS jobs=15 rows=111 candidates=12424 figures=32')
PY
