#!/usr/bin/env python3
"""Rescore retained states and prepare six bounded, reusable populations/site."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import emcee
import numpy as np
from scipy.special import expit

from common_iter011 import (
    SITE_INDEX, TARGET_INDEX, require, read_json, settings, site_posterior, write_json,
)
from model_ELM.mcmc_three_stage_artifacts import sha256_file
from model_ELM.mcmc_parameter_families import nearest_prior_unit_family
from model_ELM.mcmc_three_stage_likelihood import (
    FixedLikelihoodTarget, fixed_gap_ar1_gaussian_log_likelihood, gaussian_log_likelihood,
    joint_cn_log_likelihood,
)


def source_rows(site: str, cfg: dict) -> tuple[list[dict], dict[int, dict]]:
    old = Path(cfg["iter009_root"])
    tasks = read_json(old / "manifests" / f"{site}_tasks.json")["tasks"]
    topology = read_json(Path(cfg["iter010_root"]) / "diagnostics" / site / "topology.json")
    labeled = {int(row["task"]): row for row in topology["runs"]}
    require(len(tasks) == len(labeled) == 30, "retained task inventory")
    return tasks, labeled


def backend_for(site: str, task: int, cfg: dict):
    path = Path(cfg["iter009_root"]) / "chains" / site / f"task_{task:02d}" / "attempt_001"
    identity = read_json(path / "identity.json")
    completed = read_json(path / "COMPLETED.json")
    require(identity["site"] == site and identity["prior_id"] == "ppe1" and
            identity["coordinate_system_id"] == "ppe1_prior_unit_logit_boundary_v2",
            "source run target")
    require(completed["decision"] and (path / "active_backend.h5").is_file(),
            "source run completion")
    backend = emcee.backends.HDFBackend(str(path / "active_backend.h5"), read_only=True)
    require(backend.iteration == 4096 and backend.shape == (64, 18), "source backend dimensions")
    return backend


def scores_from_blobs(blob) -> dict[str, np.ndarray]:
    prior = np.asarray(blob["log_prior"], dtype=np.float64)
    gpp = np.asarray(blob["log_likelihood_gpp"], dtype=np.float64)
    sr = np.asarray(blob["log_likelihood_sr"], dtype=np.float64)
    cn = np.asarray(blob["log_likelihood_cn"], dtype=np.float64)
    return {target: prior + gpp + sr + weight * cn
            for target, weight in (("L0", 1), ("W4", 4), ("W8", 8))}


def _rank_percentile(values: np.ndarray) -> np.ndarray:
    order = np.argsort(-values, kind="stable")
    rank = np.empty(len(values), dtype=np.float64)
    rank[order] = np.arange(len(values), dtype=np.float64) / max(1, len(values) - 1)
    return rank


def retained_rescore(site: str, cfg: dict, tasks: list[dict], labeled: dict[int, dict]) -> dict:
    topology = read_json(Path(cfg["iter010_root"]) / "diagnostics" / site / "topology.json")
    centers = np.asarray(topology["region_centers_prior_unit"], dtype=np.float64)
    require(centers.shape == ((3 if site == "ABBY" else 2), 18),
            "Iter010 descriptive family centers")
    winners: dict[tuple[str, int], dict] = {}
    summaries = []
    total = 0
    for task in tasks:
        task_id = int(task["task_id"])
        backend = backend_for(site, task_id, cfg)
        blob = backend.get_blobs(discard=2048)
        chain = backend.get_chain(discard=2048)
        require(blob.shape == (2048, 64) and chain.shape == (2048, 64, 18),
                "retained source dimensions")
        total += blob.size
        run_median_region = int(labeled[task_id]["assigned_region_of_run_median"])
        state_regions = nearest_prior_unit_family(
            expit(chain.reshape(-1, 18)), centers).reshape(2048, 64)
        score = scores_from_blobs(blob)
        for target, values in score.items():
            finite = np.isfinite(values)
            require(np.any(finite), "finite retained scores")
            maximum = int(np.nanargmax(np.where(finite, values, -np.inf)))
            step_index, walker = np.unravel_index(maximum, values.shape)
            for region in range(len(centers)):
                eligible = finite & (state_regions == region)
                if not np.any(eligible):
                    continue
                region_maximum = int(np.argmax(np.where(eligible, values, -np.inf)))
                region_step, region_walker = np.unravel_index(region_maximum, values.shape)
                candidate = {"target": target, "region": region,
                             "region_assignment": "nearest_Iter010_prior_unit_center_per_state",
                             "run_median_region": run_median_region, "task": task_id,
                             "step": int(region_step + 2049), "walker": int(region_walker),
                             "score": float(values[region_step, region_walker]),
                             "sampler": chain[region_step, region_walker].tolist(),
                             "source_components": {key: float(blob[key][region_step, region_walker])
                                                   for key in ("log_prior", "log_likelihood_gpp",
                                                               "log_likelihood_sr", "log_likelihood_cn")},
                             "source_move": task["move"],
                             "source_initialization": task["initialization"]}
                key = (target, region)
                if key not in winners or candidate["score"] > winners[key]["score"]:
                    winners[key] = candidate
            summaries.append({"task": task_id, "region_of_run_median": run_median_region,
                              "move": task["move"], "initialization": task["initialization"],
                              "target": target, "retained_states": int(values.size),
                              "finite_states": int(np.sum(finite)),
                              "median_score": float(np.median(values[finite])),
                              "maximum_score": float(values[step_index, walker])})
    require(total == 30 * 2048 * 64, "full retained state accounting")
    return {"schema": "iter011-retained-rescore-v1", "site": site,
            "retained_state_count": total, "target_score_evaluations": total * 3,
            "run_target_summaries": summaries,
            "region_winners": list(winners.values()),
            "score_note": "Within-target explored-state scores only; absolute scores across targets are not compared."}


def choose_sources(site: str, cfg: dict, tasks: list[dict], labeled: dict[int, dict]) -> list[dict]:
    regions = sorted({int(row["assigned_region_of_run_median"]) for row in labeled.values()})
    require(len(regions) == (3 if site == "ABBY" else 2), "Iter010 descriptive regions")
    counts = {region: sum(int(row["assigned_region_of_run_median"]) == region
                          for row in labeled.values()) for region in regions}
    quotas = ({regions[0]: 2, regions[1]: 2, regions[2]: 2} if site == "ABBY" else
              {min(regions, key=lambda region: counts[region]): 2,
               max(regions, key=lambda region: counts[region]): 4})
    chosen = []
    for region in regions:
        available = [task for task in tasks if
                     int(labeled[int(task["task_id"])]["assigned_region_of_run_median"]) == region]
        require(len(available) >= quotas[region], "region source ensemble inventory")
        selection = []
        while len(selection) < quotas[region]:
            policy_counts = {policy: sum(row["initialization"] == policy for row in selection)
                             for policy in ("I1", "I2")}
            options = [row for row in available if row not in selection]
            options.sort(key=lambda row: (
                row["move"] != "M3", policy_counts[row["initialization"]],
                -float(labeled[int(row["task_id"])]["median_physical_logp"]),
                int(row["task_id"])))
            selection.append(options[0])
        chosen.extend(selection)
    if site == "JERC":
        minority = min(quotas, key=lambda region: quotas[region])
        chosen.sort(key=lambda row: (int(labeled[int(row["task_id"])]["assigned_region_of_run_median"]) != minority,
                                     int(row["task_id"])))
    else:
        chosen.sort(key=lambda row: (int(labeled[int(row["task_id"])]["assigned_region_of_run_median"]),
                                     int(row["task_id"])))
    require(len(chosen) == 6 and len({row["task_id"] for row in chosen}) == 6,
            "distinct six source ensembles")
    return chosen


def candidate_indices(site: str, population: int, chain: np.ndarray, score: dict[str, np.ndarray]) -> list[int]:
    flat_scores = {key: value.reshape(-1) for key, value in score.items()}
    flat_u = expit(chain.reshape(-1, 18))
    valid = np.logical_and.reduce([np.isfinite(value) for value in flat_scores.values()])
    require(np.sum(valid) >= 80, "candidate source finite support")
    ranks = {key: _rank_percentile(np.where(valid, value, -np.inf)) for key, value in flat_scores.items()}
    shortlist = np.flatnonzero(valid & np.logical_or.reduce(
        [rank <= .10 for rank in ranks.values()]))
    unique = []
    seen = set()
    flat_z = chain.reshape(-1, 18)
    for index in shortlist:
        key = flat_z[index].tobytes()
        if key not in seen:
            seen.add(key)
            unique.append(index)
    shortlist = np.asarray(unique, dtype=np.int64)
    require(len(shortlist) >= 80, "favorable candidate shortlist")
    worst = np.maximum.reduce([rank[shortlist] for rank in ranks.values()])
    selected = []
    for target in ("L0", "W4", "W8"):
        best = int(shortlist[np.argmax(flat_scores[target][shortlist])])
        if best not in selected:
            selected.append(best)
    seed = 110000 + 100 * SITE_INDEX[site] + population
    rng = np.random.default_rng(seed)
    # The seed only breaks exact score/distance ties, never changes the target.
    tie = rng.random(len(shortlist)) * 1e-12
    distance = np.min(np.linalg.norm(
        flat_u[shortlist, None, :] - flat_u[np.asarray(selected)][None, :, :], axis=2), axis=1) / np.sqrt(18)
    while len(selected) < 80:
        utility = .5 * (1.0 - worst) + .5 * distance + tie
        utility[np.isin(shortlist, selected)] = -np.inf
        new = int(shortlist[np.argmax(utility)])
        selected.append(new)
        distance = np.minimum(distance, np.linalg.norm(flat_u[shortlist] - flat_u[new], axis=1) / np.sqrt(18))
    require(len(set(selected)) == 80, "candidate uniqueness")
    return selected


def build_inventory(site: str, cfg: dict, tasks: list[dict], chosen: list[dict],
                    rescored: dict) -> list[dict]:
    inventory = []
    seen = set()
    for population, task in enumerate(chosen):
        task_id = int(task["task_id"])
        backend = backend_for(site, task_id, cfg)
        chain = backend.get_chain(discard=2048)
        blob = backend.get_blobs(discard=2048)
        source_scores = scores_from_blobs(blob)
        indices = candidate_indices(site, population, chain, source_scores)
        for index in indices:
            step_index, walker = np.unravel_index(index, (2048, 64))
            z = chain[step_index, walker]
            key = z.tobytes()
            require(key not in seen, "site candidate uniqueness")
            seen.add(key)
            inventory.append({"kind": "population", "population": population,
                              "source_task": task_id, "step": int(step_index + 2049),
                              "walker": int(walker), "sampler": z.tolist(),
                              "source_scores": {key: float(value[step_index, walker])
                                                for key, value in source_scores.items()},
                              "source_components": {key: float(blob[key][step_index, walker])
                                                    for key in ("log_prior", "log_likelihood_gpp",
                                                                "log_likelihood_sr", "log_likelihood_cn")},
                              "source_move": task["move"],
                              "source_initialization": task["initialization"]})
    anchors = read_json(Path(cfg["iter010_root"]) / "diagnostics" / site / "selected_states.json")["states"]
    extra = [{"sampler": row["sampler"], "role": row["role"], "source_task": row["task"],
              "step": row["step"], "walker": row["walker"],
              "source_components": {key: float(row[key]) for key in
                                    ("log_prior", "log_likelihood_gpp", "log_likelihood_sr",
                                     "log_likelihood_cn")}} for row in anchors]
    extra.extend({"sampler": row["sampler"], "role": f"{row['target']}_region_winner",
                  "source_task": row["task"], "step": row["step"], "walker": row["walker"],
                  "source_components": row["source_components"]}
                 for row in rescored["region_winners"])
    added = 0
    for row in extra:
        z = np.asarray(row["sampler"], dtype=np.float64)
        if z.tobytes() in seen:
            continue
        seen.add(z.tobytes())
        inventory.append({"kind": "anchor", "population": None,
                          "source_task": int(row["source_task"]),
                          "step": int(row["step"]), "walker": int(row["walker"]),
                          "sampler": z.tolist(), "role": row["role"],
                          "source_components": row["source_components"]})
        added += 1
        if added == 32:
            break
    require(len(inventory) <= 512 and added <= 32, "site candidate inventory cap")
    return inventory


def evaluate_inventory(site: str, posterior, route: dict, inventory: list[dict],
                       parity: dict | None = None, audit_path: Path | None = None,
                       reference_states: list[dict] | None = None) -> tuple[list[dict], dict]:
    gpp_op, sr_op = posterior.gpp_operator, posterior.sr_operator
    soil = posterior.observations.soil_cn
    gpp_rows, sr_rows = [], []
    output = []
    audit_rows = []
    for start in range(0, len(inventory), 8):
        batch = inventory[start:start + 8]
        mapped = [posterior.sampling_geometry.map_with_jacobian(np.asarray(row["sampler"]))
                  for row in batch]
        physical = np.asarray([row.physical for row in mapped], dtype=np.float64)
        prior = np.asarray(posterior.prior.log_density(physical), dtype=np.float64)
        require(np.all(np.isfinite(prior)), "inventory prior support")
        inference = posterior.release.engine.predict(
            physical, site=site, forcing=posterior.forcing, time=posterior.time,
            start=posterior.start, end=posterior.end, member_chunk=8,
        )
        require(inference.provenance.get("contains_elm_truth") is False,
                "inventory target-free prediction")
        for local, row in enumerate(batch):
            gpp = gpp_op.aggregate_predictions(np.asarray(inference.gpp[local]), posterior.start)
            sr = sr_op.aggregate_predictions(np.asarray(inference.sr[local]), posterior.start)
            stocks = np.asarray([inference.totsomc[local], inference.totsomn[local]], dtype=np.float64)
            require(np.all(np.isfinite(gpp)) and np.all(np.isfinite(sr)) and
                    np.all(np.isfinite(stocks)) and np.all(stocks > 0), "inventory predictions")
            ll_gpp = gaussian_log_likelihood(gpp_op.observed, gpp, gpp_op.observation_sigma,
                                             gpp_op.surrogate_rmse)
            ll_sr = gaussian_log_likelihood(sr_op.observed, sr, sr_op.observation_sigma,
                                            sr_op.surrogate_rmse)
            ll_cn = joint_cn_log_likelihood(
                soil.observed_stocks, stocks, soil.depth_fraction,
                soil.total_bias_correction, soil.covariance_by_cv[.30],
            )
            scores = {"L0": float(prior[local] + ll_gpp + ll_sr + ll_cn),
                      "W4": float(prior[local] + ll_gpp + ll_sr + 4 * ll_cn),
                      "W8": float(prior[local] + ll_gpp + ll_sr + 8 * ll_cn)}
            if parity is not None:
                require("source_components" in row, "all inventory states have source components")
                source = row["source_components"]
                values = {"log_prior": float(prior[local]),
                          "log_likelihood_gpp": float(ll_gpp),
                          "log_likelihood_sr": float(ll_sr),
                          "log_likelihood_cn": float(ll_cn)}
                deltas = {key: values[key] - source[key] for key in source}
                old_scores = {target: float(source["log_prior"] + source["log_likelihood_gpp"] +
                                            source["log_likelihood_sr"] + weight * source["log_likelihood_cn"])
                              for target, weight in (("L0", 1), ("W4", 4), ("W8", 8))}
                score_deltas = {target: scores[target] - old_scores[target] for target in old_scores}
                if "source_scores" in row:
                    require(all(abs(old_scores[target] - row["source_scores"][target]) <=
                                parity["component_sum_absolute"] for target in old_scores),
                            "saved source component sum")
                audit_rows.append({"inventory_index": len(output), "kind": row["kind"],
                                   "source_task": row["source_task"], "step": row["step"],
                                   "walker": row["walker"], "component_deltas": deltas,
                                   "saved_score_deltas": score_deltas})
            if "L1" in route["retained"]:
                l1_gpp = (ll_gpp if route["gpp_rho"] is None else
                    fixed_gap_ar1_gaussian_log_likelihood(gpp_op.observed, gpp,
                        gpp_op.observation_sigma, gpp_op.surrogate_rmse,
                        posterior.gpp_calendar_days, route["gpp_rho"]))
                l1_sr = (ll_sr if route["sr_rho"] is None else
                    fixed_gap_ar1_gaussian_log_likelihood(sr_op.observed, sr,
                        sr_op.observation_sigma, sr_op.surrogate_rmse,
                        posterior.sr_calendar_days, route["sr_rho"]))
                scores["L1"] = float(prior[local] + l1_gpp + l1_sr + ll_cn)
            depth_stocks = stocks * soil.depth_fraction
            cn_residual = (np.log(soil.observed_stocks) - np.log(depth_stocks)
                           + soil.total_bias_correction)
            cn_factor = np.linalg.cholesky(soil.covariance_by_cv[.30])
            cn_q = float(np.dot(np.linalg.solve(cn_factor, cn_residual),
                                np.linalg.solve(cn_factor, cn_residual)))
            output.append({**{key: value for key, value in row.items() if key != "sampler"},
                           "sampler": row["sampler"], "unit": expit(np.asarray(row["sampler"])).tolist(),
                           "physical": physical[local].tolist(),
                           "log_prior": float(prior[local]), "log_likelihood_gpp_L0": ll_gpp,
                           "log_likelihood_sr_L0": ll_sr, "log_likelihood_cn_L0": ll_cn,
                           "scores": scores, "depth_predicted_cn": depth_stocks.tolist(),
                           "joint_cn_mahalanobis_q": cn_q,
                           "gpp_standardized_rmse": float(np.sqrt(np.mean(
                               ((gpp - gpp_op.observed) / np.sqrt(gpp_op.observation_sigma**2 + gpp_op.surrogate_rmse**2))**2))),
                           "sr_standardized_rmse": float(np.sqrt(np.mean(
                               ((sr - sr_op.observed) / np.sqrt(sr_op.observation_sigma**2 + sr_op.surrogate_rmse**2))**2))),
                           "carbon_relative_error": float(depth_stocks[0] / soil.observed_stocks[0] - 1),
                           "nitrogen_relative_error": float(depth_stocks[1] / soil.observed_stocks[1] - 1)})
            gpp_rows.append(gpp)
            sr_rows.append(sr)
    require(len(output) == len(inventory), "inventory evaluation accounting")
    if parity is not None:
        require(audit_path is not None and reference_states is not None,
                "source replay audit destinations")
        reference_rows = []
        for reference in reference_states:
            matching = [row for row, candidate in zip(audit_rows, inventory)
                        if np.array_equal(np.asarray(candidate["sampler"]),
                                          np.asarray(reference["sampler"]))]
            require(len(matching) == 1, "representative reference in bounded inventory")
            reference_rows.append({"role": reference["role"], "region": reference["region"],
                                   "source_task": reference["task"], "step": reference["step"],
                                   "walker": reference["walker"],
                                   "inventory_index": matching[0]["inventory_index"]})
        require(len(reference_rows) == (8 if site == "ABBY" else 6),
                "all representative reference replays")
        max_components = {key: max(abs(row["component_deltas"][key]) for row in audit_rows)
                          for key in ("log_prior", "log_likelihood_gpp", "log_likelihood_sr",
                                      "log_likelihood_cn")}
        max_scores = {key: max(abs(row["saved_score_deltas"][key]) for row in audit_rows)
                      for key in ("L0", "W4", "W8")}
        rank_change = {}
        for target, weight in (("L0", 1), ("W4", 4), ("W8", 8)):
            source_values = np.asarray([
                row["source_components"]["log_prior"] +
                row["source_components"]["log_likelihood_gpp"] +
                row["source_components"]["log_likelihood_sr"] +
                weight * row["source_components"]["log_likelihood_cn"]
                for row in inventory], dtype=np.float64)
            current_values = np.asarray([row["scores"][target] for row in output],
                                        dtype=np.float64)
            source_order = np.argsort(-source_values, kind="stable")
            current_order = np.argsort(-current_values, kind="stable")
            source_rank = np.empty(len(output), dtype=np.int64)
            current_rank = np.empty(len(output), dtype=np.int64)
            source_rank[source_order] = np.arange(len(output))
            current_rank[current_order] = np.arange(len(output))
            rank_change[target] = {"source_winner_inventory_index": int(source_order[0]),
                                   "current_winner_inventory_index": int(current_order[0]),
                                   "winner_changed": bool(source_order[0] != current_order[0]),
                                   "changed_rank_count": int(np.sum(source_rank != current_rank)),
                                   "maximum_absolute_rank_change": int(np.max(np.abs(source_rank - current_rank)))}
        within = (max(max_components["log_prior"], max_components["log_likelihood_cn"]) <=
                  parity["prior_and_cn_absolute"] and
                  max(max_components["log_likelihood_gpp"], max_components["log_likelihood_sr"],
                      *max_scores.values()) <= parity["flux_and_physical_absolute"])
        write_json(audit_path, {"schema": "iter011-full-inventory-source-parity-v1",
                                "site": site, "inventory_count": len(audit_rows),
                                "reference_replays": reference_rows,
                                "maximum_absolute_component_delta": max_components,
                                "maximum_absolute_saved_score_delta": max_scores,
                                "source_vs_current_rank_change": rank_change,
                                "bounds": parity, "within_approved_bounds": within,
                                "rows": audit_rows})
        require(within, "full inventory source replay exceeds approved numerical class")
    return output, {"gpp": np.asarray(gpp_rows), "sr": np.asarray(sr_rows)}


def select_population(site: str, population: int, scored: list[dict]) -> dict:
    eligible = [(index, row) for index, row in enumerate(scored)
                if row["kind"] == "population" and row["population"] == population]
    require(len(eligible) == 80, "population candidate count")
    indices = np.asarray([index for index, _ in eligible], dtype=np.int64)
    unit = np.asarray([row["unit"] for _, row in eligible], dtype=np.float64)
    targets = ("L0", "W4", "W8")
    scores = {key: np.asarray([row["scores"][key] for _, row in eligible]) for key in targets}
    ranks = {key: _rank_percentile(values) for key, values in scores.items()}
    worst = np.maximum.reduce(list(ranks.values()))
    selected = []
    for key in targets:
        best = int(np.argmax(scores[key]))
        if best not in selected:
            selected.append(best)
    while len(selected) < 64:
        distance = np.min(np.linalg.norm(unit[:, None, :] - unit[np.asarray(selected)][None, :, :], axis=2), axis=1) / np.sqrt(18)
        utility = .5 * (1.0 - worst) + .5 * distance
        utility[selected] = -np.inf
        selected.append(int(np.argmax(utility)))
    chosen = [eligible[index][1] for index in selected]
    chosen_u = unit[selected]
    span = np.ptp(chosen_u, axis=0)
    singular = np.linalg.svd(chosen_u - np.mean(chosen_u, axis=0), compute_uv=False)
    distances = np.linalg.norm(chosen_u[:, None, :] - chosen_u[None, :, :], axis=2)
    np.fill_diagonal(distances, np.inf)
    separation = float(np.min(distances))
    require(np.all(span > 1e-6) and singular[-1] / singular[0] > 1e-6 and separation > 0,
            "walker rank, span and distinctness")
    return {"population": population, "inventory_indices": indices[selected].tolist(),
            "source_tasks": sorted({row["source_task"] for row in chosen}),
            "seed": 110000 + 100 * SITE_INDEX[site] + population,
            "minimum_coordinate_span": float(np.min(span)),
            "rank_ratio": float(singular[-1] / singular[0]),
            "minimum_prior_unit_separation": float(separation),
            "sampler": np.asarray([row["sampler"] for row in chosen]),
            "unit": chosen_u, "physical": np.asarray([row["physical"] for row in chosen])}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--site", choices=("ABBY", "JERC"), required=True)
    args = parser.parse_args()
    site = args.site
    cfg, _, _ = settings()
    root = Path(cfg["runtime_root"])
    route = read_json(root / "likelihood" / site / "routing.json")
    require(route["retained"] in (["L0", "L1", "W8"], ["L0", "W4", "W8"]),
            "three-target routing")
    tasks, labeled = source_rows(site, cfg)
    rescored = retained_rescore(site, cfg, tasks, labeled)
    write_json(root / "likelihood" / site / "retained_rescore.json", rescored)
    chosen = choose_sources(site, cfg, tasks, labeled)
    inventory = build_inventory(site, cfg, tasks, chosen, rescored)
    posterior = site_posterior(site)
    references = read_json(Path(cfg["iter010_root"]) / "diagnostics" / site /
                           "selected_states.json")["states"]
    scored, predictions = evaluate_inventory(
        site, posterior, route, inventory, cfg["source_replay_parity"],
        root / "likelihood" / site / "source_parity_audit.json", references)
    prep = root / "preparation" / site
    source_target_path = Path(cfg["iter009_root"]) / "preparation/attempt_001" / f"{site}_physical_target.json"
    original_target = read_json(source_target_path)
    require(original_target["site"] == site, "historical target site")
    target_hashes = {}
    for target_id in route["retained"]:
        target = (FixedLikelihoodTarget(target_id, route["gpp_rho"], route["sr_rho"])
                  if target_id == "L1" else FixedLikelihoodTarget(target_id))
        payload = {"schema": "mcmc-iter011-physical-target-v1", "site": site,
                   "source_L0_target_sha256": sha256_file(source_target_path),
                   "source_L0_target": original_target,
                   "likelihood_target": target.identity(),
                   "plan_sha256": cfg["plan_sha256"]}
        path = prep / f"target_{target_id}.json"
        write_json(path, payload)
        target_hashes[target_id] = sha256_file(path)
    write_json(prep / "inventory.json", {"schema": "iter011-inventory-v1", "site": site,
              "count": len(scored), "source_tasks": [row["task_id"] for row in chosen],
              "candidates": scored})
    prediction_path = prep / "inventory_daily_predictions.npz"
    require(not prediction_path.exists(), "inventory prediction overwrite")
    np.savez_compressed(prediction_path, **predictions)
    populations = []
    for index in range(6):
        selected = select_population(site, index, scored)
        path = prep / f"population_{index}.npz"
        require(not path.exists(), "population overwrite")
        np.savez_compressed(path, sampler=selected.pop("sampler"),
                            unit=selected.pop("unit"), physical=selected.pop("physical"),
                            inventory_indices=np.asarray(selected["inventory_indices"], dtype=np.int64))
        selected["path"] = str(path)
        populations.append(selected)
    write_json(prep / "populations.json", {"schema": "iter011-populations-v1",
              "site": site, "count": len(populations), "inventory_count": len(scored),
              "populations": populations, "target_sha256": target_hashes})
    print(f"ITER011_PREPARATION_PASS site={site} inventory={len(scored)} populations=6", flush=True)


if __name__ == "__main__":
    main()
