#!/usr/bin/env bash
set -euo pipefail

readonly REPO_ROOT=/xdisk/chopinsong/tianyihu/elm-olmt-mcmc
readonly RUN_ROOT=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter014_ppe2_integration_validation
readonly PACKAGE="${RUN_ROOT}/submitted/observation_publish_001"
readonly STAGE="${RUN_ROOT}/staging/release_0003"
readonly RELEASE=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/observation_products/release_0003
readonly REVIEW="${PACKAGE}/stage_review.json"
readonly PYTHON=/home/u32/tianyihu/.local/share/mamba/envs/OLMT_puma/bin/python
readonly PLAN_SHA=c3fdf7b8cd9ee4e158b4221056a6d673d0d3a4d1e5e43ee329d18be38d12aea8
readonly WORKFLOW_SHA=5d55cbfd76aeee00d36f5e98629a2f41815c84ed324f8de41ecb3bc8b7547b10
readonly MERGE_COMMIT=7659b5f77d062a2f73e6f9c0d284547ba101d57d
readonly MANIFEST_SHA=599b3151e07e8904d3dcdeed698be559186011d97d005772b2f7e5f979474f60
readonly REVIEW_SHA=f7447439d6cc51f534d329d92012149a5b25950aa334afa86353b3f1ae73fa17
readonly STORAGE_CAP=17179869184
readonly RELEASE_CAP=268435456

test -n "${SLURM_JOB_ID:-}"
test -n "${SLURM_JOB_NODELIST:-}"
test "${SLURM_CPUS_PER_TASK:-}" = 2
test -x "${PYTHON}"
test "$(git -C "${REPO_ROOT}" branch --show-current)" = feature/mcmc-optimization
test "$(git -C "${REPO_ROOT}" rev-parse HEAD)" = "${MERGE_COMMIT}"
test "$(sha256sum "${REPO_ROOT}/development/mcmc_optimization/MCMC_OPTIMIZATION_PLAN.md" | cut -d' ' -f1)" = "${PLAN_SHA}"
test "$(sha256sum "${REPO_ROOT}/development/mcmc_optimization/WORKFLOW.md" | cut -d' ' -f1)" = "${WORKFLOW_SHA}"
test "$(jq -r '.schema' "${PACKAGE}/config.json")" = mcmc-iter014-observation-preparation-config-v1
test -f "${STAGE}/validation_report.json"
test "$(jq -r '.result' "${STAGE}/validation_report.json")" = pass
test "$(sha256sum "${STAGE}/release_manifest.json" | cut -d' ' -f1)" = "${MANIFEST_SHA}"
test "$(sha256sum "${REVIEW}" | cut -d' ' -f1)" = "${REVIEW_SHA}"
test "$(jq -r '.outcome' "${REVIEW}")" = pass
test "$(jq -r '.manifest_sha256' "${REVIEW}")" = "${MANIFEST_SHA}"
test ! -e "${STAGE}/catalog.json"
test ! -e "${RELEASE}"
test "$(du -sb "${STAGE}" | cut -f1)" -le "${RELEASE_CAP}"
test "$(du -sb "${RUN_ROOT}" | cut -f1)" -le "${STORAGE_CAP}"
(cd "${REPO_ROOT}" && sha256sum -c "${PACKAGE}/source.sha256" >/dev/null)
(cd "${PACKAGE}" && sha256sum -c package.sha256 >/dev/null)

export PYTHONPATH="${REPO_ROOT}"
export OMP_NUM_THREADS=2
export OPENBLAS_NUM_THREADS=2
export MKL_NUM_THREADS=2
export NUMEXPR_NUM_THREADS=2
cd "${REPO_ROOT}"
test "$(pwd -P)" = "${REPO_ROOT}"
"${PYTHON}" "${PACKAGE}/publish_observation_release.py" \
  --config "${PACKAGE}/config.json" \
  --review "${REVIEW}" \
  --expected-manifest-sha256 "${MANIFEST_SHA}"
test "$(du -sb "${RELEASE}" | cut -f1)" -le "${RELEASE_CAP}"
test "$(($(du -sb "${RUN_ROOT}" | cut -f1) + $(du -sb "${RELEASE}" | cut -f1)))" -le "${STORAGE_CAP}"
