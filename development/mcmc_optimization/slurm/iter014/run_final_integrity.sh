#!/usr/bin/env bash
set -euo pipefail

readonly REPO_ROOT=/xdisk/chopinsong/tianyihu/elm-olmt-mcmc
readonly RUN_ROOT=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter014_ppe2_integration_validation
readonly PACKAGE="${RUN_ROOT}/submitted/final_integrity_001"
readonly PYTHON=/home/u32/tianyihu/.local/share/mamba/envs/OLMT_puma/bin/python
readonly PLAN_SHA=c3fdf7b8cd9ee4e158b4221056a6d673d0d3a4d1e5e43ee329d18be38d12aea8
readonly WORKFLOW_SHA=5d55cbfd76aeee00d36f5e98629a2f41815c84ed324f8de41ecb3bc8b7547b10
readonly MERGE_COMMIT=7659b5f77d062a2f73e6f9c0d284547ba101d57d

test -n "${SLURM_JOB_ID:-}"
test -n "${SLURM_JOB_NODELIST:-}"
test "${SLURM_CPUS_PER_TASK:-}" = 4
test -x "${PYTHON}"
test "$(git -C "${REPO_ROOT}" branch --show-current)" = feature/mcmc-optimization
test "$(git -C "${REPO_ROOT}" rev-parse HEAD)" = "${MERGE_COMMIT}"
test "$(sha256sum "${REPO_ROOT}/development/mcmc_optimization/MCMC_OPTIMIZATION_PLAN.md" | cut -d' ' -f1)" = "${PLAN_SHA}"
test "$(sha256sum "${REPO_ROOT}/development/mcmc_optimization/WORKFLOW.md" | cut -d' ' -f1)" = "${WORKFLOW_SHA}"
test "$(jq -r .run_kind "${PACKAGE}/config.json")" = integration_validation_fixture
test "$(jq -r .member_chunk "${PACKAGE}/config.json")" = 16
test "$(jq -r .cpus_per_task "${PACKAGE}/config.json")" = 4
(cd "${REPO_ROOT}" && sha256sum -c "${PACKAGE}/source.sha256" >/dev/null)
(cd "${PACKAGE}" && sha256sum -c package.sha256 >/dev/null)
test ! -e "${RUN_ROOT}/validation/final_integrity.json"
for name in synthesis_complete export_complete; do
  path="$(jq -r --arg name "${name}" '.bound_outputs[$name].path' "${PACKAGE}/synthesis_gate.json")"
  expected="$(jq -r --arg name "${name}" '.bound_outputs[$name].sha256' "${PACKAGE}/synthesis_gate.json")"
  test "$(sha256sum "${path}" | cut -d' ' -f1)" = "${expected}"
done
test "$(jq -r .result "${RUN_ROOT}/reviews/synthesis_001_result_review.json")" = pass
test "$(find "${RUN_ROOT}/accounting" -maxdepth 1 -name '*_terminal.psv' -type f | wc -l)" -eq 18

export PYTHONPATH="${REPO_ROOT}"
export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4 NUMEXPR_NUM_THREADS=4
cd "${REPO_ROOT}"
test "$(pwd -P)" = "${REPO_ROOT}"
"${PYTHON}" "${PACKAGE}/validate_final_iter014.py" --config "${PACKAGE}/config.json" --package "${PACKAGE}"
test "$(jq -r .result "${RUN_ROOT}/validation/final_integrity.json")" = pass
test "$(du -sb "${RUN_ROOT}" | cut -f1)" -le 17179869184
