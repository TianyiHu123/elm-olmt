#!/usr/bin/env python3
"""Cross-site transfer, figure publication and scientific calibration synthesis."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from model_ELM.mcmc_calibration_config import build_posterior, load_config
from model_ELM.mcmc_calibration_figures import plot_cross_site
from model_ELM.mcmc_calibration_initialization import write_json_exclusive
from model_ELM.mcmc_calibration_science import common_metrics, predict_unique
from model_ELM.mcmc_calibration_synthesis import write_site_supplements
from model_ELM.mcmc_calibration_derived import outcome_summary
from model_ELM.mcmc_three_stage_artifacts import sha256_file


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _number(value: float | None) -> str:
    return "unavailable" if value is None else f"{value:.3f}"


def _finite_median(values) -> float | None:
    finite = [float(value) for value in values if value is not None and np.isfinite(value)]
    return float(np.median(finite)) if finite else None


def _transfer_sources(product: dict, maximum: int = 3) -> list[dict]:
    candidates = product["candidate_inventory"]["candidates"]
    by_id = {row["candidate_id"]: row for row in candidates}
    selection = product["selection"]
    chosen = []
    for family in selection["family_selection"]:
        for identifier in family["balanced"]:
            row = by_id[identifier]
            if not any(np.sqrt(np.mean((np.asarray(row["unit"])
                                    - np.asarray(old["unit"])) ** 2)) < 0.05 for old in chosen):
                chosen.append(row)
                break
        if len(chosen) == maximum:
            return chosen
    for identifier in [selection["site_balanced_winner"]] + [
            candidates[index]["candidate_id"] for index in np.argsort(
                [row["balance_score"] for row in candidates], kind="stable")]:
        row = by_id[identifier]
        if not any(np.sqrt(np.mean((np.asarray(row["unit"])
                                - np.asarray(old["unit"])) ** 2)) < 0.05 for old in chosen):
            chosen.append(row)
        if len(chosen) == maximum:
            break
    return chosen


def supported_pairs(sites: list[str], requested: list[list[str]] | None) -> set[tuple[str, str]]:
    """Declare which configured site pairs have supported transfer evaluation."""
    if requested is None:
        return {(source, receiving) for source in sites for receiving in sites
                if source != receiving}
    if not isinstance(requested, list) or any(
            not isinstance(pair, list) or len(pair) != 2 or pair[0] not in sites
            or pair[1] not in sites or pair[0] == pair[1] for pair in requested):
        raise ValueError("invalid cross-site evaluation pair configuration")
    allowed = {tuple(pair) for pair in requested}
    if len(allowed) != len(requested):
        raise ValueError("duplicate cross-site evaluation pair")
    return allowed


def _fixture_performance(root: Path, site: str, config: dict) -> dict:
    """Bind plot timing to the accepted, identity-matched three-thread probe set."""
    complete = []
    for directory in sorted((root / "preflight" / site).glob("attempt_*")):
        paths = [directory / f"probe_threads_{threads}.json" for threads in (1, 2, 4)]
        aggregate_path = directory / "aggregate.json"
        if all(path.is_file() for path in paths) and aggregate_path.is_file():
            reports = [_read(path) for path in paths]
            aggregate = _read(aggregate_path)
            attempt = int(directory.name.removeprefix("attempt_"))
            if all(report.get("source_config_sha256") == config["_validated_source_sha256"]
                   and report.get("inference_implementation_id")
                   == config["surrogate"]["implementation_id"]
                   and report.get("site") == site
                   and report.get("threads") == threads
                   and report.get("attempt") == attempt
                   and report.get("run_kind") == "integration_validation_fixture"
                   and report.get("direct_released_reference_chunk") == 1
                   and report.get("reference_sha256") == sha256_file(
                       directory / f"reference_threads_{threads}.npz")
                   for threads, report in zip((1, 2, 4), reports, strict=True)) \
                    and aggregate.get("site") == site \
                    and aggregate.get("result") == "pass" \
                    and aggregate.get("scientific_acceptance_threads") == 4 \
                    and aggregate.get("member_chunk") == config["member_chunk"] \
                    and aggregate.get("cross_thread_acceptance_policy") \
                    == "four_thread_scientific_acceptance_v1" \
                    and aggregate.get("source_config_sha256") == config["_validated_source_sha256"] \
                    and aggregate.get("probe_report_sha256") == {
                        str(threads): sha256_file(path)
                        for threads, path in zip((1, 2, 4), paths, strict=True)
                    }:
                complete.append(reports)
    if len(complete) != 1:
        raise RuntimeError("fixture timing requires one accepted bound three-thread probe set")
    reports = complete[0]
    return {"measurement": "warm_16_member_full_window_prediction_seconds",
            "median_warm_prediction_seconds": {
                str(threads): float(np.median(report["chunk_timings"]["16"]["timed_seconds"]))
                for threads, report in zip((1, 2, 4), reports, strict=True)
            },
            "interpretation": "diagnostic_benchmark_not_production_thread_selection"}


def synthesize(config_path: Path, *, attempt: int = 1) -> dict:
    config = load_config(config_path)
    fixture = config.get("run_kind") == "integration_validation_fixture"
    if fixture and not 1 <= attempt <= config["shared_retry_submissions"] + 1:
        raise ValueError("synthesis attempt is outside the approved retry scope")
    sites = config["sites"]
    if not sites or len(set(sites)) != len(sites):
        raise ValueError("synthesis requires distinct configured sites")
    root = Path(config["runtime_root"])
    output_root = (root / "integration" / "synthesis" / f"attempt_{attempt:03d}"
                   if fixture else root)
    products = {}
    for site in sites:
        directory = root / "products" / site
        if fixture and not directory.is_dir():
            raise RuntimeError(f"unpublished or missing fixture post-processing product: {site}")
        health = _read(directory / "chain_health.json")
        products[site] = {
            "report": _read(directory / "postprocessing_report.json"),
            "candidate_inventory": _read(directory / "candidate_inventory.json"),
            "selection": _read(directory / "selection.json"),
            "families": _read(directory / "families.json"),
            "ranges": _read(directory / "parameter_ranges.json"),
            "stoichiometry": _read(directory / "stoichiometry.json"),
            "compensation": _read(directory / "compensation.json"),
            "equivalence": _read(directory / "equivalence_pairs.json"),
            "runs": health["runs"],
            "cross_population_agreement": health["cross_population_agreement"],
            "route": _read(root / "initialization" / site / "routing.json"),
            "local_reference_errors": _read(directory / "postprocessing_report.json")["local_reference_errors"],
        }
        if fixture:
            for name in ("report", "candidate_inventory", "selection",
                         "families", "ranges", "stoichiometry", "compensation",
                         "equivalence"):
                payload = products[site][name]
                if (payload.get("run_kind") != "integration_validation_fixture"
                        or payload.get("scientific_configuration_sha256")
                        != config["_validated_source_sha256"]):
                    raise RuntimeError(f"{site} {name} fixture configuration identity mismatch")
            if (health.get("run_kind") != "integration_validation_fixture"
                    or health.get("scientific_configuration_sha256")
                    != config["_validated_source_sha256"]):
                raise RuntimeError(f"{site} chain health fixture identity mismatch")
            for name in ("candidate_predictions", "candidate_metrics",
                         "ppe_development_envelope"):
                with np.load(directory / f"{name}.npz", allow_pickle=False) as saved:
                    if (str(saved["run_kind"]) != "integration_validation_fixture"
                            or str(saved["scientific_configuration_sha256"])
                            != config["_validated_source_sha256"]):
                        raise RuntimeError(f"{site} {name} fixture configuration identity mismatch")
    performance = (
        {site: _fixture_performance(root, site, config) for site in sites}
        if fixture else
        {site: _read(root / "validation" / "thread_selection_v2"
                     / site / "selected_threads.json") for site in sites}
    )
    if fixture:
        output_root.mkdir(parents=True, exist_ok=False)
        (output_root / "figures").mkdir()
    supplements = {}
    for site in sites:
        supplements[site] = write_site_supplements(
            root, site, build_posterior(config, site), products[site]["candidate_inventory"],
            fixture=fixture, output_root=output_root)
    allowed_pairs = supported_pairs(sites, config.get("cross_site_evaluation_pairs"))
    skipped_pairs = [{"source_site": source, "receiving_site": receiving,
                      "reason": "cross_site_evaluation_not_declared_supported"}
                     for source in sites for receiving in sites
                     if source != receiving and (source, receiving) not in allowed_pairs]
    transfers = []
    selected_vectors = {}
    for source in sites:
        sources = _transfer_sources(products[source], config.get("transfer_max_per_source", 3))
        selected_vectors[source] = [{"candidate_id": row["candidate_id"],
                                     "parameter_names": products[source]["ranges"]["parameter_names"],
                                     "physical": row["physical"], "prior_unit": row["unit"],
                                     "family": row["family"],
                                     "common_errors_at_source": row["common_errors"]}
                                    for row in sources]
        if len(sources) > config.get("transfer_max_per_source", 3):
            raise RuntimeError("cross-site source selection exceeds configured candidates/site")
        for receiving in (site for site in sites if (source, site) in allowed_pairs):
            posterior = build_posterior(config, receiving)
            predicted = predict_unique(posterior, sources)
            errors = common_metrics(posterior, predicted)
            for index, row in enumerate(sources):
                transfers.append({"source_site": source, "receiving_site": receiving,
                                  "source_candidate_id": row["candidate_id"],
                                  "source_family": row["family"],
                                  "physical": row["physical"],
                                  "errors": errors["errors"][index].tolist(),
                                  "predicted_stocks_depth": predicted["stocks_depth"][index].tolist(),
                                  "joint_cn_mahalanobis_q": float(errors["joint_cn_mahalanobis_q"][index]),
                                  "local_reference_errors": products[receiving]["local_reference_errors"]})
    if len(transfers) > config.get("transfer_max_per_source", 3) * len(allowed_pairs):
        raise RuntimeError("cross-site evaluation cap exceeded")
    write_json_exclusive(output_root / "cross_site" / "transferability.json", {
        "schema": "mcmc-calibration-cross-site-v1", "evaluations": len(transfers),
        "run_kind": config.get("run_kind", "historical_ppe1_production"),
        "sources": selected_vectors, "results": transfers, "skipped_pairs": skipped_pairs,
        "interpretation": "available_site_pair_transfer_only_no_universal_climate_inference"})
    write_json_exclusive(output_root / "products" / "selected_parameter_vectors.json", {
        "schema": "mcmc-calibration-selected-vectors-v1", "sites": selected_vectors,
        "run_kind": config.get("run_kind", "historical_ppe1_production"),
        "usage": ("integration_validation_fixture_only_no_optimized_parameter_claim"
                  if config.get("run_kind") == "integration_validation_fixture"
                  else "ready_for_later_ELM_parameter_file_generation_not_generated_here")})
    plot_cross_site(output=output_root / "figures", sites=sites,
                    site_products=products, transfer=transfers, performance=performance,
                    sobol_count=config["sobol_count"], population_count=config["populations"],
                    release_label=config.get("prior", {}).get("prior_id", "PPE1").upper(),
                    fixture=fixture)
    figures = {}
    for identifier in (f"F{number:02d}" for number in range(1, 12)):
        paths = sorted((output_root / "figures").glob(f"{identifier}_*.png"))
        svg_paths = sorted((output_root / "figures").glob(f"{identifier}_*.svg"))
        if fixture:
            for site in sites:
                site_figures = root / "products" / site / "figures"
                paths.extend(site_figures.glob(f"{identifier}_*.png"))
                svg_paths.extend(site_figures.glob(f"{identifier}_*.svg"))
            paths.sort()
            svg_paths.sort()
        if not paths or len(paths) != len(svg_paths):
            raise RuntimeError(f"required figure group {identifier} is incomplete")
        figures[identifier] = [{"png": str(path), "png_sha256": sha256_file(path),
                                "svg": str(path.with_suffix(".svg")),
                                "svg_sha256": sha256_file(path.with_suffix(".svg"))}
                               for path in paths]
    write_json_exclusive(output_root / "figures" / "plotting_manifest.json", {
        "schema": "mcmc-calibration-figure-manifest-v1", "figures": figures,
        "run_kind": config.get("run_kind", "historical_ppe1_production"),
        "source_scripts": ["model_ELM/mcmc_calibration_figures.py",
                           "model_ELM/mcmc_calibration_synthesis.py"],
        "data_sources": [str(root / "products" / site) for site in sites]
        + [str(output_root / "cross_site" / "transferability.json")]
        + [str(output_root / "cross_site" / "site_supplements" / site) for site in sites]})
    summary_lines = [
        "# Reusable calibration synthesis for configured sites",
        "",
        ("These are **integration-validation fixture vectors**. The eight-step chains do not establish production calibration candidates, convergence, posterior distributions, global MAP estimates or credible intervals."
         if fixture else
         "These are technically explored **calibration candidates**. They are not converged posterior draws, certified global MAP estimates, posterior family probabilities or calibrated credible intervals."),
        "",
        "## Hypothesis and outcome table",
        "",
        "| Topic | Defined evidence | Numerical result | Conclusion |",
        "| --- | --- | --- | --- |",
    ]
    for site in sites:
        product = products[site]
        report = product["report"]
        route = product["route"]
        outcome = outcome_summary(site=site, families=product["families"],
                                  selection=product["selection"], route=route,
                                  transfer=transfers)
        ar = route["flux_diagnostics"]
        rhos = ", ".join(f"{name.upper()}={_number(ar[name]['median_estimation_rho'])}"
                          if ar[name]["qualified"] else f"{name.upper()}=independent"
                          for name in ("gpp", "sr"))
        summary_lines.append(
            f"| {site} observation constraints and AR(1) | >=30 estimation adjacent pairs, rho in (0.20,1) | {rhos}; targets {'/'.join(route['target_ids'])} | "
            "Fixed working likelihood; temporal assessment is diagnostic. |")
        if report.get("family_assessment") == "not_assessable":
            family_conclusion = "Not assessable: the frozen method requires exactly six independent populations."
        else:
            family_conclusion = ("Descriptive separation supported" if report["family_partition_eligible"]
                                 else "Discrete families unresolved") + "; no posterior mode claim."
        summary_lines.append(
            f"| {site} parameter families | silhouette >=0.25; family >=5%; medoids >=0.10 RMS; LOPO ARI >=0.75 in 5/6 | "
            f"{report['family_count']} eligible families; {report['unique_candidates']} unique vectors | "
            f"{family_conclusion} |")
        errors = report["local_reference_errors"]
        summary_lines.append(
            f"| {site} balanced flux–stock solution | four common standardized errors, site Pareto and minimax rank | "
            f"winner {report['site_balanced_winner']}; errors {', '.join(f'{value:.3f}' for value in errors)}; "
            f"Pareto {report['site_pareto_size']}/{report['unique_candidates']} | "
            "Explored relative balance; absolute adequacy requires the listed errors. |")
        equivalent = product["equivalence"]["pairs"]
        full = sum(row["category"] == "full_selected_pair_equivalence" for row in equivalent)
        partial = sum(row["category"] == "partial_selected_pair_equivalence" for row in equivalent)
        summary_lines.append(
            f"| {site} selected-state equifinality | parameter RMS >=0.10, flux RMS <=0.5 sigma, joint C/N <=1 | "
            f"{full} full and {partial} partial selected pairs of {len(equivalent)} | "
            + ("Not assessable from a singleton selected representative. |"
               if outcome["selected_representative_count"] < 2 else
               "Pair evidence does not establish family-wide equivalence. |"))
        stoich = product["stoichiometry"]
        summary_lines.append(
            f"| {site} C/N stoichiometry | observed versus predicted C:N; common and conditional contrast Q | "
            f"observed C:N {stoich['observed_cn_ratio']:.3f}; see candidate metrics | "
            "Persistent discrepancies are interpreted across competitive candidates only. |")
        threads = performance[site]
        agreement = product["cross_population_agreement"]
        summary_lines.append(
            f"| {site} cross-population agreement | per-target terminal-half median spread across {config['populations']} populations | "
            + "; ".join(f"{row['target_id']}: max prior-unit spread {row['maximum_prior_unit_median_spread']:.3f}, "
                        f"target-score spread {row['physical_target_median_spread']:.3f}"
                        for row in agreement)
            + " | Descriptive chain comparison; not a convergence gate. |")
        if fixture:
            summary_lines.append(
                f"| {site} computational efficiency | warm {config['member_chunk']}-member full-window prediction | "
                f"thread medians {threads['median_warm_prediction_seconds']} seconds | "
                "Diagnostic benchmark; four threads remain the configured scientific setting. |")
        else:
            summary_lines.append(
                f"| {site} computational efficiency | paired eight-step M3 end-to-end time; >=10% and both pairs | "
                f"selected {threads['threads']} thread(s); medians {threads['median_end_to_end_seconds']} seconds | "
                "Site-specific measured setting frozen in run identity. |")
    summary_lines += [
        f"| Cross-site transfer | up to three balanced vectors/source site and each other configured receiving site | {len(transfers)} evaluations | Available-pair descriptive transfer only. |",
        "",
        "## Site evidence and scientific interpretation",
        "",
    ]
    for site in sites:
        product = products[site]
        candidates = product["candidate_inventory"]["candidates"]
        selected_id = product["selection"]["site_balanced_winner"]
        selected_index = next(i for i, row in enumerate(candidates) if row["candidate_id"] == selected_id)
        with np.load(root / "products" / site / "candidate_metrics.npz", allow_pickle=False) as stored:
            metric = {name: np.asarray(stored[name]) for name in stored.files}
        with np.load(root / "products" / site / "candidate_predictions.npz", allow_pickle=False) as stored:
            stock = np.asarray(stored["stocks_depth"])[selected_index]
        route = product["route"]["flux_diagnostics"]
        comparison = supplements[site]["comparison"]
        outliers = supplements[site]["outliers"]
        ranges = product["ranges"]
        outcome = outcome_summary(site=site, families=product["families"],
                                  selection=product["selection"], route=product["route"],
                                  transfer=transfers)
        sr_error = float(metric["errors"][selected_index, 1])
        lines = [f"### {site}", "",
                 f"The fresh {comparison['sobol_count']:,}-state pre-calibration Sobol reference has median four-errors "
                 f"{np.round(comparison['sobol_median_errors'], 3).tolist()}; the explored set "
                 f"({comparison['explored_count']} unique) has medians "
                 f"{np.round(comparison['explored_median_errors'], 3).tolist()}. "
                 f"Under common pooled percentile ranks, the Sobol Pareto-balanced winner "
                 f"{comparison['sobol_balanced_winner']['candidate_id']} has errors "
                 f"{np.round(comparison['sobol_balanced_winner']['errors'], 3).tolist()}, versus "
                 f"explored winner {comparison['explored_balanced_winner']['candidate_id']} with "
                 f"{np.round(comparison['explored_balanced_winner']['errors'], 3).tolist()}. "
                 "This is a descriptive within-site improvement comparison, not a posterior claim.", "",
                 f"Selected predicted depth-adjusted C/N stocks: {stock.tolist()}; predicted C:N "
                 f"{float(metric['predicted_cn_ratio'][selected_index]):.3f} versus observed "
                 f"{float(metric['observed_cn_ratio']):.3f}. Relative C/N stock errors "
                 f"{np.round(metric['stock_relative_error'][selected_index], 3).tolist()}; "
                 f"joint Mahalanobis Q {float(metric['joint_cn_mahalanobis_q'][selected_index]):.3f} "
                 f"= common {float(metric['mahalanobis_common'][selected_index]):.3f} + conditional "
                 f"contrast {float(metric['mahalanobis_conditional_contrast'][selected_index]):.3f}. "
                 f"Flux physical RMSE (GPP/SR) "
                 f"{[float(metric['gpp_physical_rmse'][selected_index]), float(metric['sr_physical_rmse'][selected_index])]}; "
                 f"signed bias {[float(metric['gpp_signed_bias'][selected_index]), float(metric['sr_signed_bias'][selected_index])]}. "
                 + ("SR fit remains poor in absolute standardized units. " if sr_error > 1 else "")
                 + "The Pareto front captures the measured flux–stock trade-off without implying absolute adequacy.", ""]
        for variable in ("gpp", "sr"):
            diag = route[variable]
            assessed = diag["assessment"]
            lines.append(
                f"{variable.upper()} AR(1): estimation/assessment adjacent-day pairs "
                f"{diag['estimation_adjacent_pairs']}/{diag['assessment_adjacent_pairs']}, "
                f"median rho {_number(diag['median_estimation_rho'])}/"
                f"{_number(diag['median_assessment_rho'])}, qualified {diag['qualified']}; "
                f"assessment median innovation lag-one/lag-seven "
                f"{_number(_finite_median(x.get('innovation_lag1') for x in assessed))}/"
                f"{_number(_finite_median(x.get('innovation_lag7') for x in assessed))}; "
                f"median raw residual bias/variance "
                f"{_number(_finite_median(x.get('raw_residual_bias') for x in assessed))}/"
                f"{_number(_finite_median(x.get('raw_residual_variance') for x in assessed))}; "
                f"warnings {diag['warnings'] or 'none'}. Assessment is diagnostic, not "
                "independent full-record validation.")
        lines += ["",
                  f"{outcome['eligible_family_count']} K=2–6 families passed the frozen gates"
                  + (" (scientific family qualification not assessable from two populations)" if fixture else "")
                  + "; "
                  f"{sum(row['k'] == 6 for row in outliers['groups'])} small K=6 linkage "
                  "groups are annotated in F04. All small K=2–6 groups are inventoried by "
                  f"ID and parameter vector in `{output_root.relative_to(root) if fixture else Path('.')}"
                  f"/cross_site/site_supplements/{site}/descriptive_outliers.json`. "
                  "These are descriptive outliers, not posterior modes. "
                  f"{outcome['selected_representative_count']} distinct representatives were selected; "
                  + ("the selected-IQR restriction is degenerate for this singleton. "
                     if not outcome["selected_range_interpretable"] else
                     "their selected-IQR range is descriptive, not an identifiability result. ")
                  + "The separate "
                  f"best-20%-balance range contains {ranges['counts']['best_20_percent']} "
                  "candidates and supports descriptive range comparisons only.", ""]
        pairs = product["compensation"]["pairs"]
        named = [("k_s3", "k_s4"), ("k_s1", "rf_s1s2"),
                 ("k_s2", "rf_s2s3"), ("k_frag", "k_l1")]
        for x, y in named:
            row = next((r for r in pairs if r["x"] == x and r["y"] == y), None)
            if row is not None:
                lines.append(f"Candidate compensation {x}/{y}: Spearman prior "
                             f"{_number(row['sobol_spearman'])}, explored "
                             f"{_number(row['explored_spearman'])}; association is descriptive.")
        threads = performance[site]
        if fixture:
            med = threads["median_warm_prediction_seconds"]
            gain = 100 * (1 - med["4"] / med["1"])
            lines += ["", f"Measured warm {config['member_chunk']}-member full-window prediction "
                      f"median: four threads {med['4']:.3f} s versus one thread {med['1']:.3f} s "
                      f"({gain:.1f}% faster). These are preflight prediction timings, not "
                      "M3 proposal throughput or a production thread selection. "
                      "The validation fixture uses the approved four-thread setting.", ""]
        else:
            med = threads["median_end_to_end_seconds"]
            gain = 100 * (1 - med["4"] / med["1"])
            probe = _read(root / "preflight" / site / "probe_threads_4.json")
            cpu_util = [row["allocated_cpu_utilization_fraction"]
                        for row in probe["fixture_details"]]
            lines += ["", f"Measured four-thread median eight-step M3 time {med['4']:.3f} s "
                      f"versus one-thread {med['1']:.3f} s ({gain:.1f}% faster); both paired "
                      f"fixtures improve: {threads['fixture_seconds']['1']} s versus "
                      f"{threads['fixture_seconds']['4']} s. Allocated four-CPU utilization "
                      f"on these fixtures was {[round(value, 3) for value in cpu_util]}. "
                      "Four threads passed revised fixed "
                      "prediction, component, replay and rank gates; this is measured fixture "
                      "efficiency, not a guaranteed production speedup.", ""]
        summary_lines.extend(lines)
    summary_lines += ["## Cross-site transfer", ""]
    for row in skipped_pairs:
        summary_lines.append(f"- {row['source_site']} → {row['receiving_site']}: "
                             "evaluation unavailable under the declared pair support.")
    for row in transfers:
        summary_lines.append(
            f"- {row['source_site']} {row['source_candidate_id']} → {row['receiving_site']}: "
            f"receiving GPP/SR/C/N errors {np.round(row['errors'], 3).tolist()}; "
            f"local winner reference {np.round(row['local_reference_errors'], 3).tolist()}; "
            f"joint C/N Q {row['joint_cn_mahalanobis_q']:.3f}.")
    summary_lines += ["", "These available evaluations test transfer of selected parameter "
                      "vectors only; they do not establish universal parameter–climate relations.", "",
        "## Definitions and interpretation",
        "",
        "GPP and SR errors are root-mean-square date-wise residuals divided by published combined marginal sigma. C and N errors are absolute depth-adjusted log-stock ratios divided by the square root of their respective published log-covariance diagonals. Signed physical-unit flux bias, predicted stocks, relative stock errors and joint C/N Mahalanobis Q remain separate in the machine-readable candidate products.",
        "",
        "Parameter-family clustering uses only prior-unit parameter coordinates. Rank-minimax selection uses tied percentile ranks over the complete deduplicated site candidate set. Family counts, target frequencies and the 1-IQR-selected/IQR-Sobol restriction are descriptive candidate-set properties, not posterior probabilities or identifiability estimates.",
        "",
        "Candidate compensation correlations and plots compare fresh pre-calibration Sobol geometry with explored states within and across descriptive families. They suggest possible compensation but do not demonstrate causal pool-specific responses. The C/N magnitude and conditional-contrast decomposition uses the fixed covariance; observed and predicted C:N ratios are reported separately.",
        "",
        ("The PPE2 envelope uses 819 development members only. The approved PPE2 depth operator uses all 1,024 preprocessing members, so its protected 205 members are not independent combined surrogate-plus-depth validation data. SOAP GPP uses the published DT-only observation and fixed 10% relative-error fallback. No new ELM simulation was performed."
         if fixture else
         "The 819-member PPE1 envelope uses development members only. The fixed PPE1 depth operator used all 1,024 preprocessing members, so its protected 205 members are not independent combined-operator evaluation data. No compatible default ELM four-observable baseline was verified for this iteration. No new ELM run or PPE2 integration was performed."),
        "",
        "## Reproducibility and limitations",
        "",
        (f"The source-identity and proposal-accounting reports, exact target/population/run/seed/walker/step origins, fixture vectors, predictions, metrics, descriptive family outputs, Pareto fronts and plotting data are under `products/`, `fixtures/`, and `{output_root.relative_to(root)}/`."
         if fixture else
         "The source-identity and proposal-accounting reports, exact target/population/run/seed/walker/step origins, parameter vectors, predictions, metrics, family assignments, Pareto fronts and plotting data are under `products/`, `runs/`, `figures/` and `cross_site/`. Plotting code is `model_ELM/mcmc_calibration_figures.py`; independently executable stage entry points are `initialize_calibration.py`, `sample_calibration.py` and `postprocess_calibration.py`."),
        "",
        ("The integration chains contain eight steps each. Movement, boundary occupancy and descriptive cross-population comparison are in `chain_health.json` and F11. Convergence, production family qualification, posterior distributions and calibrated uncertainty intervals are not assessable from these fixtures."
         if fixture else
         "The production ensembles remain finite explored runs of 2,048 steps. Movement, stationarity, tau/ESS where estimable, boundary occupancy and cross-population agreement are in `chain_health.json` and F11. Technical validity and reproducible candidate selection do not establish mathematical convergence or calibrated uncertainty intervals. Poor absolute fit and unresolved family separation remain valid scientific outcomes."),
        "",
        ("Four-site PPE2 production calibration remains separately authorized. This synthesis records bounded integration fixtures and cannot establish posterior convergence or production candidate validity."
         if fixture else
         "PPE2 integration still needs a compatible validated four-site coupled surrogate, PPE2-specific held-out flux and joint C/N uncertainty, PPE2 depth products, published site observations and forcing/history alignment, plus explicit prior/release/support bindings. The seven non-ABBY/JERC sites require their own compatible observation, surrogate, uncertainty, depth and forcing products. These are later contracts."),
        "",
        "## Supported, rejected and unresolved conclusions",
        "",
        ("Supported: the configured sites have technically valid recorded fixture runs and reproducible four-error Pareto selection where their site gates pass. Fresh Sobol and explored fixture errors are descriptive; neither set is a posterior sample."
         if fixture else
         "Supported: the configured sites have technically valid recorded candidate runs and reproducible four-error Pareto selection where their site gates pass. Fresh Sobol and explored error distributions quantify candidate improvement without treating the explored set as a probability sample."),
        "",
        "Family qualification is reported separately for each site under the frozen criteria. Small linkage groups remain descriptive outliers. A singleton selected-IQR restriction cannot establish parameter identifiability.",
        "",
        "Unresolved unless separately established: mathematical convergence, family-wide equifinality, universal parameter transfer, causal parameter compensation and calibrated uncertainty. Selected-pair equivalence requires at least two representatives; site-specific absolute fit must be judged from its reported errors.",
        "",
    ]
    summary_path = output_root / "summary.md"
    with summary_path.open("x", encoding="utf-8") as stream:
        stream.write("\n".join(summary_lines))
    report = {"schema": "mcmc-calibration-synthesis-v1", "sites": sites,
              "run_kind": config.get("run_kind", "historical_ppe1_production"),
              "transfer_evaluations": len(transfers),
              "site_reports": {site: products[site]["report"] for site in sites},
              "figure_groups": list(figures),
              "output_root": str(output_root),
              "plotting_manifest_sha256": sha256_file(output_root / "figures" / "plotting_manifest.json"),
              "selected_vectors_sha256": sha256_file(output_root / "products" / "selected_parameter_vectors.json"),
              "summary_sha256": sha256_file(summary_path),
              "candidate_release": ("integration_validation_fixture_only"
                                    if fixture else "technical_candidates_with_explicit_convergence_limits")}
    report_path = output_root / "cross_site" / "synthesis_report.json"
    write_json_exclusive(report_path, report)
    if fixture:
        write_json_exclusive(output_root / "COMPLETE.json", {
            "schema": "mcmc-calibration-fixture-synthesis-completion-v1",
            "run_kind": "integration_validation_fixture",
            "scientific_configuration_sha256": config["_validated_source_sha256"],
            "site_count": len(sites), "transfer_evaluations": len(transfers),
            "synthesis_report_sha256": sha256_file(report_path),
            "plotting_manifest_sha256": sha256_file(
                output_root / "figures" / "plotting_manifest.json"),
            "selected_vectors_sha256": sha256_file(
                output_root / "products" / "selected_parameter_vectors.json"),
            "summary_sha256": sha256_file(summary_path),
        })
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--attempt", type=int, default=1)
    args = parser.parse_args()
    report = synthesize(args.config, attempt=args.attempt)
    print(f"CALIBRATION_SYNTHESIS_PASS sites={','.join(report['sites'])} "
          f"transfer={report['transfer_evaluations']}", flush=True)


if __name__ == "__main__":
    main()
