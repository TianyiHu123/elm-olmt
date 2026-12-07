#!/usr/bin/env bash
set -euo pipefail

readonly REPO_ROOT=/xdisk/chopinsong/tianyihu/elm-olmt-mcmc
readonly RUN_ROOT=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter014_ppe2_integration_validation
readonly PACKAGE="${RUN_ROOT}/submitted/postmerge_regression_001"
readonly PYTHON=/home/u32/tianyihu/.local/share/mamba/envs/OLMT_puma/bin/python
readonly PLAN_SHA=c3fdf7b8cd9ee4e158b4221056a6d673d0d3a4d1e5e43ee329d18be38d12aea8
readonly WORKFLOW_SHA=5d55cbfd76aeee00d36f5e98629a2f41815c84ed324f8de41ecb3bc8b7547b10
readonly BASE_COMMIT=b90c28631e5dcd42a02ac8911f61d553634e7fe8
readonly SELECTED_COMMIT=502c362de12b110fb51e297d208e5cea483d3437
readonly REFERENCE_SHA=27b587a1b4d20a9fa65d77eb4ea36b1436e6ec0f17361d4858d2922e642c6aa2
readonly STORAGE_CAP=17179869184

test -n "${SLURM_JOB_ID:-}"
test -n "${SLURM_JOB_NODELIST:-}"
test "${SLURM_CPUS_PER_TASK:-}" = 4
test -x "${PYTHON}"
test "$(git -C "${REPO_ROOT}" branch --show-current)" = feature/mcmc-optimization
test "$(git -C "${REPO_ROOT}" rev-parse HEAD)" = "${BASE_COMMIT}"
test "$(git -C "${REPO_ROOT}" rev-parse MERGE_HEAD)" = "${SELECTED_COMMIT}"
test -z "$(git -C "${REPO_ROOT}" ls-files -u)"
test "$(sha256sum "${REPO_ROOT}/development/mcmc_optimization/MCMC_OPTIMIZATION_PLAN.md" | cut -d' ' -f1)" = "${PLAN_SHA}"
test "$(sha256sum "${REPO_ROOT}/development/mcmc_optimization/WORKFLOW.md" | cut -d' ' -f1)" = "${WORKFLOW_SHA}"
test "$(sha256sum "${RUN_ROOT}/preflight/ppe1_reference/attempt_003/manifest.json" | cut -d' ' -f1)" = "${REFERENCE_SHA}"
test "$(jq -r '.schema' "${PACKAGE}/config.json")" = mcmc-iter014-postmerge-ppe1-regression-v1
test "$(jq -r '.selected_source_commit' "${PACKAGE}/config.json")" = "${SELECTED_COMMIT}"
test "$(jq -r '.reference_manifest_sha256' "${PACKAGE}/config.json")" = "${REFERENCE_SHA}"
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
"${PYTHON}" "${PACKAGE}/postmerge_regression.py" --config "${PACKAGE}/config.json"
test "$(du -sb "${RUN_ROOT}" | cut -f1)" -le "${STORAGE_CAP}"
