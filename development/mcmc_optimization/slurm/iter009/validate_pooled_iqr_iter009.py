#!/usr/bin/env python3
"""Check the approved pooled-primary-sample IQR gate on retained Iter009 chains."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import emcee
import numpy as np

from model_ELM.mcmc_prior import PPE1, Prior18
from model_ELM.mcmc_three_stage_sampler_geometry import _sigmoid

ROOT = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter009_extended_mcmc_comparison")
COMPARISON = ROOT / "diagnostics/attempt_001/comparison.json"
COMPARISON_SHA = "336fb53855691f81a0b8a9e95cb49bad9543e46afc8ab5214d599a3b3c2bb05a"
SCIENCE = Path("/xdisk/chopinsong/tianyihu/elm-olmt-mcmc/development/mcmc_optimization/slurm/iter006/scientific_inputs.json")
OUTPUT = ROOT / "validation/pooled_iqr_attempt_001.json"


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def main() -> None:
    require(os.environ.get("SLURM_JOB_ID") and os.environ.get("SLURM_JOB_NODELIST"), "compute-node Slurm identity")
    require(digest(COMPARISON) == COMPARISON_SHA, "frozen comparison hash")
    require(not OUTPUT.exists(), "non-overwriting validation output")
    comparison = json.loads(COMPARISON.read_text())
    require(comparison["result"] == "pass" and comparison["runs"] == 60 and
            comparison["proposals"] == 15728640, "frozen comparison scope")
    science = json.loads(SCIENCE.read_text())
    prior = Prior18.from_directory(PPE1, science["ppe1_root"])
    rows = comparison["tasks"]
    require(len(rows) == 60, "sixty retained runs")
    configurations = []
    for site in ("ABBY", "JERC"):
        for move in (("M0", "M1", "M3") if site == "ABBY" else ("M1", "M2", "M3")):
            group = [row for row in rows if row["site"] == site and row["move"] == move]
            require(len(group) == 10 and {row["initialization"] for row in group} == {"I1", "I2"}, "ten paired starts")
            draws = []
            run_checks = []
            for row in group:
                backend = Path(row["run_path"]) / "active_backend.h5"
                marker = json.loads((backend.parent / "COMPLETED.json").read_text())
                require(digest(backend) == marker["backend_sha256"], "retained backend hash")
                chain = np.asarray(emcee.backends.HDFBackend(str(backend), read_only=True).get_chain(discard=2048), dtype=np.float64)
                require(chain.shape == (2048, 64, 18) and np.isfinite(chain).all(), "primary chain shape")
                physical = prior.inverse_unit(_sigmoid(chain.reshape(-1, 18)))
                require(physical.shape == (2048 * 64, 18) and np.isfinite(physical).all(), "physical draw shape")
                median = np.median(physical, axis=0)
                q25, q75 = np.quantile(physical, (.25, .75), axis=0)
                require(np.allclose(median, row["primary_median_physical"], atol=1e-12, rtol=1e-12), "frozen run median parity")
                require(np.allclose(q75 - q25, row["primary_iqr_physical"], atol=1e-12, rtol=1e-12), "frozen run IQR parity")
                run_checks.append({"task_id": row["task_id"], "backend_sha256": marker["backend_sha256"],
                                   "draws": int(physical.shape[0]), "frozen_median_iqr_parity": True})
                draws.append(physical)
            pooled = np.concatenate(draws, axis=0)
            require(pooled.shape == (10 * 2048 * 64, 18), "exact pooled primary draws")
            pooled_q25, pooled_q75 = np.quantile(pooled, (.25, .75), axis=0)
            scale = pooled_q75 - pooled_q25
            require(np.isfinite(scale).all() and np.all(scale > 0), "positive pooled IQR")
            medians = np.asarray([row["primary_median_physical"] for row in group])
            ratios = np.ptp(medians, axis=0) / scale
            q05 = np.asarray([row["primary_q05_physical"] for row in group])
            q95 = np.asarray([row["primary_q95_physical"] for row in group])
            intervals_overlap = np.all(q05[:, None, :] <= q95[None, :, :], axis=(0, 1))
            stable = []
            for row in group:
                archive = ROOT / "diagnostics/attempt_001/per_run" / f"{site}_task_{row['task_id']:02d}.npz"
                with np.load(archive, allow_pickle=False) as data:
                    series = data["ensemble_median_physical"]
                require(series.shape == (4096, 18), "frozen ensemble summary shape")
                early = np.median(series[2048:3072], axis=0)
                late = np.median(series[3072:4096], axis=0)
                stable.append(bool(np.all(np.abs(late - early) <= .25 * scale)))
            previous = next(config for config in comparison["configurations"]
                            if config["site"] == site and config["move"] == move)
            old_scale = np.median(np.asarray([row["primary_iqr_physical"] for row in group]), axis=0)
            require(np.allclose(np.ptp(medians, axis=0) / np.maximum(old_scale, 1e-15),
                                previous["cross_run_median_range_over_iqr"], atol=1e-12, rtol=1e-12),
                    "original diagnostic formula reproduced")
            cross_start_ok = bool(np.all(ratios <= .25) and np.all(intervals_overlap))
            stationarity_ok = all(stable)
            independent_series_ok = all(policy["sustained_count"] >= 4 and
                                        policy["all_parameter_time_series_adequate"]
                                        for policy in previous["policies"])
            eligible = cross_start_ok and stationarity_ok and independent_series_ok
            require(not eligible and previous["convergence_eligible"] is False, "original inconclusive decision preserved")
            configurations.append({"site": site, "move": move, "runs": 10,
                                   "pooled_primary_draws": int(pooled.shape[0]),
                                   "pooled_iqr_physical": scale.tolist(),
                                   "pooled_cross_run_median_range_over_iqr": ratios.tolist(),
                                   "maximum_pooled_cross_run_ratio": float(np.max(ratios)),
                                   "all_pairwise_90pct_intervals_overlap": intervals_overlap.tolist(),
                                   "cross_start_adequate": cross_start_ok,
                                   "final_two_1024_stable_by_run": stable,
                                   "stationarity_adequate": stationarity_ok,
                                   "independent_series_adequate": independent_series_ok,
                                   "convergence_eligible": eligible,
                                   "original_median_run_iqr_max_ratio": float(max(previous["cross_run_median_range_over_iqr"])),
                                   "run_checks": run_checks})
            del pooled, draws
    report = {"schema": "mcmc-iter009-approved-pooled-iqr-validation-v1",
              "result": "pass", "frozen_comparison_sha256": COMPARISON_SHA,
              "denominator": "IQR of all ten runs' 2049-4096 physical walker-step samples pooled per parameter",
              "decision": "extended_sampling_complete_ranking_inconclusive",
              "configurations": configurations,
              "total_primary_draws_across_configurations": 60 * 2048 * 64}
    with OUTPUT.open("x", encoding="utf-8") as destination:
        json.dump(report, destination, indent=2, sort_keys=True)
        destination.write("\n")
    print(f"ITER009_POOLED_IQR_VALIDATE_PASS configurations={len(configurations)} "
          f"draws={report['total_primary_draws_across_configurations']} decision={report['decision']}")


if __name__ == "__main__":
    main()
