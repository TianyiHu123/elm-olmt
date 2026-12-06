"""Cache-only publication of corrected calibration scientific products."""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import numpy as np

from .mcmc_calibration_config import build_posterior, load_config
from .mcmc_calibration_figures import plot_cross_site, plot_site
from .mcmc_calibration_initialization import _correlation
from .mcmc_three_stage_artifacts import sha256_file
from .mcmc_prior import PARAMETER_NAMES


def _read(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _write(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise FileExistsError(path)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def verify_historical_products(root: Path) -> dict[str, str]:
    """Verify frozen Iter012 gate inventories before opening any scientific cache."""
    names = ["initialize_ABBY", "initialize_JERC",
             "postprocess_ABBY", "postprocess_JERC", "figure_correction"]
    identities = {}
    for name in names:
        manifest = root / "validation" / f"{name}_outputs.sha256"
        if not manifest.is_file():
            raise FileNotFoundError(manifest)
        digest = sha256_file(manifest)
        if name == "figure_correction" and digest != "f588784207defaf7e8c207caef8b8015c89d22b16e1a8a5de0e0b60b787435b9":
            raise RuntimeError("corrected Iter012 full-output manifest identity mismatch")
        for line in manifest.read_text(encoding="utf-8").splitlines():
            expected, separator, target = line.partition("  ")
            if not separator:
                raise ValueError(f"malformed historical checksum row: {name}")
            path = Path(target)
            if not path.is_file() or not path.resolve().is_relative_to(root.resolve()):
                raise ValueError(f"missing/escaped historical product: {path}")
            if sha256_file(path) != expected:
                raise RuntimeError(f"historical product hash mismatch: {path}")
        identities[name] = digest
    synthesis_manifest = root / "validation" / "synthesis_outputs.sha256"
    synthesis_pass = _read(root / "validation" / "synthesis_pass.json")
    if synthesis_pass.get("output_manifest_sha256") != sha256_file(synthesis_manifest):
        raise RuntimeError("original synthesis manifest identity mismatch")
    identities["synthesis_original"] = sha256_file(synthesis_manifest)
    return identities


def figure_data_sources(historical: Path, release: Path, sites: list[str]) -> dict[str, list[dict[str, str]]]:
    """Map every figure group to immutable machine-readable data with file hashes."""
    base = {
        "F01": [historical / "submitted" / "config.json"],
        "F06": [historical / "products" / site / "parameter_ranges.json" for site in sites],
        "F07": [historical / "cross_site" / "transferability.json"],
        "F11": [historical / "products" / site / "chain_health.json" for site in sites]
                 + [historical / "validation" / "thread_selection_v2" / site
                    / "selected_threads.json" for site in sites],
    }
    per_site = {
        "F02": ["candidate_predictions.npz", "ppe_development_envelope.npz"],
        "F03": ["candidate_metrics.npz", "selection.json"],
        "F04": ["families.json", "candidate_inventory.json"],
        "F05": ["candidate_inventory.json", "families.json"],
        "F08": ["compensation.json", "candidate_inventory.json"],
        "F09": ["stoichiometry.json", "candidate_metrics.npz"],
        "F10": [],
    }
    for group, files in per_site.items():
        base[group] = [historical / "products" / site / filename
                       for site in sites for filename in files]
    for site in sites:
        base["F02"].append(release / site / "F02_plotting_data.npz")
        base["F02"].append(release / site / "F02_plotting_metadata.json")
        base["F10"].append(release / site / "ar1_corrected_diagnostics.json")
        base["F10"].append(historical / "initialization" / site / "sobol_predictions.npz")
        base["F04"].append(historical / "cross_site" / "site_supplements" / site
                           / "descriptive_outliers.json")
    for site in sites:
        base["F07"].append(historical / "products" / site / "postprocessing_report.json")
    return {group: [{"path": str(path), "sha256": sha256_file(path)} for path in paths]
            for group, paths in base.items()}


def diagnostic_assessment(route: dict[str, Any], *, predictions: np.ndarray,
                          observed: np.ndarray, observation_sigma: np.ndarray,
                          surrogate_rmse: float, days: np.ndarray) -> dict[str, Any]:
    """Apply each representative's frozen estimation harmonic to both periods."""
    corrected = copy.deepcopy(route)
    split = int(route["split_index"])
    count = len(days)
    if count != int(route["total_observations"]) or split < 4 or split >= count:
        raise ValueError("AR(1) cached time axis differs from historical routing")
    if predictions.ndim != 2 or predictions.shape[1] != count:
        raise ValueError("AR(1) cached prediction shape mismatch")
    if not np.all(np.diff(days) > 0):
        raise ValueError("AR(1) days are not strictly increasing")
    sigma = np.sqrt(np.square(observation_sigma) + surrogate_rmse**2)
    if np.any(~np.isfinite(sigma)) or np.any(sigma <= 0):
        raise ValueError("AR(1) uncertainty invalid")
    assessment = []
    for estimate in route["state_estimates"]:
        index = int(estimate["candidate_id"])
        if index < 0 or index >= len(predictions):
            raise ValueError("AR(1) representative index out of cache")
        coefficients = np.asarray([estimate["mean"], estimate["harmonic_sin"],
                                   estimate["harmonic_cos"]], dtype=float)
        if not np.all(np.isfinite(coefficients)):
            raise ValueError("historical estimation harmonic is incomplete")
        phase = 2 * np.pi * np.mod(days.astype(float), 365.0) / 365.0
        harmonic = (coefficients[0] + coefficients[1] * np.sin(phase)
                    + coefficients[2] * np.cos(phase))
        standardized = (observed - predictions[index]) / sigma
        processed = standardized - harmonic
        estimation_rho, early_pairs = _correlation(processed[:split], days[:split], 1)
        if early_pairs != estimate["adjacent_pairs"]:
            raise RuntimeError("historical estimation adjacency changed")
        if estimate["lag1"] is not None and (estimation_rho is None or
                abs(estimation_rho - estimate["lag1"]) > 1e-9):
            raise RuntimeError("historical estimation rho did not reproduce")
        later_rho, later_pairs = _correlation(processed[split:], days[split:], 1)
        assessment.append({"candidate_id": index, "lag1": later_rho,
                           "adjacent_pairs": later_pairs,
                           "residual_processing": "standardized_minus_frozen_estimation_harmonic",
                           "raw_lag1_historical": next(
                               row["lag1"] for row in route["assessment"]
                               if row["candidate_id"] == index)})
    corrected["assessment"] = assessment
    later = [row["lag1"] for row in assessment if row["lag1"] is not None]
    corrected["median_assessment_rho"] = float(np.median(later)) if later else None
    corrected["diagnostic_processing"] = "same_estimation_harmonic_v1"
    corrected["likelihood_frozen_rho"] = route["median_estimation_rho"] if route["qualified"] else None
    corrected["likelihood_qualification_unchanged"] = (corrected["qualified"] == route["qualified"])
    warnings = [warning for warning in route["warnings"]
                if warning != "later_correlation_difference_above_0.20"]
    if (route["qualified"] and corrected["median_assessment_rho"] is not None
            and abs(corrected["median_assessment_rho"] - route["median_estimation_rho"]) > .20):
        warnings.append("later_correlation_difference_above_0.20")
    corrected["warnings"] = warnings
    return corrected


def outcome_summary(*, site: str, families: dict[str, Any],
                    selection: dict[str, Any], route: dict[str, Any],
                    transfer: list[dict[str, Any]] | None) -> dict[str, Any]:
    """Describe actual outcomes without requiring a particular family or transfer count."""
    family_rows = families.get("families", [])
    selected = [selection["site_balanced_winner"]]
    for row in selection.get("family_selection", []):
        selected.extend(row.get("balanced", []))
    unique_selected = list(dict.fromkeys(selected))
    target_ids = list(route.get("target_ids", []))
    if not target_ids or any(value not in ("L0", "L1", "W8") for value in target_ids):
        raise ValueError("unsupported actual likelihood routing")
    available = [] if transfer is None else [row for row in transfer
                                               if row.get("receiving_site") == site]
    return {"site": site, "eligible_family_count": len(family_rows),
            "family_ids": [row.get("family") for row in family_rows],
            "selected_representative_ids": unique_selected,
            "selected_representative_count": len(unique_selected),
            "selected_range_interpretable": len(unique_selected) > 1,
            "target_ids": target_ids, "l0_fallback": "L0" in target_ids,
            "cross_site_evaluation_count": len(available),
            "cross_site_supported": bool(available),
            "interpretation": "descriptive_explored_candidates_only"}


def derive_site(*, historical_root: Path, output_root: Path, site: str) -> dict[str, Any]:
    historical_manifests = verify_historical_products(historical_root)
    config = load_config(historical_root / "submitted" / "config.json")
    if Path(config["runtime_root"]) != historical_root or site not in config["sites"]:
        raise ValueError("frozen site/config identity mismatch")
    posterior = build_posterior(config, site)
    source = historical_root / "products" / site
    inventory = _read(source / "candidate_inventory.json")
    candidates = inventory["candidates"]
    selection = _read(source / "selection.json")
    families = _read(source / "families.json")
    ranges = _read(source / "parameter_ranges.json")
    with np.load(source / "candidate_predictions.npz", allow_pickle=False) as archive:
        predictions = {key: np.asarray(archive[key]) for key in archive.files}
    with np.load(source / "candidate_metrics.npz", allow_pickle=False) as archive:
        metrics = {key: np.asarray(archive[key]) for key in archive.files}
    with np.load(source / "ppe_development_envelope.npz", allow_pickle=False) as archive:
        envelope = {variable: np.stack([archive[f"{variable}_q{q}"]
                                        for q in ("05", "50", "95")])
                    for variable in ("gpp", "sr", "stocks_depth")}
    with np.load(historical_root / "initialization" / site / "sobol_predictions.npz",
                 allow_pickle=False) as archive:
        sobol = {key: np.asarray(archive[key]) for key in archive.files}
    old_route = _read(historical_root / "initialization" / site / "routing.json")
    route = copy.deepcopy(old_route)
    for variable in ("gpp", "sr"):
        operator = getattr(posterior, f"{variable}_operator")
        days = np.asarray(getattr(posterior, f"{variable}_calendar_days"), dtype=np.int64)
        route["flux_diagnostics"][variable] = diagnostic_assessment(
            old_route["flux_diagnostics"][variable], predictions=sobol[variable],
            observed=operator.observed, observation_sigma=operator.observation_sigma,
            surrogate_rmse=operator.surrogate_rmse, days=days)
    if len(candidates) != len(metrics["errors"]) or len(candidates) != len(predictions["gpp"]):
        raise RuntimeError("candidate cache lengths disagree")
    by_id = {row["candidate_id"]: index for index, row in enumerate(candidates)}
    if len(by_id) != len(candidates):
        raise RuntimeError("duplicate candidate ID")
    if selection["site_balanced_winner"] not in by_id:
        raise RuntimeError("selected winner missing from candidate inventory")
    if ranges["parameter_names"] != list(PARAMETER_NAMES):
        raise RuntimeError("parameter range order differs from canonical 18")
    if old_route["site"] != site or not old_route["target_ids"]:
        raise RuntimeError("actual likelihood routing metadata mismatch")
    if len(selection["site_pareto_mask"]) != len(candidates):
        raise RuntimeError("site Pareto mask length mismatch")
    if set(selection["site_pareto_ids"]) != {
            row["candidate_id"] for row, keep in zip(candidates, selection["site_pareto_mask"])
            if keep}:
        raise RuntimeError("site Pareto IDs differ from mask")
    for family in families["families"]:
        if family["medoid_candidate_id"] not in by_id:
            raise RuntimeError("family medoid missing from candidate inventory")
    for family in selection["family_selection"]:
        if any(identifier not in by_id for identifier in family["balanced"]):
            raise RuntimeError("family selection points outside candidate inventory")
    for index, row in enumerate(candidates):
        if not np.array_equal(np.asarray(row["common_errors"]), metrics["errors"][index]):
            raise RuntimeError("candidate metric bookkeeping mismatch")
        if row["site_pareto"] != selection["site_pareto_mask"][index]:
            raise RuntimeError("candidate Pareto annotation mismatch")
        if row["balance_score"] != selection["balance_score"][index]:
            raise RuntimeError("candidate balance annotation mismatch")
        for origin_index in row["origin_indices"]:
            origin = inventory["origins"][origin_index]
            if origin["candidate_id"] != row["candidate_id"] or not np.array_equal(
                    np.asarray(origin["physical"]), np.asarray(row["physical"])):
                raise RuntimeError("candidate ID/physical/origin bookkeeping mismatch")
    result_dir = output_root / "products" / "ppe1_derived" / "release_0001" / site
    result_dir.mkdir(parents=True, exist_ok=False)
    plot_site(site=site, output=output_root / "products" / "ppe1_derived" / "release_0001" / "figures",
              posterior=posterior, candidates=candidates, origins=inventory,
              predictions=predictions, metrics=metrics, families=families,
              selection=selection, ranges=ranges, envelope={"quantiles": envelope},
              route=route, sobol=sobol)
    _write(result_dir / "ar1_corrected_diagnostics.json", route)
    winner = by_id[selection["site_balanced_winner"]]
    shown = list(dict.fromkeys([winner] + [by_id[row["medoid_candidate_id"]]
                                               for row in families["families"]]))[:4]
    plot_data: dict[str, np.ndarray] = {}
    for variable in ("gpp", "sr"):
        operator = getattr(posterior, f"{variable}_operator")
        plot_data[f"{variable}_days"] = np.asarray(getattr(posterior, f"{variable}_calendar_days"))
        plot_data[f"{variable}_observed"] = operator.observed
        plot_data[f"{variable}_observation_sigma"] = operator.observation_sigma
        plot_data[f"{variable}_ppe_quantiles"] = envelope[variable]
        plot_data[f"{variable}_selected_prediction"] = predictions[variable][shown]
    np.savez_compressed(result_dir / "F02_plotting_data.npz", **plot_data)
    _write(result_dir / "F02_plotting_metadata.json", {
        "candidate_ids": [candidates[index]["candidate_id"] for index in shown],
        "candidate_color_rule": "tab10 index in candidate_ids order; constant across every calendar segment and both flux panels",
        "prediction_semantics": "observation_aligned_only; discontinuous eligible dates break lines",
        "uncertainty": "fixed observation sigma; plotted as plus/minus one sigma",
        "units": "gC m^-2 day^-1", "calendar": "no_leap_days_since_2018_01_01"})
    outcome = outcome_summary(site=site, families=families, selection=selection,
                              route=route, transfer=_read(historical_root / "cross_site"
                                                        / "transferability.json")["results"])
    _write(result_dir / "outcome_summary.json", outcome)
    report = {"site": site, "candidate_count": len(candidates),
              "balanced_winner": selection["site_balanced_winner"],
              "balanced_winner_physical": candidates[winner]["physical"],
              "balanced_winner_errors": candidates[winner]["common_errors"],
              "historical_inventory_sha256": sha256_file(source / "candidate_inventory.json"),
              "historical_prediction_sha256": sha256_file(source / "candidate_predictions.npz"),
              "historical_selection_sha256": sha256_file(source / "selection.json"),
              "verified_historical_manifests": historical_manifests,
              "new_surrogate_evaluations": 0, "new_proposals": 0,
              "candidate_origin_and_metric_audit": "pass"}
    _write(result_dir / "site_report.json", report)
    return report


def synthesize_derived(*, historical_root: Path, output_root: Path) -> dict[str, Any]:
    historical_manifests = verify_historical_products(historical_root)
    config = load_config(historical_root / "submitted" / "config.json")
    sites = config["sites"]
    release = output_root / "products" / "ppe1_derived" / "release_0001"
    products = {}
    for site in sites:
        source = historical_root / "products" / site
        products[site] = {
            "ranges": _read(source / "parameter_ranges.json"),
            "runs": _read(source / "chain_health.json")["runs"],
            "cross_population_agreement": _read(source / "chain_health.json")["cross_population_agreement"],
            "local_reference_errors": _read(source / "postprocessing_report.json")["local_reference_errors"],
        }
        if not (release / site / "site_report.json").is_file():
            raise RuntimeError(f"site derivation missing: {site}")
    transfers = _read(historical_root / "cross_site" / "transferability.json")["results"]
    performance = {site: _read(historical_root / "validation" / "thread_selection_v2"
                               / site / "selected_threads.json") for site in sites}
    plot_cross_site(output=release / "figures", sites=sites, site_products=products,
                    transfer=transfers, performance=performance)
    figures = {}
    for number in range(1, 12):
        prefix = f"F{number:02d}"
        png = sorted((release / "figures").glob(f"{prefix}_*.png"))
        svg = sorted((release / "figures").glob(f"{prefix}_*.svg"))
        if not png or len(png) != len(svg):
            raise RuntimeError(f"incomplete {prefix} figure group")
        figures[prefix] = [{"png": path.name, "png_sha256": sha256_file(path),
                            "svg": path.with_suffix(".svg").name,
                            "svg_sha256": sha256_file(path.with_suffix(".svg"))} for path in png]
    _write(release / "plotting_manifest.json", {
        "schema": "mcmc-ppe1-derived-plotting-v1", "figures": figures,
        "historical_root": str(historical_root),
        "data_sources_by_figure_group": figure_data_sources(historical_root, release, sites),
        "verified_historical_manifests": historical_manifests,
        "source_modules": ["model_ELM/mcmc_calibration_figures.py",
                           "model_ELM/mcmc_calibration_derived.py"]})
    summary = ["# Iter013 corrected PPE1 derived scientific products", "",
               "These are explored calibration candidates, without converged posterior, global MAP, posterior family probability, identifiability or calibrated interval claims.", "",
               "## Presentation corrections", "",
               "F02 breaks observed and observation-aligned predicted lines, observational uncertainty and development-envelope bands at ineligible calendar days. Continuous model trajectories were not cached; the displayed predictions are observation-aligned.", "",
               "F10 compares estimation and assessment adjacent-day Pearson residual correlations after applying each representative's frozen estimation-period mean and annual harmonic to both periods. The original estimation medians, qualification and likelihood coefficients are unchanged. Assessment medians and warnings are diagnostic only.", "",
               "## Frozen candidate results", ""]
    outcomes = []
    for site in sites:
        report = _read(release / site / "site_report.json")
        route = _read(release / site / "ar1_corrected_diagnostics.json")
        outcome = _read(release / site / "outcome_summary.json")
        outcomes.append(outcome)
        summary.append(f"- {site}: {report['candidate_count']} unique candidates; balanced winner {report['balanced_winner']}; common GPP/SR/C/N errors {report['balanced_winner_errors']}. "
                       + "; ".join(f"{variable.upper()} frozen rho {route['flux_diagnostics'][variable]['likelihood_frozen_rho']}, corrected assessment median {route['flux_diagnostics'][variable]['median_assessment_rho']}"
                                   for variable in ("gpp", "sr")) + ".")
        summary.append(f"  {outcome['eligible_family_count']} eligible families; "
                       f"{outcome['selected_representative_count']} distinct selected representatives; "
                       f"{outcome['cross_site_evaluation_count']} available receiving-site evaluations; "
                       f"actual routing {outcome['target_ids']}.")
    summary += ["", "The historical candidate inventories, physical vectors, origin provenance, source target scores, common metrics and selections remain the authorities. Figure data and the source hashes in this package bind each corrected presentation to those authorities.",
                "", "Family and selected-range conclusions follow the site-specific outcome records. A singleton selected-IQR restriction is degenerate; multiple representatives still do not by themselves establish identifiability. The full-ensemble PPE1 depth operator includes protected fixed-test members and cannot support independent combined-operator evaluation on those members.", ""]
    (release / "summary.md").write_text("\n".join(summary), encoding="utf-8")
    manifest = {"schema": "mcmc-ppe1-derived-release-v1", "historical_root": str(historical_root),
                "historical_summary_sha256": sha256_file(historical_root / "summary.md"),
                "historical_corrected_manifest_sha256": "f588784207defaf7e8c207caef8b8015c89d22b16e1a8a5de0e0b60b787435b9",
                "sites": sites, "figure_count": sum(len(rows) for rows in figures.values()),
                "plotting_manifest_sha256": sha256_file(release / "plotting_manifest.json"),
                "summary_sha256": sha256_file(release / "summary.md"),
                "new_surrogate_evaluations": 0, "new_proposals": 0}
    _write(release / "manifest.json", manifest)
    return manifest
