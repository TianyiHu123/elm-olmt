#!/usr/bin/env python3
"""Bounded site diagnostics on immutable Iter009/Iter010 evidence."""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import resource
import time

import emcee
import numpy as np
from scipy.special import expit

from common_iter011 import CONFIG, REPO, require, read_json, settings, site_posterior, write_json
from model_ELM.mcmc_prior import PARAMETER_NAMES
from model_ELM.mcmc_three_stage_likelihood import (
    fixed_gap_ar1_gaussian_log_likelihood, gaussian_log_likelihood,
)

COMPONENTS = ("log_likelihood_gpp", "log_likelihood_sr", "log_likelihood_cn")


def pairs_at_lag(days: np.ndarray, values: np.ndarray, lag: int, mask: np.ndarray) -> tuple[int, float | None]:
    index = {int(day): i for i, day in enumerate(days) if mask[i] and np.isfinite(values[i])}
    matched = [(i, index[int(day) + lag]) for day, i in index.items() if int(day) + lag in index]
    if len(matched) < 3:
        return len(matched), None
    left = np.asarray([values[i] for i, _ in matched])
    right = np.asarray([values[j] for _, j in matched])
    if np.std(left) == 0 or np.std(right) == 0:
        return len(matched), None
    return len(matched), float(np.corrcoef(left, right)[0, 1])


def temporal_site(site: str, posterior, predictions: list[dict]) -> dict:
    result: dict[str, object] = {"schema": "iter011-temporal-v1", "site": site, "groups": {}}
    for group, operator, days, rho_name in (
        ("GPP", posterior.gpp_operator, posterior.gpp_calendar_days, "gpp_rho"),
        ("SR", posterior.sr_operator, posterior.sr_calendar_days, "sr_rho"),
    ):
        sigma = np.sqrt(operator.observation_sigma**2 + operator.surrogate_rmse**2)
        years = 2018 + days // 365
        phase = 2.0 * np.pi * ((days % 365) + .5) / 365.0
        design = np.column_stack((np.ones(len(days)), np.sin(phase), np.cos(phase)))
        early = (years >= 2018) & (years <= 2021)
        late = (years >= 2022) & (years <= 2024)
        require(np.sum(early) >= 3, "correlation-estimation period observations")
        raw_states = []
        for state in predictions:
            predicted = np.asarray(state[group.lower()], dtype=np.float64)
            require(predicted.shape == operator.observed.shape, "saved prediction date alignment")
            standardized = (operator.observed - predicted) / sigma
            coefficients = np.linalg.lstsq(design[early], standardized[early], rcond=None)[0]
            detrended = standardized - design @ coefficients
            periods = {}
            for name, mask in (("estimation_2018_2021", early), ("comparison_2022_2024", late)):
                adjacent, lag1 = pairs_at_lag(days, detrended, 1, mask)
                lag7_pairs, lag7 = pairs_at_lag(days, detrended, 7, mask)
                _, raw_lag1 = pairs_at_lag(days, standardized, 1, mask)
                _, raw_lag7 = pairs_at_lag(days, standardized, 7, mask)
                periods[name] = {
                    "observations": int(np.sum(mask)), "adjacent_pairs": adjacent,
                    "lag7_pairs": lag7_pairs, "detrended_lag1": lag1,
                    "detrended_lag7": lag7, "raw_lag1": raw_lag1, "raw_lag7": raw_lag7,
                    "raw_mean": float(np.mean(standardized[mask])) if np.any(mask) else None,
                    "raw_variance": float(np.var(standardized[mask])) if np.any(mask) else None,
                    "detrended_mean": float(np.mean(detrended[mask])) if np.any(mask) else None,
                    "detrended_variance": float(np.var(detrended[mask])) if np.any(mask) else None,
                }
            raw_states.append({"source": {k: state[k] for k in ("role", "region", "task", "step", "walker")},
                               "diagnostic_coefficients": coefficients.tolist(),
                               "periods": periods, "detrended": detrended})
        early_rs = [s["periods"]["estimation_2018_2021"]["detrended_lag1"] for s in raw_states]
        late_rs = [s["periods"]["comparison_2022_2024"]["detrended_lag1"] for s in raw_states]
        require(all(x is not None and np.isfinite(x) for x in early_rs),
                "finite estimation-period temporal correlations")
        late_valid = [value for value in late_rs if value is not None and np.isfinite(value)]
        rho = float(np.median(early_rs))
        for row in raw_states:
            residual = row.pop("detrended")
            # The diagnostic innovation is based on detrended residuals; actual
            # L1 evaluation uses the original residuals in the posterior.
            innovation = np.full(len(days), np.nan)
            if 0.0 < rho < 1.0:
                correlations = rho ** np.diff(days)
                innovation[1:] = (residual[1:] - correlations * residual[:-1]) / np.sqrt(1.0 - correlations**2)
            for name, mask in (("estimation_2018_2021", early), ("comparison_2022_2024", late)):
                lag1_pairs, lag1 = pairs_at_lag(days, innovation, 1, mask)
                lag7_pairs, lag7 = pairs_at_lag(days, innovation, 7, mask)
                vals = innovation[mask & np.isfinite(innovation)]
                row["periods"][name]["innovation_lag1_pairs"] = lag1_pairs
                row["periods"][name]["innovation_lag1"] = lag1
                row["periods"][name]["innovation_lag7_pairs"] = lag7_pairs
                row["periods"][name]["innovation_lag7"] = lag7
                row["periods"][name]["innovation_mean"] = float(np.mean(vals)) if len(vals) else None
                row["periods"][name]["innovation_variance"] = float(np.var(vals)) if len(vals) else None
        later_innovation = [abs(value) for s in raw_states
                            if (value := s["periods"]["comparison_2022_2024"]["innovation_lag1"]) is not None]
        med_early = float(np.median(early_rs))
        med_late = float(np.median(late_valid)) if len(late_valid) == len(raw_states) else None
        baseline_abs = float(np.median(np.abs(late_valid))) if med_late is not None else None
        innovation_abs = float(np.median(later_innovation)) if len(later_innovation) == len(raw_states) else None
        pairs_ok = all(s["periods"][period]["adjacent_pairs"] >= 30
                       for s in raw_states for period in ("estimation_2018_2021", "comparison_2022_2024"))
        persistence_ok = (med_late is not None and med_early > .20 and med_late > .20
                          and abs(med_early - med_late) <= .20)
        reduction = (1.0 - innovation_abs / baseline_abs
                     if innovation_abs is not None and baseline_abs is not None
                     and baseline_abs > 0 else None)
        qualifies = bool(pairs_ok and persistence_ok and reduction is not None
                         and reduction >= .50 and 0.0 < rho < 1.0)
        result["groups"][group] = {
            "states": raw_states, "fixed_rho_estimate": rho,
            "median_detrended_lag1_early": med_early,
            "median_detrended_lag1_late": med_late,
            "median_absolute_lag1_late": baseline_abs,
            "median_absolute_innovation_lag1_late": innovation_abs,
            "innovation_reduction_fraction": reduction,
            "pair_gate": pairs_ok, "persistence_gate": persistence_ok,
            "innovation_gate": reduction is not None and reduction >= .50,
            "qualifies": qualifies,
            "insufficient_comparison_period": bool(np.sum(late) < 3 or med_late is None),
        }
    return result


def sensitivity_site(site: str, posterior, selected: list[dict], parity: dict) -> dict:
    rows = []
    evaluations = 0
    references = 0
    for state in selected:
        base_u = expit(np.asarray(state["sampler"], dtype=np.float64))
        base_theta = posterior.prior.inverse_unit(base_u)
        base = posterior.evaluate(base_theta)
        references += 1
        for key in ("log_prior", "log_likelihood_gpp", "log_likelihood_sr", "log_likelihood_cn"):
            bound = (parity["prior_and_cn_absolute"] if key in ("log_prior", "log_likelihood_cn")
                     else parity["flux_and_physical_absolute"])
            require(abs(getattr(base, key) - state[key]) <= bound,
                    f"Iter010 reference parity {site} {key}")
        source_total = sum(state[key] for key in
                           ("log_prior", "log_likelihood_gpp", "log_likelihood_sr", "log_likelihood_cn"))
        require(abs(base.log_posterior - source_total) <= parity["flux_and_physical_absolute"],
                f"Iter010 reference physical-total parity {site}")
        for coordinate, name in enumerate(posterior.prior.names):
            for step in (.01, .05):
                signs = [sign for sign in (-1, 1) if 0.0 <= base_u[coordinate] + sign * step <= 1.0]
                require(signs, "perturbation has a feasible direction")
                candidates = []
                for sign in signs:
                    unit = base_u.copy()
                    unit[coordinate] += sign * step
                    physical = posterior.prior.inverse_unit(unit)
                    require(posterior.prior.support_mask(physical), "perturbation prior support")
                    candidates.append((sign, physical))
                scored = posterior.evaluate_batch(np.asarray([x[1] for x in candidates]))
                evaluations += len(scored)
                per_sign = {}
                for (sign, _), result in zip(candidates, scored):
                    deltas = {name: float(getattr(result, name) - getattr(base, name))
                              for name in ("log_prior", "log_likelihood_gpp",
                                           "log_likelihood_sr", "log_likelihood_cn")}
                    require(all(np.isfinite(x) for x in deltas.values()), "finite perturbation delta")
                    per_sign[str(sign)] = {
                        "signed": deltas, "absolute": {key: abs(value) for key, value in deltas.items()},
                        "per_observation": {
                            "GPP": deltas["log_likelihood_gpp"] / base.n_gpp,
                            "SR": deltas["log_likelihood_sr"] / base.n_sr,
                            "CN": deltas["log_likelihood_cn"],
                        },
                    }
                if len(signs) == 2:
                    left = per_sign["-1"]["signed"]
                    right = per_sign["1"]["signed"]
                    slope = {key: (right[key] - left[key]) / (2 * step) for key in left}
                    curvature = {key: (right[key] + left[key]) / step**2 for key in left}
                    method = "central"
                else:
                    change = per_sign[str(signs[0])]["signed"]
                    slope = {key: signs[0] * value / step for key, value in change.items()}
                    curvature = None
                    method = "one_sided"
                dominance = max(("GPP", "SR", "CN"), key=lambda key: abs({
                    "GPP": slope["log_likelihood_gpp"] / base.n_gpp,
                    "SR": slope["log_likelihood_sr"] / base.n_sr,
                    "CN": slope["log_likelihood_cn"],
                }[key]))
                rows.append({"state": {k: state[k] for k in ("role", "region", "task", "step", "walker")},
                             "parameter": name, "coordinate": coordinate, "step": step,
                             "method": method, "directions": per_sign,
                             "local_sensitivity": slope, "curvature": curvature,
                             "dominant_per_observation_group": dominance,
                             "conditional_prior_effect": slope["log_prior"]})
    require(evaluations <= (576 if site == "ABBY" else 432), "site sensitivity evaluation cap")
    return {"schema": "iter011-sensitivity-v1", "site": site,
            "reference_evaluations": references, "perturbation_evaluations": evaluations,
            "rows": rows, "parameter_names": list(posterior.prior.names)}


def _finite_number(value) -> float | None:
    if isinstance(value, (int, float)) and np.isfinite(value):
        return float(value)
    return None


def proposal_site(site: str, cfg: dict) -> dict:
    old = Path(cfg["iter009_root"])
    tasks = read_json(old / "manifests" / f"{site}_tasks.json")["tasks"]
    m3 = [task for task in tasks if task["move"] == "M3"]
    require(len(m3) == 10, "ten historical M3 runs")
    windows = [tuple(value) for value in cfg["proposal_windows"]]
    keys = [(move, f"{start}-{end}") for move in ("DEMove", "DESnookerMove")
            for start, end in windows]
    collected = {key: {"proposals": 0, "accepted": 0, "valid": 0,
                       "delta": {component: [] for component in COMPONENTS},
                       "dominance": defaultdict(int), "compensation": [],
                       "opposition": defaultdict(int), "de_probability": defaultdict(list)}
                 for key in keys}
    total = 0
    for task in m3:
        path = old / "chains" / site / f"task_{task['task_id']:02d}" / "attempt_001"
        ident = read_json(path / "identity.json")
        complete = read_json(path / "COMPLETED.json")
        require(ident["site"] == site and ident["move_configuration"] == task["move_configuration"]
                and complete["identity_sha256"] == hashlib.sha256(
                    (path / "identity.json").read_bytes()).hexdigest(), "M3 source identity")
        backend = emcee.backends.HDFBackend(str(path / "active_backend.h5"), read_only=True)
        require(backend.iteration == 4096 and backend.shape == (64, 18), "M3 backend dimensions")
        old_prob = backend.get_log_prob(discard=2047)
        old_blob = backend.get_blobs(discard=2047)
        require(old_prob.shape[0] == 2049, "M3 retained lookup")
        ledger_digest = hashlib.sha256()
        with (path / "proposal_ledger.jsonl").open("rb") as ledger:
            for raw in ledger:
                ledger_digest.update(raw)
                line = raw.decode("utf-8")
                if '"transition": "completed"' not in line:
                    continue
                row = json.loads(line)
                step = int(row["global_step"])
                period = next((f"{start}-{end}" for start, end in windows
                               if start <= step <= end), None)
                if period is None:
                    continue
                move = row["move"]
                require(move in ("DEMove", "DESnookerMove"), "M3 move identity")
                item = collected[(move, period)]
                item["proposals"] += 1
                total += 1
                item["accepted"] += bool(row["accepted"])
                walker = int(row["walker"])
                require(0 <= walker < 64, "proposal walker")
                proposed = row.get("blob")
                if not isinstance(proposed, dict) or proposed.get("reason_code") != 0:
                    continue
                reference = old_blob[step - 2049, walker]
                differences = {}
                for component in COMPONENTS:
                    value = _finite_number(proposed[component])
                    old_value = float(reference[component])
                    if value is None or not np.isfinite(old_value):
                        differences = {}
                        break
                    differences[component] = value - old_value
                if len(differences) != 3:
                    continue
                item["valid"] += 1
                for component, value in differences.items():
                    item["delta"][component].append(value)
                dominant = max(COMPONENTS, key=lambda component: abs(differences[component]))
                item["dominance"][dominant] += 1
                denominator = sum(abs(value) for value in differences.values())
                item["compensation"].append(
                    1.0 - abs(sum(differences.values())) / denominator if denominator else 0.0)
                for a, b in (("log_likelihood_gpp", "log_likelihood_sr"),
                             ("log_likelihood_gpp", "log_likelihood_cn"),
                             ("log_likelihood_sr", "log_likelihood_cn")):
                    if differences[a] * differences[b] < 0:
                        item["opposition"][f"{a}|{b}"] += 1
                if move == "DEMove":
                    proposal_sampling = _finite_number(row.get("log_sampling_posterior"))
                    base_sampling = float(old_prob[step - 2049, walker])
                    require(proposal_sampling is not None and np.isfinite(base_sampling),
                            "valid DE sampling scores")
                    log_ratio = proposal_sampling - base_sampling
                    baseline_probability = math.exp(min(0.0, log_ratio))
                    item["de_probability"]["baseline"].append(baseline_probability)
                    for component, change in differences.items():
                        omitted = math.exp(min(0.0, log_ratio - change))
                        item["de_probability"][f"without_{component}"].append(omitted)
                        item["de_probability"][f"change_without_{component}"].append(
                            omitted - baseline_probability)
        require(ledger_digest.hexdigest() == complete["proposal_ledger_sha256"],
                "immutable M3 proposal ledger")
        require(total <= 10 * 4 * 32 * 64, "proposal window cap")
    require(total == 10 * 4 * 32 * 64, "all M3 proposal windows")
    summaries = []
    for (move, period), item in collected.items():
        valid = item["valid"]
        require(item["proposals"] > 0, "nonempty move/window")
        summaries.append({
            "move": move, "window": period, "proposals": item["proposals"],
            "accepted": item["accepted"], "valid_component_comparisons": valid,
            "support_or_score_exclusions": item["proposals"] - valid,
            "component_deltas": {
                component: {"median_signed": float(np.median(values)),
                            "median_absolute": float(np.median(np.abs(values))),
                            "p90_absolute": float(np.quantile(np.abs(values), .9))}
                for component, values in item["delta"].items() if values},
            "raw_dominance_frequency": {key: count / valid for key, count in item["dominance"].items()} if valid else {},
            "opposing_sign_frequency": {key: count / valid for key, count in item["opposition"].items()} if valid else {},
            "median_compensation_ratio": float(np.median(item["compensation"])) if valid else None,
            "majority_compensation_frequency": float(np.mean(np.asarray(item["compensation"]) >= .5)) if valid else None,
            "conditional_de_probability": {
                key: {"median": float(np.median(values)), "mean": float(np.mean(values))}
                for key, values in item["de_probability"].items()},
            "snooker_hastings_reconstructable": False if move == "DESnookerMove" else None,
        })
    return {"schema": "iter011-proposal-influence-v1", "site": site,
            "source_runs": 10, "window_proposals": total, "rows": summaries,
            "snooker_note": "Historical ledger lacks the snooker Hastings factors and complement geometry; no conditional acceptance probability or RNG replay is reported."}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--site", choices=("ABBY", "JERC"), required=True)
    args = parser.parse_args()
    cfg, _, _ = settings()
    site = args.site
    root = Path(cfg["runtime_root"])
    source = Path(cfg["iter010_root"]) / "diagnostics" / site
    selected = read_json(source / "selected_states.json")["states"]
    predictions = read_json(source / "predictions.json")["states"]
    require(len(selected) == len(predictions) == (8 if site == "ABBY" else 6),
            "fourteen representative states")
    posterior = site_posterior(site)
    temporal = temporal_site(site, posterior, predictions)
    write_json(root / "diagnostics" / site / "temporal.json", temporal)
    sensitivity = sensitivity_site(site, posterior, selected, cfg["source_replay_parity"])
    write_json(root / "diagnostics" / site / "sensitivity.json", sensitivity)
    proposal = proposal_site(site, cfg)
    write_json(root / "diagnostics" / site / "proposal_influence.json", proposal)
    route = {"schema": "iter011-likelihood-routing-v1", "site": site,
             "gpp_rho": temporal["groups"]["GPP"]["fixed_rho_estimate"] if temporal["groups"]["GPP"]["qualifies"] else None,
             "sr_rho": temporal["groups"]["SR"]["fixed_rho_estimate"] if temporal["groups"]["SR"]["qualifies"] else None}
    route["retained"] = (["L0", "L1", "W8"] if route["gpp_rho"] is not None or route["sr_rho"] is not None
                         else ["L0", "W4", "W8"])
    write_json(root / "likelihood" / site / "routing.json", route)
    print(f"ITER011_DIAGNOSTIC_PASS site={site} evaluations={sensitivity['perturbation_evaluations']} route={route['retained']}", flush=True)


if __name__ == "__main__":
    main()
