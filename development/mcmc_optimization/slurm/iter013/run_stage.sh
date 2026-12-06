#!/usr/bin/env bash
set -euo pipefail

readonly REPO_ROOT=/xdisk/chopinsong/tianyihu/elm-olmt-mcmc
readonly RUN_ROOT=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter013_ppe1_finalization_ppe2_readiness
readonly OLD_ROOT=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter012_reusable_pipeline_production
readonly PACKAGE="${RUN_ROOT}/submitted"
readonly PYTHON=/home/u32/tianyihu/.local/share/mamba/envs/OLMT_puma/bin/python
readonly STAGE="${ITER013_STAGE:?missing stage}"
readonly PLAN_SHA=73b4771779f0fc8e5c74123aa25c4ff061770b3825f40f9017633e9daeae59f8
readonly BASE_COMMIT=bfd0afa06dc22757a41cd5299a6fae4ed86547c5
readonly STORAGE_CAP=4294967296

test -n "${SLURM_JOB_ID:-}"
test -n "${SLURM_JOB_NODELIST:-}"
test -x "${PYTHON}"
test "$(pwd -P)" = "${RUN_ROOT}"
test -f "${REPO_ROOT}/development/hpc/puma_mcmc_worktree.md"
test -f "${REPO_ROOT}/development/mcmc_optimization/WORKFLOW.md"
test "$(git -C "${REPO_ROOT}" branch --show-current)" = feature/mcmc-optimization
test "$(git -C "${REPO_ROOT}" rev-parse HEAD)" = "${BASE_COMMIT}"
test "$(sha256sum "${REPO_ROOT}/development/mcmc_optimization/MCMC_OPTIMIZATION_PLAN.md" | cut -d' ' -f1)" = "${PLAN_SHA}"
sha256sum -c "${PACKAGE}/source.sha256" >/dev/null
sha256sum -c "${PACKAGE}/package.sha256" >/dev/null
test "$(jq -r '.schema' "${PACKAGE}/config.json")" = mcmc-optimization-iter013-v1
export PYTHONPATH="${REPO_ROOT}"
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1

case "${STAGE}" in
  preflight)
    "${PYTHON}" "${REPO_ROOT}/development/mcmc_optimization/slurm/iter013/preflight_iter013.py"
    ;;
  site)
    case "${SLURM_ARRAY_TASK_ID:?}" in
      0) readonly SITE=ABBY ;;
      1) readonly SITE=JERC ;;
      *) echo "Invalid site array task" >&2; exit 1 ;;
    esac
    "${PYTHON}" "${REPO_ROOT}/derive_calibration_products.py" \
      --historical-root "${OLD_ROOT}" \
      --output-root "${RUN_ROOT}/staging" \
      --site "${SITE}"
    ;;
  synthesis)
    "${PYTHON}" "${REPO_ROOT}/derive_calibration_products.py" \
      --historical-root "${OLD_ROOT}" \
      --output-root "${RUN_ROOT}/staging" \
      --synthesize
    ;;
  export)
    "${PYTHON}" "${REPO_ROOT}/export_calibration_parameters.py" \
      --config "${PACKAGE}/parameter_export_config.json"
    ;;
  validate)
    "${PYTHON}" "${REPO_ROOT}/development/mcmc_optimization/slurm/iter013/validate_iter013.py" \
      --mode staged
    ;;
  publish)
    test -s "${RUN_ROOT}/validation/staged_integrity.json"
    test "$(jq -r '.result' "${RUN_ROOT}/validation/staged_integrity.json")" = pass
    test ! -e "${RUN_ROOT}/products/ppe1_derived/release_0001"
    test ! -e "${RUN_ROOT}/products/parameter_exports/manifest.json"
    cp -a "${RUN_ROOT}/staging/products/ppe1_derived/release_0001" \
      "${RUN_ROOT}/products/ppe1_derived/release_0001"
    cp -a "${RUN_ROOT}/staging/parameter_exports/." \
      "${RUN_ROOT}/products/parameter_exports/"
    cp -a "${REPO_ROOT}/development/mcmc_optimization/summaries/iter013/PPE2_INTEGRATION_READINESS.md" \
      "${RUN_ROOT}/PPE2_INTEGRATION_READINESS.md"
    echo ITER013_PUBLICATION_PASS
    ;;
  final)
    "${PYTHON}" "${REPO_ROOT}/development/mcmc_optimization/slurm/iter013/validate_iter013.py" \
      --mode final
    ;;
  *) echo "Invalid stage: ${STAGE}" >&2; exit 1 ;;
esac

readonly USED="$(du -sb "${RUN_ROOT}" | cut -f1)"
test "${USED}" -le "${STORAGE_CAP}"
