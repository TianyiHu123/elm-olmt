#!/usr/bin/env python3
"""Bounded, read-only analysis of the sixty immutable Iter009 backends."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time

import emcee
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import cdist, pdist
from scipy.special import expit
from scipy.stats import wasserstein_distance
from sklearn.metrics import silhouette_score

REPO = Path("/xdisk/chopinsong/tianyihu/elm-olmt-mcmc")
CONFIG = Path(os.environ["ITER010_CONFIG"])
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "development/mcmc_optimization/slurm/iter008"))
os.environ.setdefault("ITER008_CONFIG", str(REPO / "development/mcmc_optimization/slurm/iter008/iter008_config.json"))
import run_iter008 as previous
from model_ELM.mcmc_prior import PARAMETER_NAMES
from model_ELM.mcmc_three_stage_artifacts import sha256_file
from model_ELM.mcmc_three_stage_likelihood import gaussian_log_likelihood, joint_cn_log_likelihood

CFG = json.loads(CONFIG.read_text())
ROOT = Path(CFG["runtime_root"])
OLD = Path(CFG["iter009_root"])


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def write_json(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def old_tasks(site):
    doc = json.loads((OLD / "manifests" / f"{site}_tasks.json").read_text())
    rows = doc["tasks"]
    require(len(rows) == 30 and [x["task_id"] for x in rows] == list(range(30)), "task inventory")
    return rows


def source(site, task):
    path = Path(task["output_base"]) / "attempt_001"
    require(path == OLD / "chains" / site / f"task_{task['task_id']:02d}" / "attempt_001", "source path")
    ident = json.loads((path / "identity.json").read_text())
    require(ident["site"] == site and ident["prior_id"] == "ppe1" and
            ident["coordinate_system_id"] == "ppe1_prior_unit_logit_boundary_v2" and
            ident["nwalkers"] == 64 and ident["ndim"] == 18 and
            ident["posterior_target_sha256"] == task["target_sha256"] and
            ident["seed"] == task["sampler_seed"] and
            ident["move_configuration"] == task["move_configuration"], "source identity")
    completed = json.loads((path / "COMPLETED.json").read_text())
    report = json.loads((path / "sample_report.json").read_text())
    require(report["result"] == "pass" and
            completed["identity_sha256"] == sha256_file(path / "identity.json"), "completed source")
    return path, completed, report


def backend_arrays(path):
    backend = emcee.backends.HDFBackend(str(path / "active_backend.h5"), read_only=True)
    require(backend.iteration == 4096 and backend.shape == (64, 18), "backend dimensions")
    chain = backend.get_chain(discard=2048)
    prob = backend.get_log_prob(discard=2048)
    blob = backend.get_blobs(discard=2048)
    require(chain.shape == (2048, 64, 18) and blob.shape == (2048, 64), "retained dimensions")
    component = blob["log_prior"] + blob["log_likelihood_gpp"] + blob["log_likelihood_sr"] + blob["log_likelihood_cn"]
    require(np.max(np.abs(component - blob["log_physical_posterior"])) <= 1e-10, "component identity")
    require(np.max(np.abs(prob - blob["log_physical_posterior"] - blob["log_abs_det_jacobian"])) <= 1e-9, "Jacobian identity")
    return chain, blob


def preflight():
    require(CFG["schema"] == "mcmc-optimization-iter010-config-v1" and
            CFG["maximum_submissions"] == 12 and CFG["additional_submissions"] == 6 and
            CFG["maximum_evaluations_total"] == 24, "approved config")
    require(sha256_file(REPO / "development/mcmc_optimization/MCMC_OPTIMIZATION_PLAN.md") == CFG["plan_sha256"], "plan")
    old_summary = OLD / "diagnostics/summary.md"
    old_validation = OLD / "validation/pooled_iqr_attempt_001.json"
    require(sha256_file(old_summary) == "e6ee00ea241e003be9c6e7f48060c098c52e130919c9eee87a8fbe2b57f1fc42", "Iter009 summary")
    require(sha256_file(old_validation) == "2695b394f2ab09dfe642bdf2036ce885f3d8de73c82abca2f3c3b631d68aeeae", "Iter009 gate")
    require(sha256_file(Path(CFG["snapshot_root"]) / "splits/member_split_1024_v1.json") == "99467dea4d34834c4ea4aaea9e416620cd9bc16310f567f7b7fc1735abe74fce", "development split")
    require(sha256_file(Path(CFG["observation_root"]) / "catalog.json") == "19bdc16534942d74595dfd1545fb20deff135005abc1a5287ab9e64bc1349027", "observation catalog")
    old_cfg, frozen, obs, _ = previous.settings()
    inventory = []
    for site in CFG["sites"]:
        rows = old_tasks(site)
        for row in rows:
            path, completed, report = source(site, row)
            require(completed["backend_sha256"] == sha256_file(path / "active_backend.h5"), "backend hash")
            inventory.append({"site": site, "task": row["task_id"], "move": row["move"],
                              "initialization": row["initialization"], "realization": row["realization"],
                              "backend_sha256": completed["backend_sha256"]})
    timing = {}
    for site in CFG["sites"]:
        row = old_tasks(site)[0]
        path, _, _ = source(site, row)
        chain, blob = backend_arrays(path)
        posterior = previous.posterior_for(site, frozen, obs)
        selected = np.asarray([chain[0, 0], chain[-1, 63]])
        started = time.monotonic()
        checked = posterior.evaluate_sampling_batch(selected)
        elapsed = time.monotonic() - started
        stored = [float(blob["log_physical_posterior"][0, 0]),
                  float(blob["log_physical_posterior"][-1, 63])]
        require(all(abs(x.physical.log_posterior - y) <= 1e-5 for x, y in zip(checked, stored)),
                "preflight full-chain physical posterior parity")
        projected = 5 * elapsed
        require(projected <= 4 * 3600 * .8, "prediction projected walltime")
        timing[site] = {"two_evaluation_seconds": elapsed, "ten_evaluation_projected_seconds": projected}
        del posterior, chain, blob
    # Source metadata is inspected without reading the 819-member data matrix.
    import xarray as xr
    snapshot = {}
    for site in CFG["sites"]:
        data_path = Path(CFG["snapshot_root"]) / "sites" / site / "input_data_v1.nc"
        with xr.open_dataset(data_path, decode_times=False) as ds:
            snapshot[site] = {"path": str(data_path), "dims": dict(ds.sizes),
                              "variables": {key: list(value.dims) for key, value in ds.data_vars.items()}}
    default_audit = {"status": "unavailable_for_four_observable_comparison",
        "checked_candidates": [
            {"source": "development/spinup_forcing_coupling/slurm/iter015/replot_elm_precal_iter015.py and summaries/iter015/ITER015_REPORT.md",
             "finding": "case.output['SR'] from ABBY_ppe6_I20TRCNPRDCTCBC/JERC_ppe6_I20TRCNPRDCTCBC; 14 physical parameters plus fitted sigma, SR-only likelihood, and 26280/52560-hour overlap against 61320-hour forcing; incompatible with PPE1 18-parameter four-observable release_0002 target"},
            {"source": "/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe_vertc",
             "finding": "depth-5 filename inventory found no *default*, *control*, *precal* or *baseline* archived default file; 819/205 PPE1 snapshot is separately available"},
            {"source": "/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ctrl_opt/ABBY",
             "finding": "archived ctrlopt9014 calibrated run, not a documented default four-observable simulation"},
            {"source": "/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ctrl_opt/JERC",
             "finding": "archived ctrlopt9017 calibrated run, not a documented default four-observable simulation"}],
        "rule": "no historical substitution without same-site default identity, forcing, units, no-leap dates and four-observable compatibility"}
    write_json(ROOT / "preflight/source_inventory.json", {"schema": "iter010-preflight-v1", "runs": inventory,
               "snapshot": snapshot, "default_elm_audit": default_audit,
               "evaluation_timing": timing, "source_evaluations": 4,
               "peak_rss_gib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024**2})
    require(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024**2 <= 16.0, "preflight memory headroom")
    print("ITER010_PREFLIGHT_PASS runs=60 evaluations=4", flush=True)


def region_model(run_medians):
    # One point per independent ensemble; interacting walkers never become independent clusters.
    distances = pdist(run_medians)
    tree = linkage(distances, method="average")
    candidates = [{"k": 1, "score": None, "labels": np.zeros(30, dtype=int)}]
    for k in range(2, 5):
        labels = fcluster(tree, k, criterion="maxclust") - 1
        sizes = np.bincount(labels)
        if len(sizes) == k and min(sizes) >= 2:
            score = float(silhouette_score(run_medians, labels))
            candidates.append({"k": k, "score": score, "labels": labels})
    plausible = [x for x in candidates[1:] if x["score"] >= .25]
    selected = max(plausible, key=lambda x: x["score"]) if plausible else candidates[0]
    labels = selected["labels"]
    centers = np.asarray([np.median(run_medians[labels == i], axis=0)
                          for i in range(selected["k"])])
    return selected, centers, [{"k": x["k"], "silhouette": x["score"]} for x in candidates]


def site_topology(site):
    started = time.monotonic()
    rows = old_tasks(site)
    # Iter009 already retained physical ensemble medians and thinned draws; read those compact files.
    run_medians = []
    component_max = {"gpp": float("-inf"), "sr": float("-inf"), "cn": float("-inf")}
    for row in rows:
        path, _, _ = source(site, row)
        chain, blob = backend_arrays(path)
        run_medians.append(np.median(expit(chain), axis=(0, 1)))
        for key, field in (("gpp", "log_likelihood_gpp"), ("sr", "log_likelihood_sr"),
                           ("cn", "log_likelihood_cn")):
            component_max[key] = max(component_max[key], float(np.max(blob[field])))
    run_medians = np.asarray(run_medians)
    model, centers, candidate_scores = region_model(run_medians)
    details, picks, point_clouds = [], [], []
    best_by_region = [None] * len(centers)
    typical_by_region = [None] * len(centers)
    best_balance = []
    weighted_best = {str(weight): [None] * len(centers) for weight in CFG["weights_cn"]}
    flux_normalized_best = [None] * len(centers)
    transition_total = np.zeros((len(centers), len(centers)), dtype=np.int64)
    for row in rows:
        path, _, _ = source(site, row)
        chain, blob = backend_arrays(path)
        unit = expit(chain)
        flat = unit.reshape(-1, 18)
        labels = np.argmin(cdist(flat, centers), axis=1).reshape(2048, 64)
        score = blob["log_physical_posterior"].reshape(-1)
        llg = blob["log_likelihood_gpp"].reshape(-1)
        lls = blob["log_likelihood_sr"].reshape(-1)
        llc = blob["log_likelihood_cn"].reshape(-1)
        prior = blob["log_prior"].reshape(-1)
        n_gpp, n_sr = ((333, 1083) if site == "ABBY" else (463, 2046))
        for j in range(len(centers)):
            matching = np.flatnonzero(labels.reshape(-1) == j)
            if len(matching):
                idx = int(matching[np.argmax(score[matching])])
                val = float(score[idx])
                if best_by_region[j] is None or val > best_by_region[j]["physical_log_posterior"]:
                    best_by_region[j] = selected_record(row, idx, chain, blob, j, "maximum_physical_posterior")
                # Typical state is a retained actual point closest to its region center.
                stride = matching[(matching // 64) % 16 == 0]
                if len(stride):
                    dist = np.linalg.norm(flat[stride] - centers[j], axis=1)
                    index = int(stride[np.argmin(dist)])
                    candidate = selected_record(row, index, chain, blob, j, "typical")
                    candidate["center_distance"] = float(np.min(dist))
                    if typical_by_region[j] is None or candidate["center_distance"] < typical_by_region[j]["center_distance"]:
                        typical_by_region[j] = candidate
                for weight in CFG["weights_cn"]:
                    weighted = prior[matching] + llg[matching] + lls[matching] + weight * llc[matching]
                    wi = int(matching[np.argmax(weighted)])
                    value = float(np.max(weighted))
                    previous_best = weighted_best[str(weight)][j]
                    if previous_best is None or value > previous_best["rescored"]:
                        chosen = selected_record(row, wi, chain, blob, j, "offline_weight_best")
                        weighted_best[str(weight)][j] = {"rescored": value, "task": chosen["task"],
                                                           "step": chosen["step"], "walker": chosen["walker"],
                                                           "components": {k: chosen[k] for k in
                                                           ("log_prior", "log_likelihood_gpp", "log_likelihood_sr", "log_likelihood_cn")}}
                normalized = prior[matching] + llg[matching] / n_gpp + lls[matching] / n_sr + llc[matching]
                ni = int(matching[np.argmax(normalized)])
                value = float(np.max(normalized))
                if flux_normalized_best[j] is None or value > flux_normalized_best[j]["rescored"]:
                    chosen = selected_record(row, ni, chain, blob, j, "flux_normalized_best")
                    flux_normalized_best[j] = {"rescored": value, "task": chosen["task"],
                                               "step": chosen["step"], "walker": chosen["walker"]}
        for a in range(len(centers)):
            for b in range(len(centers)):
                if a != b:
                    transition_total[a, b] += int(np.sum((labels[:-1] == a) & (labels[1:] == b)))
        half_shift = np.abs(np.median(unit[:1024], axis=(0, 1)) - np.median(unit[1024:], axis=(0, 1)))
        iqr = np.quantile(unit, .75, axis=(0, 1)) - np.quantile(unit, .25, axis=(0, 1))
        moved = np.any(np.diff(unit, axis=0) != 0, axis=2)
        walker_structure = []
        for walker in range(64):
            sequence = labels[:, walker]
            change = np.flatnonzero(sequence[1:] != sequence[:-1]) + 1
            boundaries = np.concatenate(([0], change, [2048]))
            compressed = sequence[boundaries[:-1]]
            round_trips = int(np.sum(compressed[2:] == compressed[:-2])) if len(compressed) >= 3 else 0
            walker_structure.append({"walker": walker, "region_occupancy_steps": np.bincount(sequence, minlength=len(centers)).tolist(),
                                     "maximum_region_dwell_steps": int(np.max(np.diff(boundaries))),
                                     "round_trips": round_trips,
                                     "accepted_step_count": int(np.sum(moved[:, walker]))})
        counts = np.bincount(labels.reshape(-1), minlength=len(centers))
        details.append({"task": row["task_id"], "move": row["move"], "initialization": row["initialization"],
                        "realization": row["realization"], "assigned_region_of_run_median": int(model["labels"][row["task_id"]]),
                        "retained_region_counts": counts.tolist(),
                        "moving_walkers_final_512": int(np.sum(np.any(moved[-512:], axis=0))),
                        "late_acceptance_fraction": float(np.mean(moved[-512:])),
                        "maximum_half_shift_over_iqr": float(np.max(half_shift / np.maximum(iqr, 1e-12))),
                        "median_within_cloud_radius": float(np.median(np.linalg.norm(flat - run_medians[row["task_id"]], axis=1))),
                        "median_physical_logp": float(np.median(score)),
                        "region_changes": int(np.sum(labels[1:] != labels[:-1])),
                        "walker_structure": walker_structure})
        sample = unit[::128].reshape(-1, 18)
        point_clouds.append(sample)
        # Keep at most one best-balanced state per run; final two are chosen across runs.
        balance_loss = np.maximum.reduce(((component_max["gpp"] - llg) / n_gpp,
                                          (component_max["sr"] - lls) / n_sr,
                                          component_max["cn"] - llc))
        idx = int(np.argmin(balance_loss))
        item = selected_record(row, idx, chain, blob, int(labels.reshape(-1)[idx]), "best_balance")
        item["balance_loss"] = float(balance_loss[idx])
        best_balance.append(item)
        del chain, blob, unit
    picked = [x for x in best_by_region + typical_by_region if x is not None]
    for candidate in sorted(best_balance, key=lambda x: x["balance_loss"]):
        if len(picked) >= 2 * len(centers) + 2:
            break
        if not any(candidate["task"] == x["task"] and candidate["step"] == x["step"] and candidate["walker"] == x["walker"] for x in picked):
            picked.append(candidate)
    require(len(picked) <= 10 and all(x is not None for x in best_by_region + typical_by_region), "selection cap")
    # Wasserstein is one-dimensional, prior-width normalized, and descriptive across 18 coordinates.
    wmax = 0.0
    for a in range(30):
        for b in range(a + 1, 30):
            distance = max(wasserstein_distance(point_clouds[a][:, d], point_clouds[b][:, d]) for d in range(18))
            wmax = max(wmax, float(distance))
    within = np.median([x["median_within_cloud_radius"] for x in details])
    between = float(np.median(pdist(run_medians)))
    result = {"schema": "iter010-site-topology-v1", "site": site, "source_runs": 30,
              "retained_steps": [2049, 4096], "region_count": len(centers),
              "region_selection": "best silhouette among k=2..4 with >=2 runs per region and silhouette >=0.25; otherwise one descriptive region",
              "candidate_scores": candidate_scores, "region_centers_prior_unit": centers.tolist(),
              "region_run_counts": np.bincount(model["labels"], minlength=len(centers)).tolist(),
              "transition_matrix": transition_total.tolist(), "maximum_cross_run_coordinate_wasserstein": wmax,
              "median_between_run_center_distance": between, "median_within_run_cloud_radius": float(within),
              "between_within_ratio": between / max(within, 1e-12), "runs": details,
              "balance_definition": "minimize maximum nonnegative component log-score loss relative to the best explored score; flux losses divided by their observation counts, C/N is one joint observation",
              "component_maximum_scores": component_max,
              "offline_weight_sensitivity": weighted_best,
              "descriptive_flux_per_observation": flux_normalized_best,
              "elapsed_seconds": time.monotonic() - started,
              "peak_rss_gib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024**2}
    write_json(ROOT / "diagnostics" / site / "topology.json", result)
    write_json(ROOT / "diagnostics" / site / "selected_states.json", {"site": site, "states": picked})
    plot_topology(site, details, centers, point_clouds, model["labels"], transition_total)
    plot_weight_sensitivity(site, weighted_best)
    print(f"ITER010_TOPOLOGY_PASS site={site} regions={len(centers)} states={len(picked)}", flush=True)


def selected_record(row, flat_index, chain, blob, region, role):
    time_idx, walker = divmod(flat_index, 64)
    return {"site": row["site"], "task": row["task_id"], "move": row["move"],
            "initialization": row["initialization"], "realization": row["realization"],
            "step": time_idx + 2049, "walker": walker, "region": region, "role": role,
            "sampler": chain[time_idx, walker].tolist(),
            "physical_log_posterior": float(blob["log_physical_posterior"][time_idx, walker]),
            "log_prior": float(blob["log_prior"][time_idx, walker]),
            "log_likelihood_gpp": float(blob["log_likelihood_gpp"][time_idx, walker]),
            "log_likelihood_sr": float(blob["log_likelihood_sr"][time_idx, walker]),
            "log_likelihood_cn": float(blob["log_likelihood_cn"][time_idx, walker])}


def plot_topology(site, details, centers, clouds, labels, transitions):
    matrix = np.concatenate(clouds)
    sample = matrix[::max(1, len(matrix)//5000)]
    eigenvalues, eigenvectors = np.linalg.eigh(np.cov(matrix, rowvar=False))
    projection = eigenvectors[:, -2:]
    projected = (sample - np.mean(matrix, axis=0)) @ projection
    run_proj = (np.asarray([np.median(x, axis=0) for x in clouds]) - np.mean(matrix, axis=0)) @ projection
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    axes[0].scatter(projected[:, 0], projected[:, 1], s=2, alpha=.08, color="gray")
    axes[0].scatter(run_proj[:, 0], run_proj[:, 1], c=labels, cmap="tab10", s=35, edgecolor="black")
    axes[0].set(xlabel="prior-unit PC1", ylabel="prior-unit PC2", title=f"{site} retained clouds and run centers")
    axes[1].scatter([x["task"] for x in details], [x["maximum_half_shift_over_iqr"] for x in details], c=labels, cmap="tab10")
    axes[1].axhline(.25, color="black", ls="--", lw=1)
    axes[1].set(xlabel="Iter009 task", ylabel="max half-window shift / run IQR", title="Local stationarity diagnostic")
    fig.tight_layout()
    fig.savefig(ROOT / "figures" / f"{site}_topology.png", dpi=140)
    plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    for task in range(30):
        compact = np.load(OLD / "diagnostics/attempt_001/per_run" / f"{site}_task_{task:02d}.npz")
        values = compact["physical_log_posterior_median"][2048:]
        axes[0].plot(np.arange(2049, 4097), values, lw=.65, alpha=.5, color=f"C{int(labels[task])}")
    axes[0].set(xlabel="MCMC step", ylabel="ensemble-median physical log posterior",
                title=f"{site} magnified late trajectories; colors are regions")
    axes[1].imshow(transitions, cmap="Blues")
    for a in range(len(centers)):
        for b in range(len(centers)):
            axes[1].text(b, a, str(int(transitions[a, b])), ha="center", va="center")
    axes[1].set(xlabel="to candidate region", ylabel="from candidate region", title="Observed walker transitions")
    fig.tight_layout()
    fig.savefig(ROOT / "figures" / f"{site}_trajectories_transitions.png", dpi=140)
    plt.close(fig)


def plot_weight_sensitivity(site, weighted_best):
    weights = CFG["weights_cn"]
    fig, ax = plt.subplots(figsize=(6, 4))
    for region in range(len(weighted_best["1"])):
        # Center each weight at that weight's best explored state; constants cancel.
        values = [weighted_best[str(w)][region]["rescored"] -
                  max(x["rescored"] for x in weighted_best[str(w)]) for w in weights]
        ax.plot(weights, values, marker="o", label=f"region {region}")
    ax.set(xlabel="relative C/N likelihood weight", ylabel="best explored score − best at weight",
           title=f"{site} offline sensitivity of explored states")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(ROOT / "figures" / f"{site}_weight_sensitivity.png", dpi=140)
    plt.close(fig)


def predictions(site):
    selected = json.loads((ROOT / "diagnostics" / site / "selected_states.json").read_text())["states"]
    require(len(selected) <= 10, "science evaluation cap")
    _, frozen, obs, _ = previous.settings()
    posterior = previous.posterior_for(site, frozen, obs)
    soil = posterior.observations.soil_cn
    observed = np.asarray(soil.observed_stocks, dtype=float)
    fraction = np.asarray(soil.depth_fraction, dtype=float)
    bias = np.asarray(soil.total_bias_correction, dtype=float)
    covariance = np.asarray(soil.covariance_by_cv[.30], dtype=float)
    inv = np.linalg.inv(covariance)
    transform = np.asarray([[1, 1], [1, -1]], dtype=float) / np.sqrt(2)
    rotated_cov = transform @ covariance @ transform.T
    outputs = []
    for offset in range(0, len(selected), 2):
        batch = selected[offset:offset+2]
        physical = np.asarray([posterior.sampling_geometry.map_with_jacobian(np.asarray(x["sampler"])).physical for x in batch])
        inference = posterior.release.engine.predict(physical, site=site, forcing=posterior.forcing,
            time=posterior.time, start=posterior.start, end=posterior.end, member_chunk=2)
        require(inference.provenance.get("contains_elm_truth") is False, "prediction leakage")
        for j, state in enumerate(batch):
            gpp = posterior.gpp_operator.aggregate_predictions(np.asarray(inference.gpp[j]), posterior.start)
            sr = posterior.sr_operator.aggregate_predictions(np.asarray(inference.sr[j]), posterior.start)
            depth = np.asarray([inference.totsomc[j], inference.totsomn[j]], dtype=float) * fraction
            residual = np.log(observed) - np.log(depth) + bias
            q = float(residual @ inv @ residual)
            rc, rt = transform @ residual
            q_common = float(rc**2 / rotated_cov[0, 0])
            conditional_mean = rotated_cov[1, 0] / rotated_cov[0, 0] * rc
            conditional_var = rotated_cov[1, 1] - rotated_cov[1, 0]**2 / rotated_cov[0, 0]
            q_contrast = float((rt - conditional_mean)**2 / conditional_var)
            require(abs(q - q_common - q_contrast) <= 1e-8, "Mahalanobis decomposition")
            llg = gaussian_log_likelihood(posterior.gpp_operator.observed, gpp,
                posterior.gpp_operator.observation_sigma, posterior.gpp_operator.surrogate_rmse)
            lls = gaussian_log_likelihood(posterior.sr_operator.observed, sr,
                posterior.sr_operator.observation_sigma, posterior.sr_operator.surrogate_rmse)
            llc = joint_cn_log_likelihood(observed, np.asarray([inference.totsomc[j], inference.totsomn[j]]),
                fraction, bias, covariance)
            require(max(abs(llg - state["log_likelihood_gpp"]), abs(lls - state["log_likelihood_sr"]),
                        abs(llc - state["log_likelihood_cn"])) <= 1e-5, "source component parity")
            rg = (gpp - posterior.gpp_operator.observed) / np.sqrt(posterior.gpp_operator.observation_sigma**2 + posterior.gpp_operator.surrogate_rmse**2)
            rs = (sr - posterior.sr_operator.observed) / np.sqrt(posterior.sr_operator.observation_sigma**2 + posterior.sr_operator.surrogate_rmse**2)
            outputs.append({**{k: v for k, v in state.items() if k != "sampler"},
                "physical": physical[j].tolist(), "predicted_cn": depth.tolist(), "observed_cn": observed.tolist(),
                "mahalanobis_q": q, "q_common": q_common, "q_contrast_conditional": q_contrast,
                "gpp_rmse": float(np.sqrt(np.mean((gpp - posterior.gpp_operator.observed)**2))),
                "sr_rmse": float(np.sqrt(np.mean((sr - posterior.sr_operator.observed)**2))),
                "gpp_standardized_rmse": float(np.sqrt(np.mean(rg**2))),
                "sr_standardized_rmse": float(np.sqrt(np.mean(rs**2))),
                "gpp_residual_lag1": lag_correlation(rg, posterior.gpp_operator),
                "sr_residual_lag1": lag_correlation(rs, posterior.sr_operator),
                "gpp_residual_lag7": lag_correlation(rg, posterior.gpp_operator, 7),
                "sr_residual_lag7": lag_correlation(rs, posterior.sr_operator, 7),
                "n_gpp": len(gpp), "n_sr": len(sr), "gpp": gpp.tolist(), "sr": sr.tolist()})
    envelope = ppe_envelope(site, posterior)
    pairwise = prediction_pairwise(site, posterior, outputs, covariance)
    write_json(ROOT / "diagnostics" / site / "predictions.json", {"schema": "iter010-predictions-v1",
        "site": site, "evaluations": len(selected), "states": outputs,
        "pairwise": pairwise, "ppe1_development_envelope": envelope,
        "default_elm": json.loads((ROOT / "preflight/source_inventory.json").read_text())["default_elm_audit"]})
    plot_predictions(site, posterior, outputs, envelope)
    print(f"ITER010_PREDICTION_PASS site={site} evaluations={len(selected)}", flush=True)


def ppe_envelope(site, posterior):
    from netCDF4 import Dataset
    split = json.loads((Path(CFG["snapshot_root"]) / "splits/member_split_1024_v1.json").read_text())
    members = split["development_member_ids_numeric"]
    protected = set(split["fixed_test_member_ids_numeric"])
    require(len(members) == 819 and not protected.intersection(members), "development-only envelope")
    indices = np.asarray([int(x[1:]) - 1 for x in members], dtype=int)
    data_path = Path(CFG["snapshot_root"]) / "sites" / site / "input_data_v1.nc"
    gpp_chunks, sr_chunks, cn_chunks = [], [], []
    with Dataset(str(data_path), "r") as dataset:
        require(str(dataset.getncattr("site")) == site, "snapshot site")
        time_var = dataset.variables["time"]
        require(str(time_var.calendar) == "noleap" and str(time_var.units) == "hours since 2018-01-01 00:00:00", "snapshot time")
        require(str(dataset.variables["GPP"].units) == "gC/m^2/day" and
                str(dataset.variables["SR"].units) == "gC/m^2/day", "snapshot flux units")
        for start in range(0, 819, 16):
            member_indices = indices[start:start+16]
            graw = np.asarray(dataset.variables["GPP"][member_indices, 720:61320], dtype=float)
            sraw = np.asarray(dataset.variables["SR"][member_indices, 720:61320], dtype=float)
            groups_g = posterior.gpp_operator.forcing_hour_groups
            groups_s = posterior.sr_operator.forcing_hour_groups
            gpp_chunks.append(np.column_stack([np.mean(graw[:, group-720], axis=1) for group in groups_g]))
            sr_chunks.append(np.column_stack([np.mean(sraw[:, group-720], axis=1) for group in groups_s]))
            cn_chunks.append(np.column_stack((np.asarray(dataset.variables["TOTSOMC"][member_indices], dtype=float),
                                               np.asarray(dataset.variables["TOTSOMN"][member_indices], dtype=float))))
    gpp = np.concatenate(gpp_chunks)
    sr = np.concatenate(sr_chunks)
    cn = np.concatenate(cn_chunks) * np.asarray(posterior.observations.soil_cn.depth_fraction)
    require(gpp.shape == (819, posterior.gpp_operator.count) and
            sr.shape == (819, posterior.sr_operator.count) and cn.shape == (819, 2), "envelope shape")
    def summary(values):
        return {"q05": np.quantile(values, .05, axis=0).tolist(),
                "q50": np.quantile(values, .50, axis=0).tolist(),
                "q95": np.quantile(values, .95, axis=0).tolist()}
    return {"population": "PPE1_819_development_only_existing_ELM_outputs",
            "split_sha256": "99467dea4d34834c4ea4aaea9e416620cd9bc16310f567f7b7fc1735abe74fce",
            "source": str(data_path), "gpp": summary(gpp), "sr": summary(sr), "depth_adjusted_cn": summary(cn)}


def prediction_pairwise(site, posterior, outputs, covariance):
    maxima = [x for x in outputs if x["role"] == "maximum_physical_posterior"]
    inv = np.linalg.inv(covariance)
    rows = []
    for i, a in enumerate(maxima):
        for b in maxima[i+1:]:
            u_a = expit(np.asarray(json.loads((ROOT / "diagnostics" / site / "selected_states.json").read_text())["states"][outputs.index(a)]["sampler"]))
            u_b = expit(np.asarray(json.loads((ROOT / "diagnostics" / site / "selected_states.json").read_text())["states"][outputs.index(b)]["sampler"]))
            parameter_distance = float(np.linalg.norm(u_a-u_b) / np.sqrt(18))
            cn_difference = np.log(np.asarray(a["predicted_cn"])) - np.log(np.asarray(b["predicted_cn"]))
            cn_distance = float(np.sqrt(cn_difference @ inv @ cn_difference))
            def flux_distance(key, operator):
                sigma = np.sqrt(operator.observation_sigma**2 + operator.surrogate_rmse**2)
                return float(np.sqrt(np.mean(((np.asarray(a[key]) - np.asarray(b[key])) / sigma)**2)))
            dg, ds = flux_distance("gpp", posterior.gpp_operator), flux_distance("sr", posterior.sr_operator)
            equivalents = {"GPP": dg <= .5, "SR": ds <= .5, "C/N": cn_distance <= 1.0}
            label = ("full" if all(equivalents.values()) else
                     "partial" if any(equivalents.values()) else "materially_different") if parameter_distance >= .1 else "unresolved_parameter_separation"
            rows.append({"regions": [a["region"], b["region"]], "parameter_rms_prior_unit_distance": parameter_distance,
                         "gpp_prediction_rms_sigma_distance": dg, "sr_prediction_rms_sigma_distance": ds,
                         "cn_prediction_mahalanobis_distance": cn_distance,
                         "equivalent_by_observable": equivalents, "label": label})
    return {"rule": "different-region maximum-physical-posterior states; parameter RMS prior-unit distance >=0.1; flux RMS predictive difference <=0.5 combined sigma, C/N predictive Mahalanobis <=1",
            "rows": rows}


def lag_correlation(residual, operator, lag=1):
    # Preserve missing dates: only actual calendar-separated eligible days form pairs.
    day_index = np.asarray([int(group[0]) // 24 for group in operator.forcing_hour_groups], dtype=int)
    require(len(day_index) == len(residual) and len(set(day_index)) == len(day_index), "residual date alignment")
    index = {day: i for i, day in enumerate(day_index)}
    pairs = [(i, index[day + lag]) for i, day in enumerate(day_index) if day + lag in index]
    if len(pairs) < 3:
        return {"pairs": len(pairs), "r": None}
    a, b = np.asarray([(residual[i], residual[j]) for i, j in pairs]).T
    return {"pairs": len(pairs), "r": float(np.corrcoef(a, b)[0, 1]) if np.std(a) > 0 and np.std(b) > 0 else None}


def plot_predictions(site, posterior, outputs, envelope):
    fig, axes = plt.subplots(2, 2, figsize=(11, 7))
    for ax, key, operator, limit in ((axes[0, 0], "gpp", posterior.gpp_operator, 200),
                                     (axes[0, 1], "sr", posterior.sr_operator, 200)):
        obs = np.asarray(operator.observed)
        lower = np.asarray(envelope[key]["q05"])
        upper = np.asarray(envelope[key]["q95"])
        ax.fill_between(np.arange(min(limit, len(obs))), lower[:limit], upper[:limit],
                        color="gray", alpha=.2, label="PPE1 819 development ELM envelope")
        ax.plot(np.arange(min(limit, len(obs))), obs[:limit], color="black", lw=1, label="release_0002")
        for state in outputs:
            arr = np.asarray(state[key])
            ax.plot(np.arange(min(limit, len(arr))), arr[:limit], alpha=.35, lw=.8,
                    label=f"region {state['region']}" if state["role"] == "maximum_physical_posterior" else None)
        ax.set(title=f"{site} {key.upper()} first {limit} eligible days", xlabel="eligible-day index", ylabel="gC/m²/day")
    for ax, idx, label in ((axes[1, 0], 0, "TOTSOMC"), (axes[1, 1], 1, "TOTSOMN")):
        for state in outputs:
            ax.scatter(state["region"], state["predicted_cn"][idx], c=f"C{state['region']}", alpha=.7)
        ax.axhline(outputs[0]["observed_cn"][idx], color="black", ls="--", label="release_0002")
        ax.set(title=f"{site} depth-adjusted {label}", xlabel="candidate region", ylabel="g/m²")
    axes[0, 0].legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(ROOT / "figures" / f"{site}_predictions.png", dpi=140)
    plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(9, 4))
    for state in outputs:
        axes[0].scatter(state["log_likelihood_gpp"] / state["n_gpp"],
                        state["log_likelihood_sr"] / state["n_sr"],
                        c=f"C{state['region']}", marker="o" if state["role"] == "maximum_physical_posterior" else "x")
        axes[1].scatter(state["q_common"], state["q_contrast_conditional"], c=f"C{state['region']}")
    axes[0].set(xlabel="GPP log score / observation", ylabel="SR log score / observation",
                title=f"{site} flux trade-offs")
    axes[1].set(xlabel="C/N common-stock penalty", ylabel="conditional C:N contrast penalty",
                title="Joint C/N Mahalanobis components")
    fig.tight_layout()
    fig.savefig(ROOT / "figures" / f"{site}_likelihood_tradeoffs.png", dpi=140)
    plt.close(fig)


def synthesize():
    rows = []
    for site in CFG["sites"]:
        topology = json.loads((ROOT / "diagnostics" / site / "topology.json").read_text())
        prediction = json.loads((ROOT / "diagnostics" / site / "predictions.json").read_text())
        rows.append((site, topology, prediction))
    gate = json.loads((OLD / "validation/pooled_iqr_attempt_001.json").read_text())
    require(gate["result"] == "pass" and not any(x["convergence_eligible"] for x in gate["configurations"]), "Iter009 frozen convergence result")
    with (ROOT / "summary.md").open("x", encoding="utf-8") as stream:
        stream.write("# Iter010 — Posterior topology, equifinality and likelihood assessment\n\n")
        stream.write("All 60 completed Iter009 ensembles enter the diagnosis. Retained states are exploratory; no converged posterior, calibrated mode mass, alternative posterior, or move winner is claimed. Scientific verdicts below concern named hypotheses, not execution acceptance.\n\n")
        stream.write("## 1. Local mixing\n\n**Hypothesis: walkers mix adequately within each occupied candidate region.** Moving walkers count any nonzero step in the final 512 steps; late acceptance is the moved fraction. These demonstrate motion, while round trips and dwell expose incomplete local mixing.\n\n")
        for site, top, pred in rows:
            runs = top["runs"]
            transitions = sum(sum(x) for x in top["transition_matrix"])
            stream.write(f"- **{site}:** median final-block movers {np.median([r['moving_walkers_final_512'] for r in runs]):.0f}/64; median late acceptance {np.median([r['late_acceptance_fraction'] for r in runs]):.3f}; observed between-region walker transitions {transitions}. Verdict **unresolved**: movement is present but cannot alone establish within-region mixing, especially with Iter009 tau adequacy failing for every parameter.\n")
        stream.write("\n## 2. Local stationarity\n\n**Hypothesis: each occupied local cloud is stationary over the late window.** The metric is the maximum across 18 prior-unit coordinates of the absolute shift in ensemble median between steps 2049–3072 and 3073–4096, divided by the run's retained IQR. A value at most 0.25 is a descriptive late-window check; it is not a convergence certificate.\n\n")
        for site, top, pred in rows:
            runs = top["runs"]
            stable = sum(r["maximum_half_shift_over_iqr"] <= .25 for r in runs)
            related = [x for x in gate["configurations"] if x["site"] == site]
            verdict = "supported" if stable == 30 else "rejected" if stable == 0 else "unresolved"
            stream.write(f"- **{site}:** {stable}/30 runs satisfy the descriptive limit; median/max shift ratio {np.median([r['maximum_half_shift_over_iqr'] for r in runs]):.3f}/{max(r['maximum_half_shift_over_iqr'] for r in runs):.3f}. Iter009 approved site/move pooled-IQR ratios {[round(x['maximum_pooled_cross_run_ratio'], 3) for x in related]} all exceed 0.25. Verdict **{verdict}**. Stable runs, if present, are local candidate clouds only.\n")
        stream.write("\n## 3. Global exploration and parameter topology\n\n**Hypothesis: distinct parameter solution families, rather than a single well-mixed cloud, explain cross-seed disagreement.** Candidate regions are chosen from independent ensemble medians, using the best silhouette for 2–4 groups only when each contains at least two runs and silhouette is at least 0.25; otherwise a single descriptive region is retained. Between/within is median pairwise run-center distance divided by median within-run radius in prior-unit Euclidean coordinates. Wasserstein is the largest one-parameter prior-width-normalized distance across independent run pairs. Region transitions count actual walker step-to-step assignments; clustering by itself does not establish disconnected modes.\n\n")
        for site, top, pred in rows:
            transitions = sum(sum(x) for x in top["transition_matrix"])
            separation = top["region_count"] > 1 and top["between_within_ratio"] > 1.25
            verdict = "supported" if separation else "unresolved"
            stream.write(f"- **{site}:** {top['region_count']} candidate region(s), run counts {top['region_run_counts']}, silhouette candidates {top['candidate_scores']}, between/within {top['between_within_ratio']:.3f}, maximum coordinate Wasserstein {top['maximum_cross_run_coordinate_wasserstein']:.3f}, transitions {transitions}. Separated-family hypothesis **{verdict}**; global convergence **rejected** by the unchanged Iter009 gates. A connected correlated ridge remains possible.\n")
        stream.write("\n## 4. Scientific equifinality and observational constraints\n\n**Hypothesis: separated parameter families predict equivalent observables.** Different-region maximum-physical-posterior states are compared on identical release_0002 support. A parameter RMS separation of at least 0.1 prior width is material for this diagnostic. Flux predictions count as equivalent when their RMS difference is at most 0.5 combined observational/surrogate sigma; C/N predictions when their Mahalanobis separation is at most 1. Full means all three observable groups agree; partial means only some do. These are descriptive rules, not posterior probabilities.\n\n")
        for site, top, prediction in rows:
            states = prediction["states"]
            pairs = prediction["pairwise"]["rows"]
            labels = [x["label"] for x in pairs]
            if "full" in labels:
                eq = "supported"
            elif "partial" in labels:
                eq = "rejected"
            elif labels:
                eq = "rejected"
            else:
                eq = "unresolved"
            lag_g = [abs(s["gpp_residual_lag1"]["r"]) for s in states if s["gpp_residual_lag1"]["r"] is not None]
            lag_s = [abs(s["sr_residual_lag1"]["r"]) for s in states if s["sr_residual_lag1"]["r"] is not None]
            lag7_g = [abs(s["gpp_residual_lag7"]["r"]) for s in states if s["gpp_residual_lag7"]["r"] is not None]
            lag7_s = [abs(s["sr_residual_lag7"]["r"]) for s in states if s["sr_residual_lag7"]["r"] is not None]
            weight = top["offline_weight_sensitivity"]
            winners = {key: int(np.argmax([x["rescored"] for x in group])) for key, group in weight.items()}
            stream.write(f"- **{site}:** {len(states)} evaluated states, {len(pairs)} cross-region pairs with labels {labels}; full-equifinality verdict **{eq}** (partial labels remain separate evidence). GPP/SR observation counts {states[0]['n_gpp']}/{states[0]['n_sr']}; GPP/SR RMSE ranges {min(s['gpp_rmse'] for s in states):.3f}–{max(s['gpp_rmse'] for s in states):.3f}/{min(s['sr_rmse'] for s in states):.3f}–{max(s['sr_rmse'] for s in states):.3f} gC/m²/day. C/N Mahalanobis quadratic range {min(s['mahalanobis_q'] for s in states):.3f}–{max(s['mahalanobis_q'] for s in states):.3f}; common and conditional contrast penalties are itemized in `diagnostics/{site}/predictions.json`. Median absolute standardized-residual correlation GPP/SR at lag 1 {np.median(lag_g) if lag_g else float('nan'):.3f}/{np.median(lag_s) if lag_s else float('nan'):.3f} and lag 7 {np.median(lag7_g) if lag7_g else float('nan'):.3f}/{np.median(lag7_s) if lag7_s else float('nan'):.3f}, using only present date pairs. Best explored region under C/N weights 1, 2, 4, 8: {[winners[str(w)] for w in (1,2,4,8)]}. Weight changes describe explored-state preference only.\n")
            stream.write(f"  The PPE1 envelope uses 819 development members from snapshot r0001 and the same eligible dates; no protected fixed-test member enters. Default ELM: {prediction['default_elm']}.\n")
            stream.write("\n  Representative state comparison (scores are baseline component log likelihoods; C/N stocks are depth adjusted g/m²):\n\n")
            stream.write("  | Region | Role | C | N | GPP RMSE / standardized RMSE | SR RMSE / standardized RMSE | GPP score | SR score | C/N score | Q common / contrast |\n")
            stream.write("  | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |\n")
            for state in states:
                stream.write(f"  | {state['region']} | {state['role']} | {state['predicted_cn'][0]:.1f} | {state['predicted_cn'][1]:.1f} | {state['gpp_rmse']:.3f} / {state['gpp_standardized_rmse']:.3f} | {state['sr_rmse']:.3f} / {state['sr_standardized_rmse']:.3f} | {state['log_likelihood_gpp']:.2f} | {state['log_likelihood_sr']:.2f} | {state['log_likelihood_cn']:.2f} | {state['q_common']:.2f} / {state['q_contrast_conditional']:.2f} |\n")
            stream.write("\n")
            maxima = [s for s in states if s["role"] == "maximum_physical_posterior"]
            if site == "ABBY":
                if len(maxima) < 2:
                    stream.write("  **ABBY SR-discrepancy/C-N-trade-off hypothesis — unresolved:** fewer than two candidate families were retained.\n\n")
                else:
                    high = max(maxima, key=lambda x: x["predicted_cn"][0])
                    low = min(maxima, key=lambda x: x["predicted_cn"][0])
                    sr_delta = high["sr_standardized_rmse"] - low["sr_standardized_rmse"]
                    q_delta = high["mahalanobis_q"] - low["mahalanobis_q"]
                    inverse = sr_delta * q_delta < 0 and abs(sr_delta) >= .05 and abs(q_delta) >= 1.0
                    verdict = "supported" if inverse else "unresolved"
                    stream.write(f"  **ABBY SR-discrepancy/C-N-trade-off hypothesis — {verdict}:** high-C region {high['region']} versus lower-C region {low['region']} differs by {high['predicted_cn'][0]-low['predicted_cn'][0]:.1f} gC/m², SR standardized RMSE {sr_delta:+.3f}, joint C/N Q {q_delta:+.3f}, GPP standardized RMSE {high['gpp_standardized_rmse']-low['gpp_standardized_rmse']:+.3f}. An inverse SR/C-N change with |SR shift|≥0.05 and |Q shift|≥1 supports a descriptive trade-off; neither component alone proves the cause of family separation.\n\n")
            else:
                stream.write("  **JERC site difference:** inspect the table and pairwise distances for region separation versus correlated ridges; the ABBY SR-discrepancy mechanism is not assumed for JERC.\n\n")
        stream.write("\n### Earlier coupling evidence and recommendation\n\nThe spinup-forcing coupling Iter010 declined forced two-basin labels; Iter015–016 found SR-only candidate equifinality with seed instability and no posterior promotion. Those runs used a different target and observational support. For the current four-observable target, prioritize region-informed initialization where candidate separation recurs and improve global exploration elsewhere. Review the daily-flux dependence and C/N weighting only as prospective likelihood-design questions. No follow-up execution or posterior promotion is authorized.\n\n")
        stream.write("Figures: `figures/{SITE}_trajectories_transitions.png`, `_topology.png`, `_predictions.png`, `_likelihood_tradeoffs.png`, and `_weight_sensitivity.png` for ABBY and JERC. Full per-run metrics, selected state provenance, predictions and offline scores remain under `diagnostics/`.\n")
    print("ITER010_SYNTHESIS_PASS", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("preflight", "topology", "predict", "synthesis"))
    parser.add_argument("--site", choices=("ABBY", "JERC"))
    args = parser.parse_args()
    if args.stage in ("topology", "predict"):
        require(args.site is not None, "site required")
    if args.stage == "preflight":
        preflight()
    elif args.stage == "topology":
        site_topology(args.site)
    elif args.stage == "predict":
        predictions(args.site)
    else:
        synthesize()


if __name__ == "__main__":
    main()
