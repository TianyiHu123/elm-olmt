#!/usr/bin/env bash
set -euo pipefail

readonly REPO_ROOT=/xdisk/chopinsong/tianyihu/elm-olmt-mcmc
readonly RUN_ROOT=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter014_ppe2_integration_validation
readonly PACKAGE="${RUN_ROOT}/submitted/m3_fixture_001"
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
  *) echo "invalid Iter014 M3 fixture site index" >&2; exit 2 ;;
esac
init="${RUN_ROOT}/initialization/${site}/initialization.json"
test "$(jq -r .run_kind "${init}")" = integration_validation_fixture
test "$(jq -r .sobol_count "${init}")" = 1024
test "$(jq -r '.populations | length' "${init}")" = 2
expected="$(jq -r --arg site "${site}" '.initialization_sha256[$site]' "${PACKAGE}/initialization_gate.json")"
test "$(sha256sum "${init}" | cut -d' ' -f1)" = "${expected}"
route="${RUN_ROOT}/initialization/${site}/routing.json"
test "$(jq -r '.target_ids | length' "${route}")" = 2
test "$(jq -r '.target_ids[1]' "${route}")" = W8
test "$(jq -r .routing_sha256 "${init}")" = "$(sha256sum "${route}" | cut -d' ' -f1)"
test ! -e "${RUN_ROOT}/fixtures/${site}"

export PYTHONPATH="${REPO_ROOT}"
export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4 NUMEXPR_NUM_THREADS=4
cd "${REPO_ROOT}"
test "$(pwd -P)" = "${REPO_ROOT}"
for task in 0 1 2 3; do
  "${PYTHON}" "${PACKAGE}/sample_calibration.py" \
    --config "${PACKAGE}/config.json" --site "${site}" --task "${task}" \
    --threads 4 --attempt 1 --source-manifest "${PACKAGE}/source.sha256"
done
test "$(du -sb "${RUN_ROOT}" | cut -f1)" -le "${STORAGE_CAP}"
