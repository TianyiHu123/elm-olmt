"""Identity-bound configuration for reusable three-stage calibration stages.

The historical PPE1 schema remains frozen. Generalized scientific settings use
the validated v2 schema and registered adapter/coordinate implementations.
"""
from __future__ import annotations

import json
import hashlib
from pathlib import Path
import subprocess
from typing import Any

from .mcmc_prior import PPE1
from .mcmc_three_stage_artifacts import sha256_file
from .mcmc_three_stage_likelihood import FixedLikelihoodTarget
from .mcmc_three_stage_observations import ObservationReleaseConfig, SITES
from .mcmc_three_stage_posterior import ThreeStagePosterior, load_three_stage_posterior
from .mcmc_three_stage_release import CONFIG_SCHEMA, IMPLEMENTATION_ID, ThreeStageReleaseConfig
from .mcmc_three_stage_sampler_geometry import BOUNDARY_COORDINATE_SYSTEM_ID


SCHEMA = "mcmc-calibration-ppe1-production-v1"
REPO = Path("/xdisk/chopinsong/tianyihu/elm-olmt-mcmc")
CURRENT_PLAN_SHA256 = "c3fdf7b8cd9ee4e158b4221056a6d673d0d3a4d1e5e43ee329d18be38d12aea8"
HISTORICAL_PLAN_SHA256 = "73b4771779f0fc8e5c74123aa25c4ff061770b3825f40f9017633e9daeae59f8"
HISTORICAL_PLAN_COMMIT = "124e8385546530d3a18eca3662c4b9e46db9bed8"
PLAN_PATH = "development/mcmc_optimization/MCMC_OPTIMIZATION_PLAN.md"
SOURCE_FILES = {
    "ppe1_parameter_sha256": ("ppe1_root", "NEON_ppe_vertc_parmfile"),
    "ppe1_generator_sha256": ("ppe1_root", "generate_scramble_sobol.py"),
    "ppe1_metadata_sha256": ("ppe1_root", "sobol18_1024_meta.json"),
    "surrogate_release_manifest_sha256": ("surrogate_release_root", "release_manifest.json"),
    "surrogate_parameter_constraints_sha256": ("surrogate_release_root", "interface/parameter_constraints.json"),
    "uncertainty_handoff_sha256": ("uncertainty_root", "uncertainty_handoff.json"),
    "uncertainty_manifest_sha256": ("uncertainty_root", "products_manifest.json"),
    "uncertainty_validation_sha256": ("uncertainty_root", "final_validation_report.json"),
    "snapshot_sha256": ("snapshot_root", "manifests/dataset_snapshot_r0001.json"),
    "member_split_sha256": ("snapshot_root", "splits/member_split_1024_v1.json"),
}


def _read(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"configuration is not an object: {path}")
    return value


def _check_hash(path: Path, expected: str, label: str) -> None:
    if sha256_file(path) != expected:
        raise ValueError(f"{label} SHA-256 mismatch: {path}")


def _check_legacy_plan_identity(configured_sha256: str) -> None:
    """Bind the historical schema to its archived plan and approved successor."""
    if configured_sha256 != HISTORICAL_PLAN_SHA256:
        _check_hash(REPO / PLAN_PATH, configured_sha256, "campaign plan")
        return
    _check_hash(REPO / PLAN_PATH, CURRENT_PLAN_SHA256, "current campaign plan")
    archived = subprocess.run(
        ["git", "show", f"{HISTORICAL_PLAN_COMMIT}:{PLAN_PATH}"],
        cwd=REPO, check=True, capture_output=True,
    ).stdout
    if hashlib.sha256(archived).hexdigest() != HISTORICAL_PLAN_SHA256:
        raise ValueError("historical PPE1 campaign-plan archive identity mismatch")


def load_config(path: Path | str) -> dict[str, Any]:
    """Validate frozen release identities before any scientific prediction."""
    config = _read(Path(path))
    from .mcmc_calibration_config_v2 import SCHEMA as GENERAL_SCHEMA, load_config as load_general
    if config.get("schema") == GENERAL_SCHEMA:
        return load_general(path)
    if config.get("schema") != SCHEMA:
        raise ValueError("unsupported calibration configuration schema")
    if config.get("repository_root") != str(REPO) or REPO.resolve() != REPO:
        raise ValueError("calibration repository identity mismatch")
    if config.get("prior_id") != PPE1 or config.get("release_id") != "release_0001":
        raise ValueError("current calibration release supports only PPE1 release_0001")
    if config.get("observation_release_id") != "release_0002":
        raise ValueError("current calibration requires observation release_0002")
    if config.get("coordinate_system_id") != BOUNDARY_COORDINATE_SYSTEM_ID:
        raise ValueError("calibration sampling-coordinate identity mismatch")
    if (config.get("window") != [720, 61320] or config.get("member_chunk") != 16
            or config.get("gpp_resolution") != "daily"
            or config.get("sr_resolution") != "daily"
            or config.get("cn_observation_cv") != 0.30):
        raise ValueError("frozen PPE1 likelihood configuration mismatch")
    if config.get("sobol_count") != 2048 or config.get("walkers") != 64 or config.get("populations") != 6:
        raise ValueError("calibration inventory/population contract mismatch")
    sites = config.get("sites")
    if not isinstance(sites, list) or len(sites) != len(set(sites)) or not sites:
        raise ValueError("invalid or duplicate configured sites")
    if any(site not in SITES for site in sites):
        raise ValueError("configured site is not supported by the validated release")
    indices = config.get("site_indices", {})
    if set(indices) != set(sites) or any(not isinstance(indices[s], int) for s in sites):
        raise ValueError("site-index configuration mismatch")
    _check_legacy_plan_identity(config["plan_sha256"])
    scientific_path = REPO / config["scientific_inputs"]
    _check_hash(scientific_path, config["scientific_inputs_sha256"], "scientific inventory")
    scientific = _read(scientific_path)
    if scientific.get("prior_id") != PPE1 or scientific.get("full_window_start") != 720 \
            or scientific.get("full_window_end") != 61320:
        raise ValueError("scientific inventory schema mismatch")
    for key, (root_key, relative) in SOURCE_FILES.items():
        _check_hash(Path(scientific[root_key]) / relative, scientific[key], key)
    _check_hash(Path(scientific["surrogate_release_root"]).parent / "catalog.json",
                scientific["surrogate_catalog_sha256"], "surrogate catalog")
    _check_hash(Path(scientific["snapshot_root"]) / "splits/member_split_1024_v1.json",
                scientific["member_split_sha256"], "development split")
    selection_path = Path(config["observation_selection"])
    _check_hash(selection_path, config["observation_selection_sha256"], "observation selector")
    selected = _read(selection_path)
    if (selected.get("release_id") != "release_0002"
            or selected.get("snapshot_root") != scientific["snapshot_root"]
            or selected.get("snapshot_sha256") != scientific["snapshot_sha256"]):
        raise ValueError("observation selector is incompatible with scientific inventory")
    for name, key in (("catalog.json", "catalog_sha256"),
                      ("release_manifest.json", "release_manifest_sha256"),
                      ("validation_report.json", "validation_report_sha256")):
        _check_hash(Path(selected["release_root"]) / name, selected[key], f"observation {name}")
    config["_scientific"] = scientific
    config["_observation_selection"] = selected
    return config


def build_posterior(config: dict[str, Any], site: str,
                    target: FixedLikelihoodTarget | None = None) -> ThreeStagePosterior:
    """Construct the validated target-free forward model and fixed site likelihood."""
    from .mcmc_calibration_config_v2 import SCHEMA as GENERAL_SCHEMA, build_posterior as build_general
    if config.get("schema") == GENERAL_SCHEMA:
        return build_general(config, site, target)
    if site not in config["sites"]:
        raise ValueError("site is not declared in calibration configuration")
    scientific = config["_scientific"]
    selected = config["_observation_selection"]
    release = ThreeStageReleaseConfig(
        schema=CONFIG_SCHEMA, implementation_id=IMPLEMENTATION_ID,
        prior_id=PPE1, release_id="release_0001",
        release_root=Path(scientific["surrogate_release_root"]),
        snapshot_root=Path(scientific["snapshot_root"]),
        uncertainty_root=Path(scientific["uncertainty_root"]),
        uncertainty_handoff_sha256=scientific["uncertainty_handoff_sha256"],
        uncertainty_manifest_sha256=scientific["uncertainty_manifest_sha256"],
        uncertainty_validation_sha256=scientific["uncertainty_validation_sha256"],
        source_file=Path(scientific["surrogate_source_file"]),
        release_manifest_sha256=scientific["surrogate_release_manifest_sha256"],
        catalog_sha256=scientific["surrogate_catalog_sha256"],
        snapshot_sha256=scientific["snapshot_sha256"],
    )
    observation = ObservationReleaseConfig(
        schema=selected["schema"], release_root=Path(selected["release_root"]),
        release_id=selected["release_id"], snapshot_root=Path(selected["snapshot_root"]),
        catalog_sha256=selected["catalog_sha256"],
        release_manifest_sha256=selected["release_manifest_sha256"],
        validation_report_sha256=selected["validation_report_sha256"],
        snapshot_sha256=selected["snapshot_sha256"],
    )
    return load_three_stage_posterior(
        site=site, prior_id=PPE1, prior_root=scientific["ppe1_root"],
        surrogate_release=release, observation_release=observation,
        gpp_resolution="daily", sr_resolution="daily", cn_observation_cv=.30,
        include_cn=True, start=720, end=61320, member_chunk=16,
        sampling_coordinate_system=BOUNDARY_COORDINATE_SYSTEM_ID,
        likelihood_target=target,
    )
