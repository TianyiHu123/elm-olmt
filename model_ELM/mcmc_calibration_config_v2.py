"""Validated scientific configuration for the reusable four-site calibration path.

The registered algorithms determine behavior. Product names, paths, sites and
fingerprints are data supplied by this configuration, not dispatch switches.
"""
from __future__ import annotations

from dataclasses import fields
import json
from pathlib import Path
from typing import Any

from .mcmc_general_coupled_adapter import (
    GeneralCoupledReleaseConfig, REGISTERED_IMPLEMENTATIONS,
    SCHEMA as GENERAL_ADAPTER_SCHEMA,
)
from .mcmc_prior import EXPECTED_FILE_HASHES, PARAMETER_NAMES, PPE2, Prior18
from .mcmc_three_stage_artifacts import sha256_file
from .mcmc_three_stage_likelihood import FixedLikelihoodTarget
from .mcmc_three_stage_observations import (
    GENERAL_CONFIG_SCHEMA as GENERAL_OBSERVATION_SCHEMA,
    ObservationReleaseConfig,
)
from .mcmc_three_stage_posterior import ThreeStagePosterior, load_three_stage_posterior
from .mcmc_three_stage_sampler_geometry import load_sampling_geometry


SCHEMA = "mcmc-calibration-scientific-config-v2"
REPO = Path("/xdisk/chopinsong/tianyihu/elm-olmt-mcmc")
SCIENTIFIC_KEYS = frozenset({
    "schema", "repository_root", "plan_sha256", "runtime_root", "run_kind",
    "prior", "surrogate", "observation", "coordinate", "sites", "site_indices",
    "inference_windows", "calendar", "history_hours", "member_chunk",
    "gpp_resolution", "sr_resolution", "cn_observation_cv", "include_cn",
})
RUNTIME_KEYS = frozenset({
    "sobol_count", "sobol_seed_base", "original_ppe_sobol_seed",
    "population_seed_base", "sampler_seed_base", "walkers", "populations",
    "steps", "checkpoints", "retained_steps", "best_state_max",
    "transfer_max_per_source", "cross_site_evaluation_pairs", "maximum_non_mcmc_planned",
    "maximum_non_mcmc_retry", "maximum_non_mcmc_total",
    "maximum_fixture_proposals_planned", "maximum_fixture_proposals_retry",
    "maximum_production_proposals_planned", "planned_submissions",
    "shared_retry_submissions", "maximum_submissions", "storage_cap_bytes",
    "account", "partition", "qos", "cpus_per_task", "memory_derived_gb",
    "monitor_seconds", "source_score_tolerance", "prediction_tolerance",
    "flux_prediction_tolerance", "ranking_tie_absolute", "target_slots",
    "production_authority_id", "iteration_id", "numerical_library_threads",
    "maximum_production_proposals_retry", "maximum_production_proposals_total",
    "maximum_production_leaf_retries", "scientific_reference_path",
    "scientific_reference_sha256", "runtime_contract_path",
    "runtime_contract_sha256",
})
PRIOR_KEYS = frozenset({"prior_id", "design_root", "expected_source_hashes"})
COORDINATE_KEYS = frozenset({"coordinate_system_id", "numerical_policy_sha256"})
FIXTURE_VALUES: dict[str, Any] = {
    "sobol_count": 1024, "sobol_seed_base": 140000,
    "original_ppe_sobol_seed": 2026, "population_seed_base": 141000,
    "sampler_seed_base": 142000, "walkers": 64, "populations": 2,
    "steps": 8, "checkpoints": [4, 8], "retained_steps": [5, 6, 7, 8],
    "best_state_max": 16, "transfer_max_per_source": 3,
    "target_slots": {"adaptive_l1_or_l0": 0, "W8": 1},
    "maximum_non_mcmc_planned": 15000, "maximum_non_mcmc_retry": 15000,
    "maximum_non_mcmc_total": 30000,
    "maximum_fixture_proposals_planned": 16384,
    "maximum_fixture_proposals_retry": 16384,
    "maximum_production_proposals_planned": 0,
    "planned_submissions": 11, "shared_retry_submissions": 10,
    "maximum_submissions": 21, "storage_cap_bytes": 17179869184,
    "account": "chopinsong", "partition": "standard",
    "qos": "qual_qos_chopinsong", "cpus_per_task": 4,
    "memory_derived_gb": 20, "monitor_seconds": 300,
    "source_score_tolerance": {
        "flux_and_physical_absolute": 5e-5,
        "prior_and_cn_absolute": 1e-10,
        "component_sum_absolute": 1e-9,
    },
    "prediction_tolerance": {"absolute": 1e-8, "relative": 1e-10},
    "flux_prediction_tolerance": {"absolute": 1e-5, "relative": 1e-10},
    "ranking_tie_absolute": 1e-4,
}


def _exact_keys(value: Any, required: frozenset[str], optional: frozenset[str] = frozenset(),
                *, label: str) -> dict[str, Any]:
    if not isinstance(value, dict) or not required.issubset(value) or set(value) - (required | optional):
        raise ValueError(f"{label} has missing or unsupported fields")
    return value


def _hash(path: Path, expected: str, label: str) -> None:
    if (not isinstance(expected, str) or len(expected) != 64
            or any(ch not in "0123456789abcdef" for ch in expected)
            or not path.is_file() or sha256_file(path) != expected):
        raise ValueError(f"{label} identity mismatch: {path}")


def _release_config(value: dict[str, Any]) -> GeneralCoupledReleaseConfig:
    names = frozenset(field.name for field in fields(GeneralCoupledReleaseConfig))
    row = _exact_keys(value, names, label="surrogate release")
    row = dict(row)
    for name in ("release_root", "snapshot_root", "uncertainty_root"):
        row[name] = Path(row[name])
    row["sites"] = tuple(row["sites"])
    row["site_windows"] = {site: tuple(window) for site, window in row["site_windows"].items()}
    return GeneralCoupledReleaseConfig(**row)


def _observation_config(value: dict[str, Any]) -> ObservationReleaseConfig:
    required = frozenset({
        "schema", "release_root", "snapshot_root", "catalog_sha256",
        "release_manifest_sha256", "validation_report_sha256", "snapshot_sha256",
        "release_id", "sites", "prior_id", "surrogate_release_manifest_sha256",
    })
    names = frozenset(field.name for field in fields(ObservationReleaseConfig))
    row = dict(_exact_keys(value, required, names - required, label="observation release"))
    row["release_root"] = Path(row["release_root"])
    row["snapshot_root"] = Path(row["snapshot_root"])
    row["sites"] = tuple(row["sites"])
    return ObservationReleaseConfig(**row)


def _validate_runtime(config: dict[str, Any]) -> None:
    for name in (
        "sobol_count", "sobol_seed_base", "original_ppe_sobol_seed",
        "population_seed_base", "sampler_seed_base", "walkers", "populations",
        "steps", "best_state_max", "transfer_max_per_source",
        "maximum_non_mcmc_planned", "maximum_non_mcmc_retry",
        "maximum_non_mcmc_total", "maximum_fixture_proposals_planned",
        "maximum_fixture_proposals_retry", "maximum_production_proposals_planned",
        "maximum_production_proposals_retry", "maximum_production_proposals_total",
        "maximum_production_leaf_retries", "numerical_library_threads",
        "planned_submissions", "shared_retry_submissions", "maximum_submissions",
        "storage_cap_bytes", "cpus_per_task", "memory_derived_gb", "monitor_seconds",
    ):
        if name in config and (type(config[name]) is not int or config[name] < 0):
            raise ValueError(f"invalid runtime count or limit: {name}")
    if (config.get("transfer_max_per_source", 0) < 1
            or config.get("sobol_count", 0) < 1
            or config["sobol_count"] & (config["sobol_count"] - 1)
            or config.get("populations", 0) < 1
            or config.get("walkers", 0) < 1
            or config.get("steps", 0) < 1):
        raise ValueError("invalid calibration inventory, population or transfer count")
    for name in ("source_score_tolerance", "prediction_tolerance",
                 "flux_prediction_tolerance"):
        if name in config and (
            not isinstance(config[name], dict)
            or set(config[name]) != set(FIXTURE_VALUES[name])
            or any(type(config[name][key]) not in (int, float)
                   or not 0 < config[name][key] <= FIXTURE_VALUES[name][key]
                   for key in FIXTURE_VALUES[name])
        ):
            raise ValueError(f"unsupported or weakened numerical tolerance: {name}")
    if ("ranking_tie_absolute" in config
            and (type(config["ranking_tie_absolute"]) not in (int, float)
                 or not 0 < config["ranking_tie_absolute"] <= 1e-4)):
        raise ValueError("unsupported ranking tie tolerance")
    pairs = config.get("cross_site_evaluation_pairs")
    if pairs is not None:
        sites = set(config["sites"])
        if (not isinstance(pairs, list)
                or any(not isinstance(pair, list) or len(pair) != 2
                       or pair[0] not in sites or pair[1] not in sites
                       or pair[0] == pair[1] for pair in pairs)
                or len({tuple(pair) for pair in pairs}) != len(pairs)):
            raise ValueError("invalid configured cross-site evaluation pairs")
    if config["run_kind"] == "integration_validation_fixture":
        if (any(config.get(name) != expected for name, expected in FIXTURE_VALUES.items())
                or config.get("production_authority_id") not in (None, "")
                or config["gpp_resolution"] != "daily"
                or config["sr_resolution"] != "daily"
                or config["cn_observation_cv"] != 0.30
                or config["member_chunk"] != 16
                or any(config["site_indices"][site] != {
                    "ABBY": 0, "JERC": 1, "OSBS": 2, "SOAP": 3,
                }[site] for site in config["sites"])
                or any(config["inference_windows"][site] != [720, 61320]
                       for site in config["sites"])):
            raise ValueError("Iter014 validation fixture differs from approved finite contract")
    else:
        if (not isinstance(config.get("production_authority_id"), str)
                or not config["production_authority_id"].strip()
                or not isinstance(config.get("iteration_id"), str)
                or not config["iteration_id"].strip()
                or config.get("maximum_production_proposals_planned", 0) <= 0
                or config.get("populations", 0) < 6
                or config.get("steps", 0) <= 8):
            raise ValueError("production run lacks separate authority or full production settings")
        for name in ("maximum_non_mcmc_planned", "maximum_non_mcmc_retry",
                     "maximum_non_mcmc_total", "maximum_fixture_proposals_planned",
                     "maximum_fixture_proposals_retry", "planned_submissions",
                     "shared_retry_submissions", "maximum_submissions",
                     "maximum_production_proposals_retry",
                     "maximum_production_proposals_total",
                     "maximum_production_leaf_retries", "numerical_library_threads"):
            if name not in config:
                raise ValueError(f"production runtime limit missing: {name}")
        if (not isinstance(config.get("scientific_reference_path"), str)
                or not isinstance(config.get("scientific_reference_sha256"), str)):
            raise ValueError("production scientific reference is missing")
        reference_path = Path(config["scientific_reference_path"])
        _hash(reference_path, config["scientific_reference_sha256"],
              "approved scientific reference")
        reference = json.loads(reference_path.read_text(encoding="utf-8"))
        for field in ("prior", "surrogate", "observation", "coordinate",
                      "sites", "site_indices", "inference_windows", "calendar",
                      "history_hours", "member_chunk", "gpp_resolution",
                      "sr_resolution", "cn_observation_cv", "include_cn",
                      "source_score_tolerance", "prediction_tolerance",
                      "flux_prediction_tolerance", "ranking_tie_absolute"):
            if config.get(field) != reference.get(field):
                raise ValueError(f"production {field} differs from reviewed scientific reference")
        if (not isinstance(config.get("runtime_contract_path"), str)
                or not isinstance(config.get("runtime_contract_sha256"), str)):
            raise ValueError("production runtime contract is missing")
        contract_path = Path(config["runtime_contract_path"])
        _hash(contract_path, config["runtime_contract_sha256"],
              "approved runtime contract")
        contract = json.loads(contract_path.read_text(encoding="utf-8"))
        runtime_fields = (
            "runtime_root", "run_kind", "production_authority_id", "iteration_id",
            "sobol_count", "sobol_seed_base", "original_ppe_sobol_seed",
            "population_seed_base", "sampler_seed_base", "walkers", "populations",
            "steps", "checkpoints", "retained_steps", "best_state_max",
            "target_slots", "transfer_max_per_source",
            "cross_site_evaluation_pairs",
            "maximum_non_mcmc_planned", "maximum_non_mcmc_retry",
            "maximum_non_mcmc_total", "maximum_fixture_proposals_planned",
            "maximum_fixture_proposals_retry", "maximum_production_proposals_planned",
            "maximum_production_proposals_retry", "maximum_production_proposals_total",
            "maximum_production_leaf_retries", "planned_submissions",
            "shared_retry_submissions", "maximum_submissions", "storage_cap_bytes",
            "account", "partition", "qos", "cpus_per_task", "memory_derived_gb",
            "monitor_seconds", "numerical_library_threads",
        )
        if set(contract) != {"schema", *runtime_fields} \
                or contract.get("schema") != "mcmc-approved-runtime-contract-v1" \
                or any(config.get(name) != contract[name] for name in runtime_fields):
            raise ValueError("production configuration differs from approved runtime contract")
        if (config["maximum_non_mcmc_planned"] + config["maximum_non_mcmc_retry"]
                > config["maximum_non_mcmc_total"]
                or config["planned_submissions"] + config["shared_retry_submissions"]
                > config["maximum_submissions"]
                or config["numerical_library_threads"] < 1
                or config["numerical_library_threads"] > config["cpus_per_task"]
                or config["maximum_production_proposals_planned"]
                   != len(config["sites"]) * 2 * config["populations"]
                      * config["walkers"] * config["steps"]
                or config["maximum_production_leaf_retries"]
                   * config["walkers"] * config["steps"]
                   != config["maximum_production_proposals_retry"]
                or config["maximum_production_proposals_planned"]
                   + config["maximum_production_proposals_retry"]
                   != config["maximum_production_proposals_total"]
                or not isinstance(config["checkpoints"], list)
                or not config["checkpoints"]
                or any(type(step) is not int or step <= 0
                       for step in config["checkpoints"])
                or sorted(set(config["checkpoints"])) != config["checkpoints"]
                or config["checkpoints"] != [
                    config["checkpoints"][0] * (index + 1)
                    for index in range(len(config["checkpoints"]))]
                or config["checkpoints"][-1] != config["steps"]
                or len(config["sites"]) * 2 * 2 * config["walkers"] * 8
                   != config["maximum_fixture_proposals_planned"]):
            raise ValueError("production runtime budgets are inconsistent")


def load_config(path: Path | str) -> dict[str, Any]:
    """Validate one complete scientific/run identity before model construction."""
    config = json.loads(Path(path).read_text(encoding="utf-8"))
    _exact_keys(config, SCIENTIFIC_KEYS, RUNTIME_KEYS, label="calibration configuration")
    if config["schema"] != SCHEMA or config["repository_root"] != str(REPO) or REPO.resolve() != REPO:
        raise ValueError("unsupported calibration schema or repository identity")
    _hash(REPO / "development/mcmc_optimization/MCMC_OPTIMIZATION_PLAN.md",
          config["plan_sha256"], "campaign plan")
    if config["run_kind"] not in ("integration_validation_fixture", "production"):
        raise ValueError("unclassified calibration run kind")
    runtime_root = Path(config["runtime_root"])
    if not runtime_root.is_absolute() or not runtime_root.is_dir():
        raise ValueError("calibration runtime root missing")
    prior_row = _exact_keys(config["prior"], PRIOR_KEYS, label="physical prior")
    prior_id = prior_row["prior_id"]
    if prior_id != PPE2:
        raise ValueError("v2 generalized adapter requires the registered PPE2 physical prior")
    source_hashes = prior_row["expected_source_hashes"]
    if source_hashes != EXPECTED_FILE_HASHES[prior_id]:
        raise ValueError("configured prior source inventory differs from registered prior")
    prior_root = Path(prior_row["design_root"])
    for name, expected in source_hashes.items():
        _hash(prior_root / name, expected, f"prior source {name}")
    prior = Prior18.from_directory(prior_id, prior_root)
    if prior.names != PARAMETER_NAMES:
        raise ValueError("noncanonical physical parameter order")
    surrogate = _release_config(config["surrogate"])
    if (surrogate.schema != GENERAL_ADAPTER_SCHEMA
            or surrogate.implementation_id not in REGISTERED_IMPLEMENTATIONS
            or surrogate.prior_id != prior_id):
        raise ValueError("unregistered surrogate algorithm or prior")
    surrogate.validate(prior)
    observation = _observation_config(config["observation"])
    if (observation.schema != GENERAL_OBSERVATION_SCHEMA
            or observation.prior_id != prior_id
            or observation.snapshot_sha256 != surrogate.snapshot_sha256
            or observation.snapshot_root.resolve() != surrogate.snapshot_root.resolve()
            or observation.surrogate_release_manifest_sha256 != surrogate.release_manifest_sha256
            or observation.sites != surrogate.sites):
        raise ValueError("surrogate and observation scientific identities are incompatible")
    observation.validate()
    for name, expected in (
        ("catalog.json", observation.catalog_sha256),
        ("release_manifest.json", observation.release_manifest_sha256),
        ("validation_report.json", observation.validation_report_sha256),
    ):
        _hash(observation.release_root / name, expected, f"observation {name}")
    coordinate = _exact_keys(config["coordinate"], COORDINATE_KEYS,
                             label="sampling coordinate")
    geometry = load_sampling_geometry(
        prior, coordinate["coordinate_system_id"],
        numerical_policy_sha256=coordinate["numerical_policy_sha256"],
    )
    if geometry.coordinate_system_id != coordinate["coordinate_system_id"]:
        raise ValueError("coordinate implementation identity mismatch")
    sites = config["sites"]
    if (not isinstance(sites, list) or not sites or len(sites) != len(set(sites))
            or not set(sites).issubset(surrogate.sites)):
        raise ValueError("invalid active calibration sites")
    indices = config["site_indices"]
    if (not isinstance(indices, dict) or set(indices) != set(sites)
            or any(type(value) is not int or value < 0 for value in indices.values())
            or len(set(indices.values())) != len(indices)):
        raise ValueError("invalid or duplicate active site indices")
    windows = config["inference_windows"]
    if not isinstance(windows, dict) or set(windows) != set(sites):
        raise ValueError("active site inference windows missing")
    for site in sites:
        window = windows[site]
        source_window = surrogate.site_windows[site]
        if (not isinstance(window, list) or len(window) != 2
                or any(type(value) is not int for value in window)
                or not source_window[0] <= window[0] < window[1] <= source_window[1]):
            raise ValueError(f"{site} configured inference window is incompatible")
    if (config["calendar"] != "noleap" or config["history_hours"] != 720
            or type(config["member_chunk"]) is not int or config["member_chunk"] < 1
            or config["gpp_resolution"] not in ("hourly", "daily")
            or config["sr_resolution"] not in ("hourly", "daily")
            or config["cn_observation_cv"] not in (0.2, 0.3, 0.5)
            or type(config["include_cn"]) is not bool or not config["include_cn"]):
        raise ValueError("unsupported calendar, history or likelihood configuration")
    _validate_runtime(config)
    if config.get("walkers", 64) < 2 * len(PARAMETER_NAMES):
        raise ValueError("sampler walker count is insufficient for 18 dimensions")
    config["_validated_source_path"] = str(Path(path).resolve())
    config["_validated_source_sha256"] = sha256_file(Path(path))
    config["_scientific"] = {
        "prior_id": prior_id, "prior_root": str(prior_root),
        "surrogate_release_manifest_sha256": surrogate.release_manifest_sha256,
        "surrogate_catalog_sha256": surrogate.catalog_sha256,
        "snapshot_root": str(surrogate.snapshot_root),
        "snapshot_sha256": surrogate.snapshot_sha256,
        "observation_release_manifest_sha256": observation.release_manifest_sha256,
        "coordinate_system_id": coordinate["coordinate_system_id"],
        "coordinate_numerical_policy_sha256": coordinate["numerical_policy_sha256"],
    }
    return config


def build_posterior(config: dict[str, Any], site: str,
                    target: FixedLikelihoodTarget | None = None) -> ThreeStagePosterior:
    source = config.get("_validated_source_path")
    if (config.get("schema") != SCHEMA or not isinstance(source, str)
            or sha256_file(Path(source)) != config.get("_validated_source_sha256")):
        raise ValueError("unvalidated or modified calibration scientific configuration")
    verified = load_config(source)
    if config != verified or site not in verified["sites"]:
        raise ValueError("unvalidated calibration schema or site")
    surrogate = _release_config(verified["surrogate"])
    observation = _observation_config(verified["observation"])
    start, end = verified["inference_windows"][site]
    posterior = load_three_stage_posterior(
        site=site, prior_id=verified["prior"]["prior_id"],
        prior_root=verified["prior"]["design_root"],
        surrogate_release=surrogate, observation_release=observation,
        gpp_resolution=verified["gpp_resolution"], sr_resolution=verified["sr_resolution"],
        cn_observation_cv=verified["cn_observation_cv"], include_cn=verified["include_cn"],
        start=start, end=end, member_chunk=verified["member_chunk"],
        sampling_coordinate_system=verified["coordinate"]["coordinate_system_id"],
        coordinate_numerical_policy_sha256=verified["coordinate"]["numerical_policy_sha256"],
        likelihood_target=target,
    )
    posterior.scientific_configuration_sha256 = verified["_validated_source_sha256"]
    posterior.run_kind = verified["run_kind"]
    return posterior
