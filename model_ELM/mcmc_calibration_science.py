"""Reusable scientific candidate inventory, metrics, families and selection."""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import emcee
import numpy as np
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import cdist, pdist
from scipy.special import expit
from sklearn.decomposition import PCA
from sklearn.metrics import adjusted_rand_score, silhouette_score
from netCDF4 import Dataset
from scipy.stats import spearmanr

from .mcmc_calibration_config import build_posterior
from .mcmc_calibration_initialization import write_json_exclusive, write_npz_exclusive
from .mcmc_calibration_sampling import load_target_and_population
from .mcmc_three_stage_artifacts import sha256_file


RETAINED_STEPS = (1025, 1153, 1281, 1409, 1537, 1665, 1793, 1921)


def _read(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("scientific artifact must be a JSON object")
    return value


def _boundary_event_inventory(path: Path) -> dict[str, Any]:
    examined = 0
    kinds: dict[str, int] = {}
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            if '"transition"' not in line:
                continue
            row = json.loads(line)
            if row.get("transition") != "examined":
                continue
            examined += 1
            for event in row.get("events") or ():
                kind = str(event.get("kind", "unclassified"))
                kinds[kind] = kinds.get(kind, 0) + 1
    return {"examined_proposals": examined, "event_counts": kinds,
            "unit_saturation_events": kinds.get("unit_saturation", 0),
            "physical_mapping_rejection_events": sum(
                count for kind, count in kinds.items()
                if "physical" in kind or "mapping" in kind)}


def _verify_completed_fixture(path: Path, expected: dict[str, Any],
                              *, decision: str) -> None:
    completion = _read(path / "COMPLETED.json")
    hashes = {
        "identity_sha256": sha256_file(path / "identity.json"),
        "backend_sha256": sha256_file(path / "active_backend.h5"),
        "proposal_ledger_sha256": sha256_file(path / "proposal_ledger.jsonl"),
    }
    if (completion.get("schema") != "mcmc-three-stage-completed-run-v1"
            or completion.get("decision") != decision
            or any(completion.get(key) != value for key, value in hashes.items())
            or completion != expected):
        raise RuntimeError("fixture completion payload or live files differ from reviewed run")


def _run_path(config: dict[str, Any], site: str, target_id: str, population: int) -> Path:
    fixture = config.get("run_kind") == "integration_validation_fixture"
    configured_production = config.get("schema") == "mcmc-calibration-scientific-config-v2" \
        and config.get("run_kind") == "production"
    root = (Path(config["runtime_root"]) / ("fixtures" if fixture else "runs")
            / site / target_id / f"population_{population}")
    if fixture:
        completed = []
        for attempt in sorted(root.glob("attempt_*")):
            if not (attempt / "fixture_report.json").is_file():
                continue
            report = _read(attempt / "fixture_report.json")
            full, replay = attempt / "uninterrupted", attempt / "restart"
            if (report.get("run_kind") != "integration_validation_fixture"
                    or report.get("site") != site
                    or report.get("population_id") != population
                    or report.get("target", {}).get("target_id") != target_id
                    or report.get("scientific_configuration_sha256")
                    != config.get("_validated_source_sha256")
                    or report.get("threads") != config.get("cpus_per_task")
                    or report.get("comparison", {}).get("steps") != config["steps"]
                    or report.get("comparison", {}).get("walkers") != config["walkers"]
                    or report.get("fixture_proposals") != 2 * config["steps"] * config["walkers"]
                    or not (full / "COMPLETED.json").is_file()
                    or not (replay / "COMPLETED.json").is_file()):
                raise RuntimeError("fixture completion or identity mismatch")
            _verify_completed_fixture(
                full, report.get("completed", {}).get("uninterrupted", {}),
                decision="iter014_validation_fixture_complete")
            _verify_completed_fixture(
                replay, report.get("completed", {}).get("restart", {}),
                decision="iter014_validation_fixture_replay_complete")
            if report["comparison"].get("ledger_sha256") != sha256_file(
                    full / "proposal_ledger.jsonl") or report["comparison"].get(
                    "ledger_sha256") != sha256_file(replay / "proposal_ledger.jsonl"):
                raise RuntimeError("fixture exact-restart ledger identity mismatch")
            completed.append(full)
    elif configured_production:
        completed = []
        target_slot = _read(Path(config["runtime_root"]) / "initialization" / site
                            / "routing.json")["target_ids"].index(target_id)
        target, population_path, _, metadata = load_target_and_population(
            config, site, target_slot, population)
        summary_path = (Path(config["runtime_root"]) / "initialization" / site
                        / "initialization.json")
        for attempt in sorted(root.glob("attempt_*")):
            if not (attempt / "COMPLETED.json").is_file():
                continue
            report = _read(attempt / "sample_report.json")
            identity = _read(attempt / "identity.json")
            if (report.get("run_kind") != "production"
                    or report.get("site") != site
                    or report.get("target", {}).get("target_id") != target_id
                    or report.get("population_id") != population
                    or report.get("scientific_configuration_sha256")
                       != config["_validated_source_sha256"]
                    or report.get("threads") != config["numerical_library_threads"]
                    or report.get("steps") != config["steps"]
                    or report.get("walkers") != config["walkers"]
                    or report.get("proposals") != config["steps"] * config["walkers"]
                    or identity.get("run_kind") != "production"
                    or identity.get("checkpoints") != config["checkpoints"]
                    or identity.get("production_authority_id")
                       != config["production_authority_id"]
                    or identity.get("prior_id") != config["prior"]["prior_id"]
                    or identity.get("coordinate_system_id")
                       != config["coordinate"]["coordinate_system_id"]
                    or identity.get("numerical_policy_sha256")
                       != config["coordinate"]["numerical_policy_sha256"]
                    or identity.get("inference_implementation_id")
                       != config["surrogate"]["implementation_id"]
                    or identity.get("release_manifest_sha256")
                       != config["surrogate"]["release_manifest_sha256"]
                    or identity.get("observation_manifest_sha256")
                       != config["observation"]["release_manifest_sha256"]
                    or identity.get("posterior_target_sha256")
                       != sha256_file(metadata["target_path"])
                    or identity.get("likelihood_target_id") != target.target_id
                    or identity.get("walker_sha256") != sha256_file(population_path)
                    or identity.get("pool_sha256") != sha256_file(summary_path)
                    or identity.get("initialization_source_manifest_sha256")
                       != metadata["summary"]["source_manifest_sha256"]
                    or identity.get("initialization_package_manifest_sha256")
                       != metadata["summary"]["package_manifest_sha256"]
                    or identity.get("seed") != config["sampler_seed_base"]
                       + 1000 * config["site_indices"][site]
                       + 100 * target_slot + population
                    or identity.get("numerical_library_threads")
                       != config["numerical_library_threads"]
                    or not Path(identity.get("execution_checksum_manifest_path", "")).is_file()
                    or not Path(identity["execution_checksum_manifest_path"]).resolve()
                       .is_relative_to((Path(config["runtime_root"]) / "submitted").resolve())
                    or identity.get("execution_checksum_manifest_sha256")
                       != sha256_file(Path(identity["execution_checksum_manifest_path"]))
                    or not Path(identity.get("execution_package_manifest_path", "")).is_file()
                    or Path(identity["execution_package_manifest_path"])
                       != Path(identity["execution_checksum_manifest_path"]).with_name("package.sha256")
                    or identity.get("execution_package_manifest_sha256")
                       != sha256_file(Path(identity["execution_package_manifest_path"]))
                    or identity.get("execution_package_id")
                       != Path(identity["execution_package_manifest_path"]).parent.name):
                raise RuntimeError("production completion/report identity mismatch")
            _verify_completed_fixture(
                attempt, report.get("completed", {}),
                decision=f"{config['iteration_id']}_production_complete")
            completed.append(attempt)
    else:
        completed = [root / f"attempt_{attempt:03d}" for attempt in (1, 2)
                     if (root / f"attempt_{attempt:03d}" / "COMPLETED.json").is_file()]
    if len(completed) != 1:
        raise RuntimeError("expected exactly one technically completed run per site/target/population")
    return completed[0]


def collect_site(config: dict[str, Any], site: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Collect run-balanced states and exact-vector origin identities."""
    posterior = build_posterior(config, site)
    fixture = config.get("run_kind") == "integration_validation_fixture"
    configured = config.get("schema") == "mcmc-calibration-scientific-config-v2"
    steps = config.get("steps", 2048)
    walkers = config["walkers"]
    populations = config["populations"]
    retained_steps = config.get("retained_steps", RETAINED_STEPS)
    best_state_max = config.get("best_state_max", 16)
    if (not retained_steps or any(type(step) is not int or not 1 <= step <= steps
                                  for step in retained_steps)
            or len(set(retained_steps)) != len(retained_steps)
            or best_state_max < 0):
        raise ValueError("invalid configured candidate retention")
    route = _read(Path(config["runtime_root"]) / "initialization" / site / "routing.json")
    if len(route["target_ids"]) != 2:
        raise RuntimeError("candidate inventory requires both configured targets")
    records: list[dict[str, Any]] = []
    runs = []
    representative_records = []
    for slot, target_id in enumerate(route["target_ids"]):
        for population in range(populations):
            target, population_path, _, metadata = load_target_and_population(config, site, slot, population)
            run = _run_path(config, site, target_id, population)
            identity = _read(run / "identity.json")
            if (identity["likelihood_target_id"] != target_id
                    or identity["posterior_target_sha256"] != sha256_file(metadata["target_path"])
                    or identity["walker_sha256"] != sha256_file(population_path)
                    or (configured and (identity.get("run_kind") != config["run_kind"]
                                     or identity.get("scientific_configuration_sha256")
                                     != config["_validated_source_sha256"]
                                     or identity.get("inference_implementation_id")
                                     != config["surrogate"]["implementation_id"]
                                     or identity.get("inference_adapter_source_sha256")
                                     != sha256_file(Path(config["repository_root"])
                                                    / "model_ELM/mcmc_general_coupled_adapter.py")
                                     or identity.get("posterior_source_sha256")
                                     != sha256_file(Path(config["repository_root"])
                                                    / "model_ELM/mcmc_three_stage_posterior.py")
                                     or identity.get("sampler_source_sha256")
                                     != sha256_file(Path(config["repository_root"])
                                                    / "model_ELM/mcmc_three_stage_sampler.py")
                                     or (not fixture and (
                                         identity.get("production_authority_id")
                                         != config["production_authority_id"]
                                         or identity.get("release_manifest_sha256")
                                         != config["surrogate"]["release_manifest_sha256"]
                                         or identity.get("observation_manifest_sha256")
                                         != config["observation"]["release_manifest_sha256"]
                                         or identity.get("uncertainty_handoff_sha256")
                                         != config["surrogate"]["uncertainty_handoff_sha256"]
                                         or identity.get("numerical_policy_sha256")
                                         != config["coordinate"]["numerical_policy_sha256"]
                                         or identity.get("execution_checksum_manifest_sha256")
                                         != sha256_file(Path(identity.get(
                                             "execution_checksum_manifest_path", "")))
                                         ))))):
                raise RuntimeError("completed run target or population identity mismatch")
            backend = emcee.backends.HDFBackend(str(run / "active_backend.h5"), read_only=True)
            if backend.iteration != steps or backend.shape != (walkers, 18):
                raise RuntimeError("completed backend dimensions differ from configuration")
            chain = np.asarray(backend.get_chain(), dtype=np.float64)
            probability = np.asarray(backend.get_log_prob(), dtype=np.float64)
            blobs = backend.get_blobs()
            if not np.all(np.isfinite(chain)) or not np.all(np.isfinite(probability)):
                raise RuntimeError("completed production backend contains nonfinite retained data")
            selected = [(step-1, walker, "balanced")
                        for step in retained_steps for walker in range(walkers)]
            existing = {(step, walker) for step, walker, _ in selected}
            flat_order = np.argsort(-blobs["log_physical_posterior"].reshape(-1), kind="stable")
            extra = 0
            seen_high: set[bytes] = {
                np.asarray(posterior.sampling_geometry.sampler_to_physical(chain[step, walker]),
                           dtype="<f8").tobytes() for step, walker, _ in selected
            }
            for flat in (flat_order if best_state_max else ()):
                step, walker = divmod(int(flat), walkers)
                if (step, walker) in existing:
                    continue
                physical_high = posterior.sampling_geometry.sampler_to_physical(chain[step, walker])
                key = np.asarray(physical_high, dtype="<f8").tobytes()
                if key in seen_high:
                    continue
                seen_high.add(key)
                selected.append((step, walker, "high_target_score"))
                extra += 1
                if extra == best_state_max:
                    break
            for step, walker, role in selected:
                sampling = chain[step, walker]
                physical = np.asarray(posterior.sampling_geometry.sampler_to_physical(sampling), dtype=np.float64)
                if not bool(posterior.prior.support_mask(physical)):
                    raise RuntimeError("candidate leaves configured physical support")
                record = {"site": site, "target_id": target_id, "target_slot": slot,
                          "population_id": population, "run": str(run),
                          "run_id": identity["run_id"], "seed": identity["seed"],
                          "walker": walker, "step": step+1, "role": role,
                          "physical": physical.tolist(),
                          "unit": posterior.sampling_geometry.sampler_to_unit(sampling).tolist(),
                          "sampling": sampling.tolist(),
                          "log_physical_target": float(blobs["log_physical_posterior"][step, walker]),
                          "log_prior": float(blobs["log_prior"][step, walker]),
                          "log_gpp": float(blobs["log_likelihood_gpp"][step, walker]),
                          "log_sr": float(blobs["log_likelihood_sr"][step, walker]),
                          "log_cn_weighted": float(blobs["log_likelihood_cn"][step, walker]),
                          "log_cn_unweighted": float(blobs["log_likelihood_cn"][step, walker]
                                                      / target.cn_weight),
                          "log_sampling_target": float(probability[step, walker]),
                          "source_identity_sha256": sha256_file(run / "identity.json")}
                ordinal = len(records)
                records.append(record)
                if role == "balanced":
                    representative_records.append(ordinal)
            acceptance = np.asarray(backend.accepted, dtype=np.float64) / steps
            movement = np.any(np.any(chain[1:] != chain[:-1], axis=2), axis=0)
            unit_chain = (posterior.sampling_geometry.sampler_to_unit(chain.reshape(-1, 18))
                          .reshape(steps, walkers, 18) if configured else expit(chain))
            if fixture:
                tau_values, ess_values = None, None
            else:
                try:
                    tau = np.asarray(backend.get_autocorr_time(tol=0), dtype=np.float64)
                    ess = steps * walkers / tau
                    tau_values, ess_values = tau.tolist(), ess.tolist()
                except (emcee.autocorr.AutocorrError, ValueError):
                    tau_values, ess_values = None, None
            runs.append({"site": site, "target_id": target_id, "population_id": population,
                         "run": str(run), "seed": identity["seed"],
                         "acceptance_by_walker": acceptance.tolist(),
                         "accepted_fraction": float(np.mean(acceptance)),
                         "moved_walkers": int(np.sum(movement)),
                         "zero_movement": not bool(np.any(movement)),
                         "first_half_median_physical_target": float(np.median(
                             blobs["log_physical_posterior"][:steps//2])),
                         "second_half_median_physical_target": float(np.median(
                             blobs["log_physical_posterior"][steps//2:])),
                         "terminal_window_prior_unit_median": np.median(
                             unit_chain[steps//2:], axis=(0, 1)).tolist(),
                         "terminal_window_physical_target_median": float(np.median(
                             blobs["log_physical_posterior"][steps//2:])),
                         "boundary_occupancy_01": np.mean((unit_chain < 0.01) | (unit_chain > 0.99),
                                                            axis=(0, 1)).tolist(),
                         "tau": tau_values, "ess": ess_values,
                         "convergence_assessment": ("not_assessable_short_integration_fixture"
                                                    if fixture else "descriptive_only"),
                         "boundary_events": (_boundary_event_inventory(
                             run / "proposal_ledger.jsonl")
                             if configured and not fixture else None),
                         "representative_count": len(retained_steps) * walkers,
                         "extra_high_score_count": extra,
                         "backend_sha256": sha256_file(run / "active_backend.h5"),
                         "ledger_sha256": sha256_file(run / "proposal_ledger.jsonl")})
    unique: list[dict[str, Any]] = []
    mapping: dict[bytes, int] = {}
    for ordinal, record in enumerate(records):
        key = np.asarray(record["physical"], dtype="<f8").tobytes()
        if key not in mapping:
            mapping[key] = len(unique)
            unique.append({"candidate_id": f"{site.lower()}_c{len(unique):05d}",
                           "physical": record["physical"], "unit": record["unit"],
                           "origin_indices": []})
        index = mapping[key]
        unique[index]["origin_indices"].append(ordinal)
        record["candidate_id"] = unique[index]["candidate_id"]
        record["candidate_index"] = index
    expected_balanced = 2 * populations * len(retained_steps) * walkers
    maximum_origins = 2 * populations * (len(retained_steps) * walkers + best_state_max)
    if len(records) > maximum_origins or len(representative_records) != expected_balanced:
        raise RuntimeError("run-balanced candidate cap or count mismatch")
    agreement = []
    for target_id in route["target_ids"]:
        matching = sorted((run for run in runs if run["target_id"] == target_id),
                          key=lambda run: run["population_id"])
        if len(matching) != populations or [run["population_id"] for run in matching] != list(range(populations)):
            raise RuntimeError("cross-population agreement requires all configured runs")
        medians = np.asarray([run["terminal_window_prior_unit_median"] for run in matching])
        scores = np.asarray([run["terminal_window_physical_target_median"] for run in matching])
        agreement.append({"target_id": target_id, "population_ids": list(range(populations)),
                          "aggregation": f"all_walkers_steps_{steps//2+1}_to_{steps}_per_run",
                          "prior_unit_medians_by_population": medians.tolist(),
                          "prior_unit_median_spread_by_parameter": np.ptp(medians, axis=0).tolist(),
                          "maximum_prior_unit_median_spread": float(np.max(np.ptp(medians, axis=0))),
                          "physical_target_median_by_population": scores.tolist(),
                          "physical_target_median_spread": float(np.ptp(scores)),
                          "interpretation": "descriptive_cross_population_comparison_not_convergence"})
    return unique, {"origins": records, "representative_indices": representative_records,
                    "runs": runs, "cross_population_agreement": agreement,
                    "raw_count": len(records), "unique_count": len(unique)}


def predict_unique(posterior: Any, candidates: list[dict[str, Any]],
                   *, batch_size: int = 16) -> dict[str, np.ndarray]:
    """Re-evaluate exact unique candidates once for common scientific metrics."""
    physical = np.asarray([row["physical"] for row in candidates], dtype=np.float64)
    count = len(physical)
    gpp = np.empty((count, posterior.gpp_operator.count), dtype=np.float64)
    sr = np.empty((count, posterior.sr_operator.count), dtype=np.float64)
    stocks = np.empty((count, 2), dtype=np.float64)
    for start in range(0, count, batch_size):
        stop = min(count, start + batch_size)
        result = posterior.release.engine.predict(
            physical[start:stop], site=posterior.site, forcing=posterior.forcing,
            time=posterior.time, start=posterior.start, end=posterior.end,
            member_chunk=posterior.member_chunk)
        if result.provenance.get("contains_elm_truth") is not False:
            raise RuntimeError("scientific re-evaluation indicates ELM truth leakage")
        for local, index in enumerate(range(start, stop)):
            gpp[index] = posterior.gpp_operator.aggregate_predictions(
                np.asarray(result.gpp[local], dtype=np.float64), posterior.start)
            sr[index] = posterior.sr_operator.aggregate_predictions(
                np.asarray(result.sr[local], dtype=np.float64), posterior.start)
            stocks[index] = (float(result.totsomc[local]), float(result.totsomn[local]))
    if not all(np.all(np.isfinite(array)) for array in (gpp, sr, stocks)) or np.any(stocks <= 0):
        raise RuntimeError("scientific candidate predictions are nonfinite/nonpositive")
    depth = stocks * posterior.observations.soil_cn.depth_fraction[None, :]
    return {"physical": physical, "gpp": gpp, "sr": sr, "stocks_full": stocks,
            "stocks_depth": depth}


def common_metrics(posterior: Any, predictions: dict[str, np.ndarray]) -> dict[str, np.ndarray]:
    """Calculate four common selection errors plus physical and covariance diagnostics."""
    out: dict[str, np.ndarray] = {}
    errors = []
    for variable in ("gpp", "sr"):
        operator = getattr(posterior, f"{variable}_operator")
        residual = predictions[variable] - operator.observed[None, :]
        sigma = np.sqrt(np.square(operator.observation_sigma) + operator.surrogate_rmse ** 2)
        standardized = residual / sigma[None, :]
        err = np.sqrt(np.mean(np.square(standardized), axis=1))
        errors.append(err)
        out[f"{variable}_standardized_rms"] = err
        out[f"{variable}_physical_rmse"] = np.sqrt(np.mean(np.square(residual), axis=1))
        out[f"{variable}_signed_bias"] = np.mean(residual, axis=1)
    soil = posterior.observations.soil_cn
    stock = predictions["stocks_depth"]
    observed = np.asarray(soil.observed_stocks, dtype=np.float64)
    covariance = np.asarray(soil.covariance_by_cv[posterior.cn_observation_cv], dtype=np.float64)
    logratio = np.log(stock / observed[None, :])
    standardized_stock = np.abs(logratio) / np.sqrt(np.diag(covariance))[None, :]
    errors.extend([standardized_stock[:, 0], standardized_stock[:, 1]])
    out["errors"] = np.column_stack(errors)
    out["stock_logratio"] = logratio
    out["stock_relative_error"] = stock / observed[None, :] - 1.0
    out["predicted_cn_ratio"] = stock[:, 0] / stock[:, 1]
    out["observed_cn_ratio"] = np.asarray(observed[0] / observed[1])
    out["common_log_magnitude_error"] = 0.5 * (logratio[:, 0] + logratio[:, 1])
    out["log_cn_ratio_error"] = logratio[:, 0] - logratio[:, 1]
    likelihood_residual = -logratio + soil.total_bias_correction[None, :]
    inverse = np.linalg.inv(covariance)
    out["joint_cn_mahalanobis_q"] = np.einsum("ni,ij,nj->n", likelihood_residual,
                                               inverse, likelihood_residual)
    transform = np.asarray([[0.5, 0.5], [1.0, -1.0]])
    components = likelihood_residual @ transform.T
    transformed_cov = transform @ covariance @ transform.T
    common_var = transformed_cov[0, 0]
    contrast_conditional_var = transformed_cov[1, 1] - transformed_cov[1, 0] ** 2 / common_var
    out["mahalanobis_common"] = components[:, 0] ** 2 / common_var
    out["mahalanobis_conditional_contrast"] = (
        components[:, 1] - transformed_cov[1, 0] / common_var * components[:, 0]
    ) ** 2 / contrast_conditional_var
    if not np.all(np.isfinite(out["errors"])) or np.any(out["errors"] < 0):
        raise RuntimeError("common candidate errors are invalid")
    if np.max(np.abs(out["joint_cn_mahalanobis_q"]
                     - out["mahalanobis_common"] - out["mahalanobis_conditional_contrast"])) > 1e-9:
        raise RuntimeError("C/N Mahalanobis decomposition failed")
    return out


def pareto_mask(errors: np.ndarray) -> np.ndarray:
    if errors.ndim != 2 or errors.shape[1] != 4 or not np.all(np.isfinite(errors)):
        raise ValueError("Pareto errors must be finite four-objective rows")
    retained = np.ones(len(errors), dtype=bool)
    for index in range(len(errors)):
        if retained[index]:
            dominated_by = np.all(errors <= errors[index], axis=1) & np.any(errors < errors[index], axis=1)
            if np.any(dominated_by):
                retained[index] = False
    return retained


def tied_percentile_ranks(errors: np.ndarray) -> np.ndarray:
    result = np.empty_like(errors, dtype=np.float64)
    for column in range(4):
        values, inverse, counts = np.unique(errors[:, column], return_inverse=True,
                                            return_counts=True)
        starts = np.concatenate(([0], np.cumsum(counts[:-1])))
        mid = starts + (counts - 1) / 2.0
        result[:, column] = ((mid[inverse] - mid[0]) / (mid[-1] - mid[0])
                             if len(values) > 1 else 0.0)
    return result


def _medoid(matrix: np.ndarray, indices: np.ndarray) -> tuple[int, float]:
    distances = cdist(matrix[indices], matrix[indices], metric="euclidean") / math.sqrt(18.0)
    row = int(np.argmin(np.sum(distances, axis=1)))
    return int(indices[row]), float(np.max(distances[row]))


def cluster_families(candidates: list[dict[str, Any]], inventory: dict[str, Any]) -> dict[str, Any]:
    representative = inventory["representative_indices"]
    origins = inventory["origins"]
    unit = np.asarray([origins[index]["unit"] for index in representative], dtype=np.float64)
    populations = np.asarray([origins[index]["population_id"] for index in representative], dtype=np.int64)
    observed_populations = sorted(set(populations.tolist()))
    if len(observed_populations) != 6:
        return {"eligible": False, "assessment": "not_assessable",
                "interpretation": "configured_population_count_differs_from_frozen_six_population_family_method",
                "required_populations": 6, "observed_populations": observed_populations,
                "diagnostics": [], "assignment": [None] * len(candidates),
                "outlier": [False] * len(candidates), "families": []}
    if observed_populations != list(range(6)):
        raise RuntimeError("six-population family method requires population IDs 0 through 5")
    distances = pdist(unit, metric="euclidean") / math.sqrt(18.0)
    tree = linkage(distances, method="average")
    omitted_fits = []
    for omitted in range(6):
        keep = np.flatnonzero(populations != omitted)
        if len(keep) <= 6:
            omitted_fits.append((keep, None))
        else:
            omitted_fits.append((keep, linkage(pdist(unit[keep]) / math.sqrt(18.0),
                                               method="average")))
    diagnostics = []
    eligible = []
    for k in range(2, 7):
        labels = fcluster(tree, k, criterion="maxclust")
        if len(np.unique(labels)) != k:
            diagnostics.append({"k": k, "eligible": False, "reason": "fewer_than_k_clusters"})
            continue
        silhouette = float(silhouette_score(unit, labels, metric="euclidean"))
        groups = [np.flatnonzero(labels == label) for label in range(1, k+1)]
        medoids = [_medoid(unit, group) for group in groups]
        medoid_separation = float(np.min(pdist(unit[[index for index, _ in medoids]])
                                      / math.sqrt(18.0)))
        population_support = [len(np.unique(populations[group])) for group in groups]
        stability = []
        for keep, new_tree in omitted_fits:
            if new_tree is None or len(keep) <= k:
                stability.append(None)
                continue
            new_labels = fcluster(new_tree, k, criterion="maxclust")
            stability.append(float(adjusted_rand_score(labels[keep], new_labels)))
        pass_gate = (silhouette >= 0.25 and all(len(group) / len(unit) >= 0.05 for group in groups)
                     and medoid_separation >= 0.10 and all(value >= 2 for value in population_support)
                     and sum(value is not None and value >= 0.75 for value in stability) >= 5)
        row = {"k": k, "silhouette": silhouette,
               "family_sizes": [len(group) for group in groups],
               "medoid_indices": [index for index, _ in medoids],
               "medoid_radii": [radius for _, radius in medoids],
               "minimum_medoid_separation": medoid_separation,
               "population_support": population_support, "leave_one_population_out_ari": stability,
               "eligible": pass_gate}
        diagnostics.append(row)
        if pass_gate:
            eligible.append((row, labels))
    chosen = None
    if eligible:
        best_silhouette = max(row["silhouette"] for row, _ in eligible)
        qualifying = [(row, labels) for row, labels in eligible
                      if best_silhouette - row["silhouette"] < 0.02]
        chosen = min(qualifying, key=lambda pair: pair[0]["k"])
    if chosen is None:
        return {"eligible": False, "interpretation": "weak_separation_or_continuous_variation",
                "diagnostics": diagnostics, "assignment": [None] * len(candidates),
                "outlier": [False] * len(candidates), "families": []}
    row, labels = chosen
    family_medoid_indices = row["medoid_indices"]
    family_units = unit[family_medoid_indices]
    candidate_units = np.asarray([candidate["unit"] for candidate in candidates], dtype=np.float64)
    distance = cdist(candidate_units, family_units) / math.sqrt(18.0)
    assignment = np.argmin(distance, axis=1).astype(np.int64)
    representative_labels: dict[int, int] = {}
    conflicting_candidates: set[int] = set()
    for origin_index, label in zip(representative, labels):
        candidate_index = int(origins[origin_index]["candidate_index"])
        family = int(label - 1)
        previous = representative_labels.get(candidate_index)
        if previous is not None and previous != family:
            conflicting_candidates.add(candidate_index)
        representative_labels[candidate_index] = family
    if conflicting_candidates:
        return {"eligible": False, "interpretation": "duplicate_representative_vectors_cross_linkage_families",
                "diagnostics": diagnostics, "assignment": [None] * len(candidates),
                "outlier": [False] * len(candidates), "families": [],
                "conflicting_candidate_ids": [candidates[index]["candidate_id"]
                                               for index in sorted(conflicting_candidates)]}
    for candidate_index, family in representative_labels.items():
        assignment[candidate_index] = family
    radius = np.asarray(row["medoid_radii"])
    outlier = distance[np.arange(len(candidates)), assignment] > radius[assignment]
    for candidate_index in representative_labels:
        outlier[candidate_index] = False
    families = []
    for family, medoid_record in enumerate(family_medoid_indices):
        origin = origins[representative[medoid_record]]
        families.append({"family": family, "medoid_candidate_id": origin["candidate_id"],
                         "medoid_origin_index": representative[medoid_record],
                         "radius": float(radius[family]),
                         "representative_count": int(np.sum(labels == family+1)),
                         "populations": sorted(set(map(int, populations[labels == family+1])))})
    return {"eligible": True, "selected_k": row["k"],
            "selected_silhouette": row["silhouette"], "diagnostics": diagnostics,
            "assignment": assignment.tolist(), "outlier": outlier.tolist(),
            "families": families}


def select_representatives(candidates: list[dict[str, Any]], metrics: dict[str, np.ndarray],
                           families: dict[str, Any]) -> dict[str, Any]:
    errors = metrics["errors"]
    ranks = tied_percentile_ranks(errors)
    balance = np.max(ranks, axis=1)
    mean_rank = np.mean(ranks, axis=1)
    pareto = pareto_mask(errors)
    all_order = np.lexsort((np.arange(len(candidates)), mean_rank, balance))
    site_winner = int(next(index for index in all_order if pareto[index]))
    assignments = np.asarray(families["assignment"], dtype=object)
    selected = []
    for family in families["families"]:
        family_id = family["family"]
        indices = np.flatnonzero(assignments == family_id)
        if not len(indices):
            continue
        within_pareto = pareto_mask(errors[indices])
        medoid_id = family["medoid_candidate_id"]
        medoid = next(index for index, candidate in enumerate(candidates)
                      if candidate["candidate_id"] == medoid_id)
        per_objective = [int(indices[np.lexsort((indices, errors[indices, column]))[0]])
                         for column in range(4)]
        order = indices[np.lexsort((indices, mean_rank[indices], balance[indices]))]
        threshold = float(np.min(balance[indices]) + 0.10)
        balanced = []
        for index in order:
            local = int(np.where(indices == index)[0][0])
            if not within_pareto[local] or balance[index] > threshold:
                continue
            if balanced:
                separation = np.min(np.sqrt(np.mean(
                    (np.asarray(candidates[index]["unit"])[None, :]
                     - np.asarray([candidates[item]["unit"] for item in balanced])) ** 2,
                    axis=1)))
                if separation < 0.05:
                    continue
            balanced.append(int(index))
            if len(balanced) == 5:
                break
        member_indices = list(dict.fromkeys([medoid] + per_objective + balanced))
        selected.append({"family": family_id,
                         "medoid": candidates[medoid]["candidate_id"],
                         "observable_best": [candidates[index]["candidate_id"] for index in per_objective],
                         "balanced": [candidates[index]["candidate_id"] for index in balanced],
                         "representatives": [candidates[index]["candidate_id"] for index in member_indices],
                         "dominated_site_wide": [candidates[index]["candidate_id"] for index in member_indices
                                                 if not pareto[index]],
                         "family_pareto_size": int(np.sum(within_pareto))})
    return {"site_balanced_winner": candidates[site_winner]["candidate_id"],
            "site_pareto_ids": [candidates[index]["candidate_id"] for index in np.flatnonzero(pareto)],
            "site_pareto_size": int(np.sum(pareto)),
            "family_selection": selected,
            "balance_score": balance.tolist(), "mean_rank": mean_rank.tolist(),
            "rank_percentiles": ranks.tolist(),
            "site_pareto_mask": pareto.tolist()}


def development_envelope(config: dict[str, Any], posterior: Any) -> dict[str, Any]:
    """Read the configured snapshot's development-only ELM envelope."""
    scientific = config["_scientific"]
    snapshot_root = Path(scientific["snapshot_root"])
    generalized = "surrogate" in config
    split_path = snapshot_root / "splits" / (
        "member_split.json" if generalized else "member_split_1024_v1.json")
    expected_split_sha256 = (config["surrogate"]["split_sha256"] if generalized
                             else scientific["member_split_sha256"])
    if sha256_file(split_path) != expected_split_sha256:
        raise RuntimeError("PPE envelope split identity mismatch")
    split = _read(split_path)
    members = split["development_member_ids_numeric"]
    protected = set(split["fixed_test_member_ids_numeric"])
    if len(members) != 819 or protected.intersection(members):
        raise RuntimeError("PPE envelope crosses the protected fixed-test boundary")
    indices = np.asarray([int(member[1:])-1 for member in members], dtype=np.int64)
    path = snapshot_root / "sites" / posterior.site / "input_data_v1.nc"
    gpp_parts, sr_parts, stock_parts = [], [], []
    with Dataset(str(path), "r") as dataset:
        if str(dataset.getncattr("site")) != posterior.site:
            raise RuntimeError("PPE envelope site identity mismatch")
        for start in range(0, len(members), 16):
            block = indices[start:start+16]
            gpp_hourly = np.asarray(dataset.variables["GPP"][block, posterior.start:posterior.end],
                                    dtype=np.float64)
            sr_hourly = np.asarray(dataset.variables["SR"][block, posterior.start:posterior.end],
                                   dtype=np.float64)
            gpp_parts.append(np.column_stack([
                np.mean(gpp_hourly[:, group-posterior.start], axis=1)
                for group in posterior.gpp_operator.forcing_hour_groups]))
            sr_parts.append(np.column_stack([
                np.mean(sr_hourly[:, group-posterior.start], axis=1)
                for group in posterior.sr_operator.forcing_hour_groups]))
            stock_parts.append(np.column_stack((
                np.asarray(dataset.variables["TOTSOMC"][block], dtype=np.float64),
                np.asarray(dataset.variables["TOTSOMN"][block], dtype=np.float64))))
    values = {"gpp": np.concatenate(gpp_parts), "sr": np.concatenate(sr_parts),
              "stocks_depth": np.concatenate(stock_parts)
              * posterior.observations.soil_cn.depth_fraction[None, :]}
    quantiles = {}
    for name, array in values.items():
        quantiles[name] = np.quantile(array, [0.05, 0.50, 0.95], axis=0)
    prior_id = scientific["prior_id"].upper()
    return {"population": f"{prior_id}_{len(members)}_development_only_existing_ELM_outputs",
            "label": f"{prior_id} {len(members)} development members, 5–95%",
            "source": str(path), "split_sha256": expected_split_sha256,
            "quantiles": quantiles}


def ppe2_development_domain_diagnostic(
    config: dict[str, Any], posterior: Any, candidates: list[dict[str, Any]],
    selection: dict[str, Any],
) -> dict[str, Any]:
    """Compare 32 predeclared PPE2 low/high-SR development members with the release."""
    if config.get("run_kind") != "production" or config["prior"]["prior_id"] != "ppe2":
        raise ValueError("PPE2 domain diagnostic requires the production prior")
    split_path = Path(config["surrogate"]["snapshot_root"]) / "splits/member_split.json"
    if sha256_file(split_path) != config["surrogate"]["split_sha256"]:
        raise RuntimeError("PPE2 development split changed")
    split = _read(split_path)
    members = list(split["development_member_ids_numeric"])
    protected = set(split["fixed_test_member_ids_numeric"])
    if len(members) != 819 or protected.intersection(members):
        raise RuntimeError("PPE2 diagnostic crosses the protected test split")
    indices = np.asarray([int(member[1:]) - 1 for member in members], dtype=np.int64)
    unit_path = Path(config["prior"]["design_root"]) / "sobol18_1024_unit.txt"
    if sha256_file(unit_path) != config["prior"]["expected_source_hashes"][unit_path.name]:
        raise RuntimeError("PPE2 original design unit identity changed")
    design_unit = np.loadtxt(unit_path, dtype=np.float64)[indices]
    dataset_path = (Path(config["surrogate"]["snapshot_root"]) / "sites"
                    / posterior.site / "input_data_v1.nc")
    with Dataset(str(dataset_path), "r") as dataset:
        if str(dataset.getncattr("site")) != posterior.site:
            raise RuntimeError("PPE2 development ELM site identity mismatch")
        sr_means = np.empty(len(indices), dtype=np.float64)
        for start in range(0, len(indices), 16):
            block = indices[start:start + 16]
            sr_means[start:start + len(block)] = np.mean(
                np.asarray(dataset.variables["SR"][block, posterior.start:posterior.end],
                           dtype=np.float64), axis=1)
        if not np.all(np.isfinite(sr_means)):
            raise RuntimeError("PPE2 development ELM SR ranking is nonfinite")
        order = np.lexsort((indices, sr_means))
        selected_positions = np.r_[order[:16], order[-16:][::-1]]
        selected_indices = indices[selected_positions]
        elm = {"gpp": [], "sr": [], "stocks_full": []}
        for member_index in selected_indices:
            gpp_hourly = np.asarray(
                dataset.variables["GPP"][int(member_index), posterior.start:posterior.end],
                dtype=np.float64)
            sr_hourly = np.asarray(
                dataset.variables["SR"][int(member_index), posterior.start:posterior.end],
                dtype=np.float64)
            elm["gpp"].append(posterior.gpp_operator.aggregate_predictions(
                gpp_hourly, posterior.start))
            elm["sr"].append(posterior.sr_operator.aggregate_predictions(
                sr_hourly, posterior.start))
            elm["stocks_full"].append([
                float(dataset.variables["TOTSOMC"][int(member_index)]),
                float(dataset.variables["TOTSOMN"][int(member_index)]),
            ])
    vectors = np.asarray(posterior.prior.inverse_unit(design_unit[selected_positions]),
                         dtype=np.float64)
    if vectors.shape != (32, 18) or not np.all(posterior.prior.support_mask(vectors)):
        raise RuntimeError("PPE2 selected development vectors violate original prior")
    predicted = predict_unique(posterior, [{"physical": row.tolist()} for row in vectors])
    elm_values = {key: np.asarray(value, dtype=np.float64) for key, value in elm.items()}
    if (not all(np.all(np.isfinite(value)) for value in elm_values.values())
            or np.any(elm_values["stocks_full"] <= 0)):
        raise RuntimeError("PPE2 existing ELM comparison output is invalid")
    rows = []
    for position, member_index in enumerate(selected_indices):
        flux = {}
        for name in ("gpp", "sr"):
            difference = predicted[name][position] - elm_values[name][position]
            flux[name] = {"rmse": float(np.sqrt(np.mean(np.square(difference)))),
                          "signed_bias": float(np.mean(difference)),
                          "surrogate_rmse_reference": float(getattr(
                              posterior, f"{name}_operator").surrogate_rmse)}
        rows.append({
            "member_id": members[int(selected_positions[position])],
            "original_design_row_1_based": int(member_index) + 1,
            "selection_tail": "low_SR" if position < 16 else "high_SR",
            "existing_ELM_mean_SR": float(sr_means[int(selected_positions[position])]),
            "prior_unit": design_unit[int(selected_positions[position])].tolist(),
            "surrogate_vs_existing_ELM_flux": flux,
            "surrogate_vs_existing_ELM_stock_relative_error": (
                predicted["stocks_full"][position] /
                elm_values["stocks_full"][position] - 1.0).tolist(),
        })
    chosen_ids = list(dict.fromkeys(
        [selection["site_balanced_winner"]]
        + [identifier for family in selection["family_selection"]
           for identifier in family["representatives"]]))
    by_id = {row["candidate_id"]: row for row in candidates}
    distances = []
    for identifier in chosen_ids:
        unit = np.asarray(by_id[identifier]["unit"], dtype=np.float64)
        distance = np.sqrt(np.mean(np.square(design_unit - unit[None, :]), axis=1))
        nearest = int(np.argmin(distance))
        distances.append({"candidate_id": identifier,
                          "nearest_development_member_id": members[nearest],
                          "prior_unit_rms_distance": float(distance[nearest])})
    return {
        "schema": "mcmc-ppe2-development-domain-diagnostic-v1",
        "site": posterior.site,
        "selection_rule": "16_lowest_and_16_highest_full_window_mean_ELM_SR_among_819_development_members;ties_original_row",
        "split_sha256": config["surrogate"]["split_sha256"],
        "snapshot_sha256": config["surrogate"]["snapshot_sha256"],
        "design_unit_sha256": config["prior"]["expected_source_hashes"][unit_path.name],
        "existing_ELM_source": str(dataset_path),
        "surrogate_release_manifest_sha256": config["surrogate"]["release_manifest_sha256"],
        "members": rows, "selected_candidate_nearest_development": distances,
        "surrogate_vector_evaluations": 32,
        "interpretation": "bounded_development_domain_diagnostic_no_retraining_or_extrapolation_filter",
    }


def equivalence_pairs(candidates: list[dict[str, Any]], predictions: dict[str, np.ndarray],
                      metrics: dict[str, np.ndarray], selection: dict[str, Any],
                      posterior: Any) -> list[dict[str, Any]]:
    id_to_index = {row["candidate_id"]: index for index, row in enumerate(candidates)}
    chosen = list(dict.fromkeys(
        candidate_id for family in selection["family_selection"]
        for candidate_id in family["representatives"]))
    if not chosen:
        chosen = [selection["site_balanced_winner"]]
    output = []
    sigma = {name: np.sqrt(np.square(getattr(posterior, f"{name}_operator").observation_sigma)
                           + getattr(posterior, f"{name}_operator").surrogate_rmse ** 2)
             for name in ("gpp", "sr")}
    covariance = posterior.observations.soil_cn.covariance_by_cv[posterior.cn_observation_cv]
    inverse = np.linalg.inv(covariance)
    for first_position, first_id in enumerate(chosen):
        first = id_to_index[first_id]
        for second_id in chosen[first_position+1:]:
            second = id_to_index[second_id]
            parameter_distance = float(np.sqrt(np.mean((
                np.asarray(candidates[first]["unit"]) - np.asarray(candidates[second]["unit"])) ** 2)))
            flux_distance = {name: float(np.sqrt(np.mean(np.square(
                (predictions[name][first] - predictions[name][second]) / sigma[name]))))
                for name in ("gpp", "sr")}
            log_stock_difference = np.log(predictions["stocks_depth"][first]
                                          / predictions["stocks_depth"][second])
            cn_distance = float(np.sqrt(log_stock_difference @ inverse @ log_stock_difference))
            if parameter_distance < 0.10:
                category = "unresolved_parameter_separation"
            elif (max(flux_distance.values()) <= 0.5 and cn_distance <= 1):
                category = "full_selected_pair_equivalence"
            elif min(flux_distance.values()) <= 0.5 or cn_distance <= 1:
                category = "partial_selected_pair_equivalence"
            else:
                category = "materially_different_predictions"
            output.append({"first": first_id, "second": second_id,
                           "parameter_rms_prior_unit": parameter_distance,
                           "gpp_rms_marginal_sigma": flux_distance["gpp"],
                           "sr_rms_marginal_sigma": flux_distance["sr"],
                           "joint_cn_predictive_mahalanobis": cn_distance,
                           "category": category})
    return output


def parameter_ranges(candidates: list[dict[str, Any]], selection: dict[str, Any],
                     metrics: dict[str, np.ndarray], sobol: dict[str, np.ndarray],
                     names: tuple[str, ...]) -> dict[str, Any]:
    unit = np.asarray([row["unit"] for row in candidates], dtype=np.float64)
    physical = np.asarray([row["physical"] for row in candidates], dtype=np.float64)
    prior_unit = sobol["unit"]
    prior_physical = sobol["physical"]
    balance = np.asarray(selection["balance_score"])
    top_count = max(1, math.ceil(0.20 * len(candidates)))
    best = np.lexsort((np.arange(len(candidates)), balance))[:top_count]
    selected_ids = list(dict.fromkeys(
        candidate_id for family in selection["family_selection"]
        for candidate_id in family["representatives"]))
    if not selected_ids:
        selected_ids = [selection["site_balanced_winner"]]
    id_to_index = {row["candidate_id"]: index for index, row in enumerate(candidates)}
    selected = np.asarray([id_to_index[value] for value in selected_ids], dtype=np.int64)
    def describe(matrix: np.ndarray) -> dict[str, list[float]]:
        return {"minimum": np.min(matrix, axis=0).tolist(),
                "q25": np.quantile(matrix, .25, axis=0).tolist(),
                "median": np.quantile(matrix, .50, axis=0).tolist(),
                "q75": np.quantile(matrix, .75, axis=0).tolist(),
                "maximum": np.max(matrix, axis=0).tolist()}
    prior_iqr = np.subtract(*np.quantile(prior_unit, [.75, .25], axis=0))
    selected_iqr = np.subtract(*np.quantile(unit[selected], [.75, .25], axis=0))
    return {"parameter_names": list(names), "counts": {"sobol": len(prior_unit),
              "explored": len(unit), "best_20_percent": len(best), "selected": len(selected)},
            "prior_unit": {"sobol": describe(prior_unit), "explored": describe(unit),
                           "best_20_percent": describe(unit[best]), "selected": describe(unit[selected])},
            "physical": {"sobol": describe(prior_physical), "explored": describe(physical),
                         "best_20_percent": describe(physical[best]), "selected": describe(physical[selected])},
            "candidate_range_restriction": (1.0 - selected_iqr / prior_iqr).tolist(),
            "restriction_interpretation": "descriptive_candidate_range_not_posterior_identifiability"}


def compensation_summary(candidates: list[dict[str, Any]],
                         families: dict[str, Any], sobol: dict[str, np.ndarray],
                         names: tuple[str, ...]) -> dict[str, Any]:
    pairs = [("k_s3", "k_s4"), ("k_s1", "rf_s1s2"), ("k_s2", "rf_s2s3"),
             ("k_s3", "rf_s3s4"), ("k_frag", "k_l1"), ("k_frag", "k_l2"),
             ("k_frag", "k_l3")]
    traits = ("act25", "leaf_long", "leafcn", "frootcn")
    rates_and_fractions = ("k_l1", "k_l2", "k_l3", "k_s1", "k_s2", "k_s3", "k_s4",
                           "k_frag", "rf_s1s2", "rf_s2s3", "rf_s3s4")
    pairs.extend((trait, other) for trait in traits for other in rates_and_fractions)
    explored = np.asarray([row["physical"] for row in candidates], dtype=np.float64)
    prior = np.asarray(sobol["physical"], dtype=np.float64)
    assignments = np.asarray(families["assignment"], dtype=object)
    index = {name: position for position, name in enumerate(names)}
    output = []
    def finite_spearman(first: np.ndarray, second: np.ndarray) -> float | None:
        value = float(spearmanr(first, second).statistic)
        return value if np.isfinite(value) else None
    for first, second in pairs:
        i, j = index[first], index[second]
        original = finite_spearman(prior[:, i], prior[:, j])
        current = finite_spearman(explored[:, i], explored[:, j])
        within = {}
        for family in families["families"]:
            subset = assignments == family["family"]
            within[str(family["family"])] = (finite_spearman(explored[subset, i],
                                                               explored[subset, j])
                                              if int(np.sum(subset)) >= 3 else None)
        output.append({"x": first, "y": second, "sobol_spearman": original,
                       "explored_spearman": current, "within_family_spearman": within})
    return {"pairs": output, "interpretation": "candidate_compensation_not_demonstrated_causality"}


def stoichiometry_summary(candidates: list[dict[str, Any]], metrics: dict[str, np.ndarray],
                          families: dict[str, Any], selection: dict[str, Any]) -> dict[str, Any]:
    assignment = np.asarray(families["assignment"], dtype=object)
    balance = np.asarray(selection["balance_score"])
    threshold = float(np.quantile(balance, .20))
    competitive = balance <= threshold
    family_results = []
    for family in families["families"]:
        mask = (assignment == family["family"]) & competitive
        family_results.append({"family": family["family"], "competitive_count": int(np.sum(mask)),
            "median_log_cn_ratio_error": float(np.median(metrics["log_cn_ratio_error"][mask]))
            if np.any(mask) else None,
            "median_joint_q": float(np.median(metrics["joint_cn_mahalanobis_q"][mask]))
            if np.any(mask) else None})
    return {"observed_cn_ratio": float(metrics["observed_cn_ratio"]),
            "competitive_balance_threshold": threshold,
            "competitive_family_results": family_results,
            "persistent_stoichiometric_discrepancy_requires_across_family_comparison": True}
