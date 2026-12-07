#!/usr/bin/env bash
set -euo pipefail

readonly REPO_ROOT=/xdisk/chopinsong/tianyihu/elm-olmt-mcmc
readonly RUN_ROOT=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter014_ppe2_integration_validation
readonly PACKAGE="${RUN_ROOT}/submitted/ppe2_chunk_score_impact_001"
readonly REVIEW="${RUN_ROOT}/reviews/ppe2_preflight_diagnostic_result_review.json"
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
test "$(sha256sum "${REVIEW}" | cut -d' ' -f1)" = 7e59b28c140a996268867a84b4c49b10bc60cef1c9436fc7bd865656b3e87d4b
test "$(jq -r .scientific_gate "${REVIEW}")" = blocked_chunk_invariance
test "$(du -sb "${RUN_ROOT}" | cut -f1)" -le "${STORAGE_CAP}"
(cd "${REPO_ROOT}" && sha256sum -c "${PACKAGE}/source.sha256" >/dev/null)
(cd "${PACKAGE}" && sha256sum -c package.sha256 >/dev/null)

case "${SLURM_ARRAY_TASK_ID:-}" in
  0) site=ABBY ;;
  1) site=JERC ;;
  2) site=OSBS ;;
  3) site=SOAP ;;
  *) echo "invalid Iter014 score-impact site array index" >&2; exit 2 ;;
esac
test -f "${RUN_ROOT}/validation/ppe2_preflight_diagnostic_001/${site}.json"
test "$(jq -r .nonproposal_surrogate_evaluations "${RUN_ROOT}/validation/ppe2_preflight_diagnostic_001/${site}.json")" = 38

export PYTHONPATH="${REPO_ROOT}"
export OMP_NUM_THREADS=4
export OPENBLAS_NUM_THREADS=4
export MKL_NUM_THREADS=4
export NUMEXPR_NUM_THREADS=4
cd "${REPO_ROOT}"
"${PYTHON}" "${PACKAGE}/characterize_ppe2_chunk_scores.py" \
  --config "${PACKAGE}/config.json" --site "${site}" \
  --output "${RUN_ROOT}/validation/ppe2_chunk_score_001/${site}.json"
test "$(du -sb "${RUN_ROOT}" | cut -f1)" -le "${STORAGE_CAP}"
