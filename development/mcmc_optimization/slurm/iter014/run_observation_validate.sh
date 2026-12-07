#!/usr/bin/env bash
set -euo pipefail

readonly REPO_ROOT=/xdisk/chopinsong/tianyihu/elm-olmt-mcmc
readonly RUN_ROOT=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter014_ppe2_integration_validation
readonly PACKAGE="${RUN_ROOT}/submitted/observation_validate_001"
readonly STAGE="${RUN_ROOT}/staging/release_0003"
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
test "$(jq -r '.schema' "${PACKAGE}/config.json")" = mcmc-iter014-observation-preparation-config-v1
test -f "${STAGE}/diagnostics/observation_preparation.json"
test -f "${STAGE}/diagnostics/uncertainty_depth.json"
test "$(jq -r '.result' "${STAGE}/diagnostics/observation_preparation.json")" = pass
test "$(jq -r '.result' "${STAGE}/diagnostics/uncertainty_depth.json")" = pass
test ! -e "${STAGE}/catalog.json"
test ! -e "${STAGE}/release_manifest.json"
test ! -e /xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/observation_products/release_0003
test "$(du -sb "${RUN_ROOT}" | cut -f1)" -le "${STORAGE_CAP}"
(cd "${REPO_ROOT}" && sha256sum -c "${PACKAGE}/source.sha256" >/dev/null)
(cd "${PACKAGE}" && sha256sum -c package.sha256 >/dev/null)

export PYTHONPATH="${REPO_ROOT}"
export OMP_NUM_THREADS=4
export OPENBLAS_NUM_THREADS=4
export MKL_NUM_THREADS=4
export NUMEXPR_NUM_THREADS=4
cd "${REPO_ROOT}"
test "$(pwd -P)" = "${REPO_ROOT}"
"${PYTHON}" "${PACKAGE}/validate_observation_stage.py" --config "${PACKAGE}/config.json"
test "$(du -sb "${RUN_ROOT}" | cut -f1)" -le "${STORAGE_CAP}"
