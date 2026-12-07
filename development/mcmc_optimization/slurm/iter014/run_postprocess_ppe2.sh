#!/usr/bin/env bash
set -euo pipefail

readonly REPO_ROOT=/xdisk/chopinsong/tianyihu/elm-olmt-mcmc
readonly RUN_ROOT=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter014_ppe2_integration_validation
readonly PACKAGE="${RUN_ROOT}/submitted/postprocess_001"
readonly PYTHON=/home/u32/tianyihu/.local/share/mamba/envs/OLMT_puma/bin/python
readonly PLAN_SHA=c3fdf7b8cd9ee4e158b4221056a6d673d0d3a4d1e5e43ee329d18be38d12aea8
readonly WORKFLOW_SHA=5d55cbfd76aeee00d36f5e98629a2f41815c84ed324f8de41ecb3bc8b7547b10
readonly MERGE_COMMIT=7659b5f77d062a2f73e6f9c0d284547ba101d57d
readonly STORAGE_CAP=17179869184

test -n "${SLURM_JOB_ID:-}"
test -n "${SLURM_JOB_NODELIST:-}"
test "${SLURM_CPUS_PER_TASK:-}" = 4
test -x "${PYTHON}"
test "$(git -C "${REPO_ROOT}" branch --show-current)" = feature/mcmc-optimization
test "$(git -C "${REPO_ROOT}" rev-parse HEAD)" = "${MERGE_COMMIT}"
test "$(sha256sum "${REPO_ROOT}/development/mcmc_optimization/MCMC_OPTIMIZATION_PLAN.md" | cut -d' ' -f1)" = "${PLAN_SHA}"
test "$(sha256sum "${REPO_ROOT}/development/mcmc_optimization/WORKFLOW.md" | cut -d' ' -f1)" = "${WORKFLOW_SHA}"
test "$(du -sb "${RUN_ROOT}" | cut -f1)" -le "${STORAGE_CAP}"
test "$(jq -r .run_kind "${PACKAGE}/config.json")" = integration_validation_fixture
test "$(jq -r .member_chunk "${PACKAGE}/config.json")" = 16
test "$(jq -r .cpus_per_task "${PACKAGE}/config.json")" = 4
(cd "${REPO_ROOT}" && sha256sum -c "${PACKAGE}/source.sha256" >/dev/null)
(cd "${PACKAGE}" && sha256sum -c package.sha256 >/dev/null)

case "${SLURM_ARRAY_TASK_ID:-}" in
  0) site=ABBY ;;
  1) site=JERC ;;
  2) site=OSBS ;;
  3) site=SOAP ;;
  *) echo "invalid Iter014 post-processing site index" >&2; exit 2 ;;
esac
route="${RUN_ROOT}/initialization/${site}/routing.json"
first="$(jq -r '.target_ids[0]' "${route}")"
[[ "${first}" == L0 || "${first}" == L1 ]]
test "$(jq -r '.target_ids[1]' "${route}")" = W8
for task in 0 1 2 3; do
  if (( task < 2 )); then target="${first}"; else target=W8; fi
  population="$((task % 2))"
  report="${RUN_ROOT}/fixtures/${site}/${target}/population_${population}/attempt_001/fixture_report.json"
  expected="$(jq -r --arg site "${site}" --arg task "${task}" '.fixture_report_sha256[$site][$task]' "${PACKAGE}/fixture_gate.json")"
  test "$(sha256sum "${report}" | cut -d' ' -f1)" = "${expected}"
  test "$(jq -r .run_kind "${report}")" = integration_validation_fixture
  test "$(jq -r .fixture_proposals "${report}")" = 1024
done
test ! -e "${RUN_ROOT}/products/${site}"
test ! -e "${RUN_ROOT}/staging/postprocess/${site}/attempt_001"
test ! -e "${RUN_ROOT}/validation/reusable_synthetic_${site}.json"

export PYTHONPATH="${REPO_ROOT}"
export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4 NUMEXPR_NUM_THREADS=4
cd "${REPO_ROOT}"
test "$(pwd -P)" = "${REPO_ROOT}"
"${PYTHON}" "${PACKAGE}/validate_reusable_fixture.py" --config "${PACKAGE}/config.json" > "${RUN_ROOT}/validation/reusable_synthetic_${site}.json"
"${PYTHON}" "${PACKAGE}/postprocess_calibration.py" --config "${PACKAGE}/config.json" --site "${site}" --attempt 1
test "$(du -sb "${RUN_ROOT}" | cut -f1)" -le "${STORAGE_CAP}"
