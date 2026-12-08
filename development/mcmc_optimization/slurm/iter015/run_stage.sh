#!/usr/bin/env bash
set -euo pipefail

readonly REPO=/xdisk/chopinsong/tianyihu/elm-olmt-mcmc
readonly ROOT=/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter015_ppe2_four_site_production_calibration
readonly PACKAGE="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../.." && pwd -P)"
readonly PYTHON=/home/u32/tianyihu/.local/share/mamba/envs/OLMT_puma/bin/python
readonly PLAN_SHA=c3fdf7b8cd9ee4e158b4221056a6d673d0d3a4d1e5e43ee329d18be38d12aea8
readonly WORKFLOW_SHA=5d55cbfd76aeee00d36f5e98629a2f41815c84ed324f8de41ecb3bc8b7547b10
readonly SOURCE_HEAD=792ea611185d9e680625df09f63ac9c8c193d34c

stage="${1:?stage required}"
attempt="${2:-1}"
task="${SLURM_ARRAY_TASK_ID:-0}"
test -n "${SLURM_JOB_ID:-}"
test -n "${SLURM_JOB_NODELIST:-}"
test "${SLURM_CPUS_PER_TASK:-}" = 4
test "${PACKAGE}" = "${ROOT}/submitted/$(basename "${PACKAGE}")"
test -x "${PYTHON}"
test "$(git -C "${REPO}" branch --show-current)" = feature/mcmc-optimization
test "$(git -C "${REPO}" rev-parse HEAD)" = "${SOURCE_HEAD}"
test "$(sha256sum "${REPO}/development/mcmc_optimization/MCMC_OPTIMIZATION_PLAN.md" | cut -d' ' -f1)" = "${PLAN_SHA}"
test "$(sha256sum "${REPO}/development/mcmc_optimization/WORKFLOW.md" | cut -d' ' -f1)" = "${WORKFLOW_SHA}"
test "$(du -sb "${ROOT}" | cut -f1)" -le 68719476736
test "$(jq -r .run_kind "${PACKAGE}/development/mcmc_optimization/slurm/iter015/production_config.json")" = production
test "$(jq -r .numerical_library_threads "${PACKAGE}/development/mcmc_optimization/slurm/iter015/production_config.json")" = 4
test "$(jq -r .member_chunk "${PACKAGE}/development/mcmc_optimization/slurm/iter015/production_config.json")" = 16
(cd "${REPO}" && sha256sum -c "${PACKAGE}/source.sha256" >/dev/null)
(cd "${PACKAGE}" && sha256sum -c package.sha256 >/dev/null)

export PYTHONPATH="${PACKAGE}"
export OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=4 MKL_NUM_THREADS=4 NUMEXPR_NUM_THREADS=4
export XDG_CACHE_HOME="${ROOT}/logs/cache/${SLURM_JOB_ID}_${task}"
mkdir -p "${XDG_CACHE_HOME}"
cd "${PACKAGE}"
readonly CONFIG="${PACKAGE}/development/mcmc_optimization/slurm/iter015/production_config.json"
readonly SOURCE="${PACKAGE}/source.sha256"
readonly SOURCE_SHA="$(sha256sum "${SOURCE}" | cut -d' ' -f1)"
readonly PACKAGE_SHA="$(sha256sum "${PACKAGE}/package.sha256" | cut -d' ' -f1)"
readonly CONFIG_SHA="$(sha256sum "${CONFIG}" | cut -d' ' -f1)"
readonly SITE="$(jq -r --argjson task "${task}" '.sites[$task] // empty' "${CONFIG}")"

case "${stage}" in
  preflight)
    test -n "${SITE}"
    if test "${task}" = 0; then
      accepted=0
      for regression in "${ROOT}/preflight/ppe1_regression"/attempt_*/regression_report.json; do
        test -f "${regression}" || continue
        if jq -e '.result == "pass" and .surrogate_evaluations == 64 and .proposals == 0' \
            "${regression}" >/dev/null; then
          accepted=$((accepted + 1))
        fi
      done
      test "${accepted}" -le 1
      if test "${accepted}" = 0; then
        regression_config="${PACKAGE}/development/mcmc_optimization/slurm/iter015/ppe1_regression_config_$(printf '%03d' "${attempt}").json"
        test -f "${regression_config}"
        (cd "${REPO}" && PYTHONPATH="${REPO}" "${PYTHON}" \
          "${REPO}/development/mcmc_optimization/slurm/iter014/postmerge_regression.py" \
          --config "${regression_config}")
      fi
    fi
    "${PYTHON}" preflight_calibration.py --config "${CONFIG}" --site "${SITE}" \
      --mode probe --threads 4 --source-manifest "${SOURCE}" --attempt "${attempt}"
    ;;
  initialization)
    test -n "${SITE}"
    accepted=0
    for report in "${ROOT}/preflight/${SITE}"/attempt_*/preflight_report.json; do
      test -f "${report}" || continue
      if jq -e --arg sha "${CONFIG_SHA}" \
          '.result == "pass" and .threads == 4 and .member_chunk == 16 and .scientific_configuration_sha256 == $sha' \
          "${report}" >/dev/null; then
        accepted=$((accepted + 1))
      fi
    done
    test "${accepted}" = 1
    "${PYTHON}" initialize_calibration.py --config "${CONFIG}" --site "${SITE}" \
      --source-manifest "${SOURCE}"
    ;;
  restart_validation)
    test -n "${SITE}"
    test -f "${ROOT}/initialization/${SITE}/initialization.json"
    for slot in 0 1; do
      fixture_task=$((2 * task + slot))
      "${PYTHON}" validate_calibration_restart.py --config "${CONFIG}" \
        --task "${fixture_task}" --threads 4 --source-manifest "${SOURCE}" \
        --attempt "${attempt}"
    done
    "${PYTHON}" development/mcmc_optimization/slurm/iter015/assess_resource_gate.py \
      --config "${CONFIG}" --site "${SITE}" --source-manifest "${SOURCE}" \
      --attempt "${attempt}"
    ;;
  resource_gate_retry)
    test -n "${SITE}"
    "${PYTHON}" development/mcmc_optimization/slurm/iter015/assess_resource_gate.py \
      --config "${CONFIG}" --site "${SITE}" --source-manifest "${SOURCE}" \
      --attempt "${attempt}"
    ;;
  production)
    test "${task}" -ge 0
    test "${task}" -lt 48
    resource_reports=()
    for site in $(jq -r '.sites[]' "${CONFIG}"); do
      resource_count=0
      for gate in "${ROOT}/validation/resource_gate/${site}"/attempt_*/resource_gate.json; do
        test -f "${gate}" || continue
          if jq -e --arg site "${site}" --arg sha "${CONFIG_SHA}" \
              --arg source_sha "${SOURCE_SHA}" --arg package_sha "${PACKAGE_SHA}" \
            '.result == "pass" and .site == $site and .scientific_configuration_sha256 == $sha and .resource_projection_policy_id == "hdf5_chunk_allocation_bound_v1" and .execution_checksum_manifest_sha256 == $source_sha and .execution_package_manifest_sha256 == $package_sha and .planning_allowance_factor == 1.30 and .projected_production_leaf_hours <= 24 and .projected_production_peak_rss_bytes <= 20000000000' \
            "${gate}" >/dev/null; then
          resource_count=$((resource_count + 1))
          resource_reports+=("${gate}")
        fi
      done
      test "${resource_count}" = 1
      for target in $(jq -r '.target_ids[]' "${ROOT}/initialization/${site}/routing.json"); do
        accepted=0
        for report in "${ROOT}/validation/production_path/${site}/${target}"/attempt_*/fixture_report.json; do
          test -f "${report}" || continue
          if jq -e --arg site "${site}" --arg target "${target}" --arg sha "${CONFIG_SHA}" \
              '.site == $site and .target.target_id == $target and .scientific_configuration_sha256 == $sha and .comparison.steps == 8 and .fixture_proposals == 1024 and (.identity_rejections | length) == 8' \
              "${report}" >/dev/null; then
            accepted=$((accepted + 1))
          fi
        done
        test "${accepted}" = 1
      done
    done
    jq -se 'length == 4 and ((map(.site) | unique | length) == 4) and (12 * (map(.projected_production_chain_storage_bytes) | add) + 8 * (map(.projected_production_chain_storage_bytes) | max) + 10737418240 <= 68719476736)' \
      "${resource_reports[@]}" >/dev/null
    "${PYTHON}" sample_calibration.py --config "${CONFIG}" --task "${task}" \
      --threads 4 --source-manifest "${SOURCE}" --attempt "${attempt}"
    ;;
  postprocess)
    test -n "${SITE}"
    "${PYTHON}" postprocess_calibration.py --config "${CONFIG}" --site "${SITE}" \
      --source-manifest "${SOURCE}" --attempt "${attempt}"
    ;;
  synthesis_export)
    test "${task}" = 0
    "${PYTHON}" synthesize_calibration.py --config "${CONFIG}" \
      --source-manifest "${SOURCE}" --attempt "${attempt}"
    "${PYTHON}" development/mcmc_optimization/slurm/iter015/prepare_export_config.py \
      --config "${CONFIG}" --source-manifest "${SOURCE}" --attempt "${attempt}"
    "${PYTHON}" export_calibration_parameters.py --config \
      "${ROOT}/synthesis/attempt_$(printf '%03d' "${attempt}")/export_config.json"
    ;;
  export_only)
    test "${task}" = 0
    test "${attempt}" = 2
    complete="${ROOT}/synthesis/attempt_001/COMPLETE.json"
    test -f "${complete}"
    test "$(sha256sum "${complete}" | cut -d' ' -f1)" = \
      d5391c80746ced3540cd60c6cd6e2f35041707177363279499b997c176413dd2
    test ! -e "${ROOT}/synthesis/attempt_001/export_config.json"
    test ! -e "${ROOT}/exports/attempt_001"
    jq -e --arg sha "${CONFIG_SHA}" \
      '.run_kind == "production" and .site_count == 4 and .transfer_evaluations == 36 and .scientific_configuration_sha256 == $sha' \
      "${complete}" >/dev/null
    origin_package="$(jq -r .execution_package_manifest_path "${complete}")"
    test "${origin_package}" = "${ROOT}/submitted/package_009/package.sha256"
    case "${origin_package}" in
      "${ROOT}"/submitted/*/package.sha256) ;;
      *) echo "synthesis source package path is outside submitted root" >&2; exit 2 ;;
    esac
    origin_source="${origin_package%/package.sha256}/source.sha256"
    test "$(sha256sum "${origin_source}" | cut -d' ' -f1)" = \
      "$(jq -r .execution_checksum_manifest_sha256 "${complete}")"
    test "$(sha256sum "${origin_source}" | cut -d' ' -f1)" = \
      b24fea45878fe21e0612d3149d8aa50b590e32b6e6876fccbf5256da3a44ddc1
    test "$(sha256sum "${origin_package}" | cut -d' ' -f1)" = \
      "$(jq -r .execution_package_manifest_sha256 "${complete}")"
    test "$(sha256sum "${origin_package}" | cut -d' ' -f1)" = \
      d3a5690a3455a6f186329a4a1e241940aacf88210a972904a94dbb8694d3be95
    for item in \
      'cross_site/scientific_hypotheses.json scientific_hypotheses_sha256' \
      'cross_site/synthesis_report.json synthesis_report_sha256' \
      'figures/plotting_manifest.json plotting_manifest_sha256' \
      'products/selected_parameter_vectors.json selected_vectors_sha256' \
      'summary.md summary_sha256'; do
      file="${item% *}"
      key="${item#* }"
      test "$(sha256sum "${ROOT}/synthesis/attempt_001/${file}" | cut -d' ' -f1)" = \
        "$(jq -r --arg key "${key}" '.[$key]' "${complete}")"
    done
    "${PYTHON}" development/mcmc_optimization/slurm/iter015/prepare_export_config.py \
      --config "${CONFIG}" --source-manifest "${SOURCE}" --attempt 1
    "${PYTHON}" export_calibration_parameters.py --config \
      "${ROOT}/synthesis/attempt_001/export_config.json"
    ;;
  final_integrity)
    test "${task}" = 0
    "${PYTHON}" development/mcmc_optimization/slurm/iter015/validate_final_iter015.py \
      --config "${CONFIG}" --source-manifest "${SOURCE}"
    ;;
  *) echo "unsupported Iter015 stage: ${stage}" >&2; exit 2 ;;
esac
test "$(du -sb "${ROOT}" | cut -f1)" -le 68719476736
