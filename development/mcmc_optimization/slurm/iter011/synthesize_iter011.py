#!/usr/bin/env python3
"""Scientific candidate-family analysis and compact Iter011 synthesis."""
from __future__ import annotations

import json
from pathlib import Path

import emcee
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.special import expit

from common_iter011 import require, read_json, settings, site_posterior, write_json
from model_ELM.mcmc_parameter_families import (
    nearest_prior_unit_family, nondominated_error_indices,
)
from prepare_iter011 import evaluate_inventory


def _candidate_key(row: dict) -> tuple:
    return (row["target_id"], int(row["family"]), row["origin"],
            int(row["source_task"]), int(row["step"]), int(row["walker"]))


def _offer(best: dict, candidate: dict) -> None:
    key = (candidate["target_id"], candidate["family"])
    if key not in best or candidate["physical_target_score"] > best[key]["physical_target_score"]:
        best[key] = candidate


def source_candidates(site: str, cfg: dict, route: dict, centers: np.ndarray) -> list[dict]:
    root = Path(cfg["runtime_root"])
    prep = root / "preparation" / site
    retained = read_json(root / "likelihood" / site / "retained_rescore.json")
    inventory = read_json(prep / "inventory.json")["candidates"]
    best: dict[tuple[str, int], dict] = {}
    for row in retained["region_winners"]:
        target = row["target"]
        if target not in route["retained"]:
            continue
        _offer(best, {"target_id": target, "family": int(row["region"]),
                      "origin": "Iter009 retained", "source_task": row["task"],
                      "step": row["step"], "walker": row["walker"],
                      "sampler": row["sampler"],
                      "physical_target_score": row["score"]})
    units = np.asarray([row["unit"] for row in inventory], dtype=np.float64)
    families = nearest_prior_unit_family(units, centers)
    for row, family in zip(inventory, families):
        for target in route["retained"]:
            _offer(best, {"target_id": target, "family": int(family),
                          "origin": "Iter011 inventory", "source_task": row["source_task"],
                          "step": row["step"], "walker": row["walker"],
                          "sampler": row["sampler"],
                          "physical_target_score": row["scores"][target]})
    for task in range(6):
        target = route["retained"][task // 2]
        gate_root = root / "validation"
        passing = [attempt for attempt in range(1, 8)
                   if (gate_root / f"sample_{site}_{task}_attempt_{attempt}_pass.json").is_file()]
        require(len(passing) == 1, "exactly one passed short-chain attempt")
        attempt = passing[0]
        gate = read_json(gate_root / f"sample_{site}_{task}_attempt_{attempt}_pass.json")
        require(gate["result"] == "pass" and gate["work"] ==
                f"sample_{site}_{task}_attempt_{attempt}", "short-chain work gate")
        path = root / "validation" / site / "chains" / f"task_{task:02d}" / f"attempt_{attempt:03d}"
        report = read_json(path / "sample_report.json")
        require(report["result"] == "pass" and report["target_id"] == target and
                report["proposals"] == 8192 and report["attempt"] == attempt,
                "short chain validation report")
        backend = emcee.backends.HDFBackend(str(path / "active_backend.h5"), read_only=True)
        require(backend.iteration == 128 and backend.shape == (64, 18), "short chain state")
        chain = backend.get_chain()
        blob = backend.get_blobs()
        scores = np.asarray(blob["log_physical_posterior"], dtype=np.float64).reshape(-1)
        unit = expit(chain.reshape(-1, 18))
        families = nearest_prior_unit_family(unit, centers)
        for family in range(len(centers)):
            indices = np.flatnonzero((families == family) & np.isfinite(scores))
            if not len(indices):
                continue
            index = int(indices[np.argmax(scores[indices])])
            step_index, walker = np.unravel_index(index, (128, 64))
            _offer(best, {"target_id": target, "family": family,
                          "origin": "Iter011 short validation", "source_task": task,
                          "step": int(step_index + 1), "walker": int(walker),
                          "sampler": chain[step_index, walker].tolist(),
                          "physical_target_score": float(scores[index])})
    return list(best.values())


def equifinality(site: str, posterior, selected: list[dict], prediction: dict) -> list[dict]:
    sigma_g = np.sqrt(posterior.gpp_operator.observation_sigma**2 +
                      posterior.gpp_operator.surrogate_rmse**2)
    sigma_s = np.sqrt(posterior.sr_operator.observation_sigma**2 +
                      posterior.sr_operator.surrogate_rmse**2)
    covariance = posterior.observations.soil_cn.covariance_by_cv[.30]
    pairs = []
    for i, left in enumerate(selected):
        for j in range(i + 1, len(selected)):
            right = selected[j]
            if left["target_id"] != right["target_id"] or left["family"] == right["family"]:
                continue
            distance = float(np.linalg.norm(np.asarray(left["unit"]) - right["unit"]) / np.sqrt(18))
            gpp = float(np.sqrt(np.mean(((prediction["gpp"][i] - prediction["gpp"][j]) / sigma_g)**2)))
            sr = float(np.sqrt(np.mean(((prediction["sr"][i] - prediction["sr"][j]) / sigma_s)**2)))
            cn = np.log(left["depth_predicted_cn"]) - np.log(right["depth_predicted_cn"])
            cn_distance = float(np.sqrt(cn @ np.linalg.solve(covariance, cn)))
            flags = {"GPP": gpp <= .5, "SR": sr <= .5, "CN": cn_distance <= 1.0}
            label = ("full" if all(flags.values()) else
                     "partial" if any(flags.values()) else "materially_different") if distance >= .1 else "unresolved_parameter_separation"
            pairs.append({"target_id": left["target_id"], "families": [left["family"], right["family"]],
                          "parameter_rms_prior_unit_distance": distance,
                          "gpp_rms_sigma_distance": gpp, "sr_rms_sigma_distance": sr,
                          "cn_mahalanobis_distance": cn_distance,
                          "observable_equivalence": flags, "label": label})
    return pairs


def pareto(site: str, inventory: list[dict], selected: list[dict]) -> dict:
    combined = []
    for row in inventory:
        combined.append({"origin": "Iter011 inventory", "source_task": row["source_task"],
                         "step": row["step"], "walker": row["walker"],
                         "gpp_standardized_rmse": row["gpp_standardized_rmse"],
                         "sr_standardized_rmse": row["sr_standardized_rmse"],
                         "carbon_absolute_relative_error": abs(row["carbon_relative_error"]),
                         "nitrogen_absolute_relative_error": abs(row["nitrogen_relative_error"]),
                         "joint_cn_mahalanobis_q": row["joint_cn_mahalanobis_q"]})
    for row in selected:
        combined.append({"origin": row["origin"], "source_task": row["source_task"],
                         "step": row["step"], "walker": row["walker"],
                         "target_id": row["target_id"], "family": row["family"],
                         "gpp_standardized_rmse": row["gpp_standardized_rmse"],
                         "sr_standardized_rmse": row["sr_standardized_rmse"],
                         "carbon_absolute_relative_error": abs(row["carbon_relative_error"]),
                         "nitrogen_absolute_relative_error": abs(row["nitrogen_relative_error"]),
                         "joint_cn_mahalanobis_q": row["joint_cn_mahalanobis_q"]})
    keys = ("gpp_standardized_rmse", "sr_standardized_rmse",
            "carbon_absolute_relative_error", "nitrogen_absolute_relative_error")
    errors = np.asarray([[row[key] for key in keys] for row in combined], dtype=np.float64)
    front = nondominated_error_indices(errors)
    ranks = np.column_stack([np.argsort(np.argsort(errors[:, i], kind="stable"), kind="stable")
                             / max(1, len(errors) - 1) for i in range(4)])
    balance = np.max(ranks, axis=1)
    best = int(front[np.argmin(balance[front])])
    return {"schema": "iter011-scientific-pareto-v1", "site": site,
            "metrics": list(keys), "candidate_count": len(combined),
            "nondominated_count": len(front),
            "nondominated": [{"index": int(index), **combined[index]} for index in front],
            "best_explored_balance": {"index": best, "maximum_metric_rank_percentile": float(balance[best]),
                                      **combined[best]},
            "note": "Explored-state Pareto and rank balance are descriptive; not posterior probability or a certified global optimum."}


def site_analysis(site: str, cfg: dict) -> dict:
    root = Path(cfg["runtime_root"])
    route = read_json(root / "likelihood" / site / "routing.json")
    topology = read_json(Path(cfg["iter010_root"]) / "diagnostics" / site / "topology.json")
    centers = np.asarray(topology["region_centers_prior_unit"], dtype=np.float64)
    candidates = source_candidates(site, cfg, route, centers)
    require(0 < len(candidates) <= 9 if site == "ABBY" else 0 < len(candidates) <= 6,
            "bounded family-target winners")
    posterior = site_posterior(site)
    evaluated, predictions = evaluate_inventory(site, posterior, route, candidates)
    source_bound = cfg["source_replay_parity"]["flux_and_physical_absolute"]
    for old, new in zip(candidates, evaluated):
        require(abs(old["physical_target_score"] - new["scores"][old["target_id"]]) <= source_bound,
                "explored family winner current-target parity")
    save = root / "diagnostics" / site
    prediction_path = save / "family_daily_predictions.npz"
    require(not prediction_path.exists(), "family prediction overwrite")
    np.savez_compressed(prediction_path, **predictions)
    pairwise = equifinality(site, posterior, evaluated, predictions)
    inventory = read_json(root / "preparation" / site / "inventory.json")["candidates"]
    front = pareto(site, inventory, evaluated)
    write_json(save / "pareto.json", front)
    result = {"schema": "iter011-family-analysis-v1", "site": site,
              "descriptive_region_count": len(centers),
              "families_materially_separated": site == "ABBY",
              "parameter_names": list(posterior.prior.names),
              "parameter_rows": [
                  {"target_id": row["target_id"], "family": row["family"],
                   "origin": row["origin"],
                   "decomposition_rates": {name: row["physical"][index]
                                           for index, name in enumerate(posterior.prior.names[:8])},
                   "transfer_fractions": {name: row["physical"][index]
                                          for index, name in enumerate(posterior.prior.names[8:14], start=8)}}
                  for row in evaluated],
              "selected": evaluated, "pairwise": pairwise,
              "pareto_count": front["nondominated_count"],
              "best_balance": front["best_explored_balance"],
              "full_chain_comparison_evaluations": len(evaluated),
              "limitations": ("ABBY regions are descriptive and disconnected modes are unproven"
                              if site == "ABBY" else
                              "JERC split may be a correlated ridge; family-wide equivalence is unresolved")}
    write_json(save / "families.json", result)
    return result


def plot_site(site: str, root: Path, result: dict, temporal: dict, proposal: dict) -> None:
    colors = {"L0": "#1f77b4", "L1": "#ff7f0e", "W4": "#2ca02c", "W8": "#d62728"}
    fig, axes = plt.subplots(2, 2, figsize=(11, 8))
    for row in result["selected"]:
        color = colors[row["target_id"]]
        axes[0, 0].scatter(row["gpp_standardized_rmse"], row["sr_standardized_rmse"],
                           color=color, marker=f"${row['family']}$", s=80)
        axes[0, 1].scatter(abs(row["carbon_relative_error"]), abs(row["nitrogen_relative_error"]),
                           color=color, marker=f"${row['family']}$", s=80)
    axes[0, 0].set(xlabel="GPP standardized RMSE", ylabel="SR standardized RMSE",
                   title=f"{site} explored family winners")
    axes[0, 1].set(xlabel="absolute C relative error", ylabel="absolute N relative error",
                   title="Individual stock errors; number is descriptive family")
    for target, color in colors.items():
        if any(row["target_id"] == target for row in result["selected"]):
            axes[0, 0].scatter([], [], color=color, label=target)
    axes[0, 0].legend(title="target")
    for group, color in (("GPP", "#1f77b4"), ("SR", "#d62728")):
        value = temporal["groups"][group]
        axes[1, 0].plot([0, 1], [value["median_detrended_lag1_early"],
                               np.nan if value["median_detrended_lag1_late"] is None
                               else value["median_detrended_lag1_late"]],
                        marker="o", color=color, label=group)
        if value["median_absolute_innovation_lag1_late"] is not None:
            axes[1, 0].scatter([2], [value["median_absolute_innovation_lag1_late"]],
                               color=color, marker="x")
    axes[1, 0].set(xticks=[0, 1, 2], xticklabels=["2018–21 residual", "2022–24 residual", "2022–24 |innovation|"],
                   ylabel="median lag-1 correlation", title="Diagnostic detrending only")
    axes[1, 0].tick_params(axis="x", rotation=15)
    axes[1, 0].legend(title="flux")
    moves = ("DEMove", "DESnookerMove")
    labels = ("GPP", "SR", "C/N")
    for move, marker in (("DEMove", "o"), ("DESnookerMove", "s")):
        rows = [row for row in proposal["rows"] if row["move"] == move]
        medians = [float(np.median([row["component_deltas"][component]["median_absolute"]
                                    for row in rows])) for component in
                   ("log_likelihood_gpp", "log_likelihood_sr", "log_likelihood_cn")]
        axes[1, 1].plot(labels, medians, marker=marker, label=move)
    axes[1, 1].set(ylabel="median across window median |Δ log likelihood|",
                   title="Proposal component influence; raw target scale")
    axes[1, 1].legend(title="move")
    fig.tight_layout()
    fig.savefig(root / "figures" / f"{site}_iter011_science.png", dpi=150)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(12, max(3, .45 * len(result["selected"]))))
    unit = np.asarray([row["unit"][:14] for row in result["selected"]], dtype=float)
    image = ax.imshow(unit, aspect="auto", vmin=0, vmax=1, cmap="viridis")
    ax.set_xticks(np.arange(14), result["parameter_names"][:14], rotation=45, ha="right")
    ax.set_yticks(np.arange(len(unit)), [f"{row['target_id']} R{row['family']}"
                                          for row in result["selected"]])
    ax.set(title=f"{site} decomposition rates and transfer fractions of explored family winners",
           xlabel="PPE1 physical parameter (first eight rates, next six fractions)",
           ylabel="target and descriptive family")
    fig.colorbar(image, ax=ax, label="prior-unit coordinate")
    fig.tight_layout()
    fig.savefig(root / "figures" / f"{site}_parameter_families.png", dpi=150)
    plt.close(fig)


def write_summary(root: Path, cfg: dict, by_site: dict) -> None:
    lines = ["# Iter011 — Likelihood assessment and calibration production preparation", "",
             "All candidates below are explored states under specified targets. Neither site has a converged posterior. W4/W8 are generalized calibration-objective sensitivities. The 2022–2024 residual comparison is not independent validation because representative parameters were selected using the full record.", "",
             "## Compact hypothesis assessment", "",
             "| Hypothesis and metric definition | Numerical result | Interpretation | Verdict |",
             "| --- | --- | --- | --- |"]
    for site, value in by_site.items():
        temporal = value["temporal"]
        route = value["route"]
        proposal = value["proposal"]
        family = value["family"]
        sensitivity = value["sensitivity"]
        audit = value["source_parity_audit"]
        maximum = audit["maximum_absolute_saved_score_delta"]
        lines.append(f"| {site}: full-inventory source replay, maximum absolute L0/W4/W8 score delta over {audit['inventory_count']} states; bound 5e-5 | "
                     f"{maximum['L0']:.6g} / {maximum['W4']:.6g} / {maximum['W8']:.6g} | "
                     "Approved numerical source-replay class only; current-target predictions and strict prior/C/N gates retained | "
                     f"{'supported' if audit['within_approved_bounds'] else 'rejected'} |")
        for group in ("GPP", "SR"):
            item = temporal["groups"][group]
            reduction = item["innovation_reduction_fraction"]
            metric = (f"{item['median_detrended_lag1_early']:.3f} / "
                      f"{item['median_detrended_lag1_late']:.3f}; "
                      f"{reduction:.1%} reduction" if reduction is not None else
                      "insufficient later-period adjacent pairs; innovation unavailable")
            interpretation = ("later period ineligible; independence retained"
                              if item.get("insufficient_comparison_period", False) else
                              "L1 correlation retained" if item["qualifies"] else
                              "independence retained")
            verdict = ("unresolved" if item.get("insufficient_comparison_period", False) else
                       "supported" if item["qualifies"] else "rejected")
            lines.append(f"| {site} {group}: fixed AR(1) screen; median detrended lag-1 in 2018–21 / 2022–24, later innovation reduction | "
                         f"{metric} | {interpretation}; "
                         f"actual adjacent-day pairs are in temporal.json | "
                         f"{verdict} |")
        lines.append(f"| {site}: alternative target routing | {', '.join(route['retained'])} | "
                     "L0 baseline remains; W4/W8 label generalized objectives | supported |")
        counts = {component: sum(row["dominant_per_observation_group"] == component
                                 for row in sensitivity["rows"])
                  for component in ("GPP", "SR", "CN")}
        lines.append(f"| {site}: parameter perturbation dominance over {len(sensitivity['rows'])} state×coordinate×step comparisons | "
                     f"GPP {counts['GPP']}; SR {counts['SR']}; C/N {counts['CN']} | "
                     "Per-parameter signed slopes, prior effects and curvature are in sensitivity.json | supported |")
        for move in ("DEMove", "DESnookerMove"):
            rows = [row for row in proposal["rows"] if row["move"] == move]
            accepted = sum(row["accepted"] for row in rows)
            total = sum(row["proposals"] for row in rows)
            median_comp = float(np.median([row["median_compensation_ratio"] for row in rows]))
            lines.append(f"| {site} {move}: proposal acceptance and component compensation; median of four window medians | "
                         f"{accepted}/{total} accepted; compensation {median_comp:.3f} | "
                         "Accepted and rejected proposals included; DE omission probabilities only | supported |")
        labels = {label: sum(row["label"] == label for row in family["pairwise"])
                  for label in ("full", "partial", "materially_different", "unresolved_parameter_separation")}
        lines.append(f"| {site}: explored family equivalence under matched target, with flux ≤0.5 sigma and C/N ≤1 Mahalanobis | "
                     f"{family['descriptive_region_count']} regions; full/partial/different/unresolved pairs "
                     f"{labels['full']}/{labels['partial']}/{labels['materially_different']}/{labels['unresolved_parameter_separation']} | "
                     f"{family['limitations']} | {'supported' if site == 'ABBY' else 'unresolved'} |")
    lines.extend(["", "## Parameter-specific observational dominance", "",
                  "Counts below cover all representative states and both 0.01/0.05 prior-unit perturbation sizes. Dominance uses absolute local likelihood slope divided by the number of eligible GPP or SR observations; C/N is one joint stock observation. Ties use GPP, SR, then C/N order. Signed slopes, curvature, one-sided boundary treatment and conditional-prior effects are in `sensitivity.json`.", "",
                  "| PPE1 parameter | ABBY: GPP / SR / C/N counts (dominant) | JERC: GPP / SR / C/N counts (dominant) |",
                  "| --- | --- | --- |"])
    for name in by_site["ABBY"]["sensitivity"]["parameter_names"]:
        cells = []
        for site in ("ABBY", "JERC"):
            rows = [row for row in by_site[site]["sensitivity"]["rows"]
                    if row["parameter"] == name]
            counts = {group: sum(row["dominant_per_observation_group"] == group
                                 for row in rows) for group in ("GPP", "SR", "CN")}
            dominant = max(("GPP", "SR", "CN"), key=lambda group: counts[group])
            cells.append(f"{counts['GPP']} / {counts['SR']} / {counts['CN']} ({dominant})")
        lines.append(f"| {name} | {cells[0]} | {cells[1]} |")
    lines.extend(["", "## Scientific candidates and limits", "",
                  "GPP/SR errors are RMSE of daily observation-minus-prediction divided by published marginal sigma. C/N errors are absolute relative errors of depth-adjusted stock predictions; joint C/N Q is reported separately. The Pareto filter minimizes all four errors without an absolute-score comparison across targets.", "",
                  "| Site | Explored nondominated candidates | Best rank-balanced explored candidate | GPP / SR standardized RMSE | Absolute C / N relative error | Joint C/N Q |",
                  "| --- | ---: | --- | ---: | ---: | ---: |"])
    for site, value in by_site.items():
        best = value["family"]["best_balance"]
        lines.append(f"| {site} | {value['family']['pareto_count']} | {best['origin']} task {best['source_task']} step {best['step']} | "
                     f"{best['gpp_standardized_rmse']:.3f} / {best['sr_standardized_rmse']:.3f} | "
                     f"{best['carbon_absolute_relative_error']:.3f} / {best['nitrogen_absolute_relative_error']:.3f} | "
                     f"{best['joint_cn_mahalanobis_q']:.3f} |")
    lines.extend(["", "Family-best physical target states, parameter vectors, decomposition-rate and transfer-fraction contrasts, all unfavorable runs, detailed Pareto members, and full/partial pair labels are retained under `diagnostics/{site}/` and `likelihood/{site}/`. Family/seed frequencies have no posterior-probability interpretation. Short chains establish technical execution and movement only; they do not rank sampler efficiency or establish convergence, a global MAP or credible intervals.", "",
                  "## Supporting figures", "",
                  "Each `{site}_iter011_science.png` uses target colors L0 blue, L1 orange, W4 green and W8 red; marker numbers identify descriptive families. Upper panels show standardized GPP versus SR RMSE and absolute C versus N relative error. Lower left shows detrended lag-1 residual correlations by period and later absolute innovation correlation. Lower right shows proposal component magnitudes by move, as medians across the four predeclared window medians. Each `{site}_parameter_families.png` shows the eight decomposition rates and six transfer fractions as prior-unit coordinates for each target/family; the colorbar spans 0–1, and full physical values are in `families.json`. Full date, normalization, pair-count and uncertainty details are in the JSON tables.", "",
                  "## Other campaign sites", "",
                  "Published observation release_0002 and coupled PPE1 release_0001 contain ABBY/JERC only. For every site below, site-specific GPP/SR/soil observations and QC, compatible coupled surrogate support, held-out flux and joint C/N uncertainty, full-PPE1 depth fractions/covariance, and validated no-leap forcing/history alignment remain outstanding. Monthly forcing files exist but their content and overlap are not yet validated.", "",
                  "| Site | Monthly forcing files present | Published four-observable calibration inputs |",
                  "| --- | --- | --- |"])
    for site in ("OSBS", "SOAP", "RMNP", "TALL", "TEAK", "WREF", "YELL"):
        period = "2018–2024 (84)" if site in ("OSBS", "SOAP", "RMNP", "TALL") else "2019–2024 (72)"
        lines.append(f"| {site} | {period} | Missing/unvalidated as listed above |")
    lines.extend(["", "## Proposed Iter012 production design — not executed", "",
                  "Fresh M3 64-walker, 2,048-step chains with checkpoints every 512; six prepared independent populations per site and three retained targets per site. Two 18-task arrays make 36 chains and 4,718,592 proposals, with new recorded seeds. Proposed allocation is 4 CPUs and CPU-derived 20 GB per task, ABBY 36 h and JERC 18 h, subject to measured Iter011 throughput. Apply the family post-processing to all completed chains. Candidate release requires technical validity, interpretable predictions and explicit convergence limitations; full convergence remains desirable but is not a mandatory candidate gate. Iter012 requires separate approval.", ""])
    with (root / "summary.md").open("x", encoding="utf-8") as stream:
        stream.write("\n".join(lines))


def main() -> None:
    cfg, _, _ = settings()
    root = Path(cfg["runtime_root"])
    by_site = {}
    total_new = 0
    for site in cfg["sites"]:
        family = site_analysis(site, cfg)
        total_new += family["full_chain_comparison_evaluations"]
        temporal = read_json(root / "diagnostics" / site / "temporal.json")
        proposal = read_json(root / "diagnostics" / site / "proposal_influence.json")
        sensitivity = read_json(root / "diagnostics" / site / "sensitivity.json")
        source_parity_audit = read_json(root / "likelihood" / site / "source_parity_audit.json")
        route = read_json(root / "likelihood" / site / "routing.json")
        by_site[site] = {"family": family, "temporal": temporal,
                         "proposal": proposal, "sensitivity": sensitivity, "route": route,
                         "source_parity_audit": source_parity_audit}
        plot_site(site, root, family, temporal, proposal)
    require(total_new <= 54, "extra science evaluation budget")
    write_summary(root, cfg, by_site)
    write_json(root / "validation" / "synthesis_report.json", {
        "schema": "iter011-synthesis-v1", "result": "pass",
        "extra_science_evaluations": total_new,
        "sites": {site: {"retained": value["route"]["retained"],
                         "family_candidates": len(value["family"]["selected"]),
                         "pareto_candidates": value["family"]["pareto_count"]}
                  for site, value in by_site.items()},
    })
    print(f"ITER011_SYNTHESIS_PASS comparisons={total_new}", flush=True)


if __name__ == "__main__":
    main()
