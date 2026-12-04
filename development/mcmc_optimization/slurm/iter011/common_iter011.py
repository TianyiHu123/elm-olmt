"""Frozen Iter011 source and target construction, with no historical plan replay."""
from __future__ import annotations

import json
import os
from pathlib import Path

from model_ELM.mcmc_prior import PPE1
from model_ELM.mcmc_three_stage_artifacts import sha256_file
from model_ELM.mcmc_three_stage_likelihood import FixedLikelihoodTarget
from model_ELM.mcmc_three_stage_observations import ObservationReleaseConfig
from model_ELM.mcmc_three_stage_posterior import load_three_stage_posterior
from model_ELM.mcmc_three_stage_release import (
    CONFIG_SCHEMA as RELEASE_CONFIG_SCHEMA, IMPLEMENTATION_ID,
    ThreeStageReleaseConfig,
)

REPO = Path("/xdisk/chopinsong/tianyihu/elm-olmt-mcmc")
HERE = REPO / "development/mcmc_optimization/slurm/iter011"
CONFIG = Path(os.environ.get("ITER011_CONFIG", str(HERE / "iter011_config.json")))
SITE_INDEX = {"ABBY": 0, "JERC": 1}
TARGET_INDEX = {"L0": 0, "L1": 1, "W4": 2, "W8": 3}


def require(condition: bool, label: str) -> None:
    if not condition:
        raise RuntimeError(f"Iter011 integrity failure: {label}")


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def settings() -> tuple[dict, dict, dict]:
    cfg = read_json(CONFIG)
    require(cfg["schema"] == "mcmc-optimization-iter011-config-v1", "config schema")
    require(cfg["sites"] == ["ABBY", "JERC"] and cfg["parameters"] == 18,
            "site and parameter scope")
    require(cfg["proposal_windows"] == [[2049, 2080], [2561, 2592],
            [3073, 3104], [4065, 4096]], "proposal window scope")
    require(cfg["maximum_non_mcmc_evaluations"] == sum(cfg[k] for k in (
        "maximum_sensitivity_evaluations", "maximum_reference_evaluations",
        "maximum_inventory_evaluations", "maximum_extra_science_evaluations",
        "maximum_preflight_evaluations", "maximum_retry_evaluations")) == 2500,
        "full-chain evaluation cap")
    require((cfg["account"], cfg["partition"], cfg["qos"]) ==
            ("chopinsong", "standard", "qual_qos_chopinsong"), "Slurm scope")
    require(cfg["source_replay_parity"] == {
        "flux_and_physical_absolute": 5e-5,
        "prior_and_cn_absolute": 1e-10,
        "component_sum_absolute": 1e-9,
        "authorization": "user_approved_iter011_bounded_numerical_recovery_2026-12-04",
    }, "separately approved source replay tolerance class")
    require(sha256_file(REPO / "development/mcmc_optimization/MCMC_OPTIMIZATION_PLAN.md")
            == cfg["plan_sha256"], "prospective plan identity")
    frozen = read_json(REPO / cfg["scientific_inputs"])
    # The Iter006 plan field is historical and must remain bound to that iteration.
    source_files = {
        "ppe1_parameter_sha256": Path(frozen["ppe1_root"]) / "NEON_ppe_vertc_parmfile",
        "ppe1_generator_sha256": Path(frozen["ppe1_root"]) / "generate_scramble_sobol.py",
        "ppe1_metadata_sha256": Path(frozen["ppe1_root"]) / "sobol18_1024_meta.json",
        "surrogate_release_manifest_sha256": Path(frozen["surrogate_release_root"]) / "release_manifest.json",
        "surrogate_catalog_sha256": Path(frozen["surrogate_release_root"]).parent / "catalog.json",
        "surrogate_parameter_constraints_sha256": Path(frozen["surrogate_release_root"]) / "interface/parameter_constraints.json",
        "uncertainty_handoff_sha256": Path(frozen["uncertainty_root"]) / "uncertainty_handoff.json",
        "uncertainty_manifest_sha256": Path(frozen["uncertainty_root"]) / "products_manifest.json",
        "uncertainty_validation_sha256": Path(frozen["uncertainty_root"]) / "final_validation_report.json",
        "snapshot_sha256": Path(frozen["snapshot_root"]) / "manifests/dataset_snapshot_r0001.json",
        "member_split_sha256": Path(frozen["snapshot_root"]) / "splits/member_split_1024_v1.json",
    }
    for key, path in source_files.items():
        require(sha256_file(path) == frozen[key], f"source drift {key}")
    selection_path = Path(cfg["observation_selection"])
    old_cfg = read_json(REPO / "development/mcmc_optimization/slurm/iter008/iter008_config.json")
    require(sha256_file(selection_path) == old_cfg["observation_selection_sha256"],
            "observation selection identity")
    selected = read_json(selection_path)
    require(selected["release_id"] == "release_0002" and
            selected["snapshot_sha256"] == frozen["snapshot_sha256"] and
            selected["snapshot_root"] == frozen["snapshot_root"],
            "observation/forcing compatibility")
    for name, key in (("catalog.json", "catalog_sha256"),
                      ("release_manifest.json", "release_manifest_sha256"),
                      ("validation_report.json", "validation_report_sha256")):
        require(sha256_file(Path(selected["release_root"]) / name) == selected[key],
                f"observation {name} identity")
    return cfg, frozen, selected


def site_posterior(site: str, target: FixedLikelihoodTarget | None = None):
    cfg, frozen, selected = settings()
    require(site in cfg["sites"], "site")
    release = ThreeStageReleaseConfig(
        schema=RELEASE_CONFIG_SCHEMA, implementation_id=IMPLEMENTATION_ID,
        prior_id=PPE1, release_id="release_0001",
        release_root=Path(frozen["surrogate_release_root"]),
        snapshot_root=Path(frozen["snapshot_root"]),
        uncertainty_root=Path(frozen["uncertainty_root"]),
        uncertainty_handoff_sha256=frozen["uncertainty_handoff_sha256"],
        uncertainty_manifest_sha256=frozen["uncertainty_manifest_sha256"],
        uncertainty_validation_sha256=frozen["uncertainty_validation_sha256"],
        source_file=Path(frozen["surrogate_source_file"]),
        release_manifest_sha256=frozen["surrogate_release_manifest_sha256"],
        catalog_sha256=frozen["surrogate_catalog_sha256"],
        snapshot_sha256=frozen["snapshot_sha256"],
    )
    observation = ObservationReleaseConfig(
        schema=selected["schema"], release_root=Path(selected["release_root"]),
        release_id=selected["release_id"], snapshot_root=Path(selected["snapshot_root"]),
        catalog_sha256=selected["catalog_sha256"],
        release_manifest_sha256=selected["release_manifest_sha256"],
        validation_report_sha256=selected["validation_report_sha256"],
        snapshot_sha256=selected["snapshot_sha256"],
    )
    posterior = load_three_stage_posterior(
        site=site, prior_id=PPE1, prior_root=frozen["ppe1_root"],
        surrogate_release=release, observation_release=observation,
        gpp_resolution="daily", sr_resolution="daily", cn_observation_cv=.30,
        include_cn=True, start=720, end=61320, member_chunk=16,
        sampling_coordinate_system="ppe1_prior_unit_logit_boundary_v2",
        likelihood_target=target,
    )
    expected = {"ABBY": (333, 1083), "JERC": (463, 2046)}[site]
    require((posterior.gpp_operator.count, posterior.sr_operator.count) == expected,
            "observation counts")
    return posterior


def configured_target(site: str, target_id: str) -> FixedLikelihoodTarget:
    cfg, _, _ = settings()
    require(site in cfg["sites"] and target_id in TARGET_INDEX, "target selector")
    if target_id != "L1":
        return FixedLikelihoodTarget(target_id)
    route = read_json(Path(cfg["runtime_root"]) / "likelihood" / site / "routing.json")
    require(route["site"] == site and "L1" in route["retained"], "L1 routing")
    return FixedLikelihoodTarget("L1", route["gpp_rho"], route["sr_rho"])
