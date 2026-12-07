#!/usr/bin/env bash
set -euo pipefail

readonly REPO_ROOT=/xdisk/chopinsong/tianyihu/elm-olmt-mcmc
readonly RUN_ROOT=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter014_ppe2_integration_validation
readonly PACKAGE="${RUN_ROOT}/submitted/ppe2_preflight_002"
readonly ATTEMPT=2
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
test "$(jq -r .schema "${PACKAGE}/config.json")" = mcmc-calibration-scientific-config-v2
test "$(jq -r .run_kind "${PACKAGE}/config.json")" = integration_validation_fixture
test -f "${PACKAGE}/observation_loader_config.json"
test -f "${PACKAGE}/source.sha256"
(cd "${REPO_ROOT}" && sha256sum -c "${PACKAGE}/source.sha256" >/dev/null)
(cd "${PACKAGE}" && sha256sum -c package.sha256 >/dev/null)

case "${SLURM_ARRAY_TASK_ID:-}" in
  0) site=ABBY ;;
  1) site=JERC ;;
  2) site=OSBS ;;
  3) site=SOAP ;;
  *) echo "invalid Iter014 PPE2 site array index" >&2; exit 2 ;;
esac

export PYTHONPATH="${REPO_ROOT}"
cd "${REPO_ROOT}"
test "$(pwd -P)" = "${REPO_ROOT}"
mkdir -p "${RUN_ROOT}/preflight/${site}/attempt_002"
"${PYTHON}" "${PACKAGE}/validate_observation_loading.py" \
  --config "${PACKAGE}/observation_loader_config.json" \
  --output "${RUN_ROOT}/preflight/${site}/attempt_002/observation_loader.json"

for threads in 1 2 4; do
  export OMP_NUM_THREADS="${threads}"
  export OPENBLAS_NUM_THREADS="${threads}"
  export MKL_NUM_THREADS="${threads}"
  export NUMEXPR_NUM_THREADS="${threads}"
  "${PYTHON}" "${PACKAGE}/preflight_ppe2.py" --phase probe \
    --config "${PACKAGE}/config.json" --site "${site}" --threads "${threads}" \
    --attempt "${ATTEMPT}"
done
"${PYTHON}" "${PACKAGE}/preflight_ppe2.py" --phase aggregate \
  --config "${PACKAGE}/config.json" --site "${site}" --attempt "${ATTEMPT}"
test "$(du -sb "${RUN_ROOT}" | cut -f1)" -le "${STORAGE_CAP}"
