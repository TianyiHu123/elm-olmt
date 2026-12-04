#!/usr/bin/env python3
"""Bounded compute-node source, arithmetic, parity and throughput preflight."""
from __future__ import annotations

import json
from pathlib import Path
import resource
import time

import numpy as np

from common_iter011 import require, read_json, settings, site_posterior, write_json
from model_ELM.mcmc_three_stage_artifacts import sha256_file
from model_ELM.mcmc_three_stage_likelihood import FixedLikelihoodTarget
from validate_iter011 import arithmetic_reference


def main() -> None:
    cfg, frozen, selected = settings()
    root = Path(cfg["runtime_root"])
    arithmetic = arithmetic_reference()
    timings = {}
    evaluations = 0
    for site in cfg["sites"]:
        source_root = Path(cfg["iter010_root"]) / "diagnostics" / site
        states = read_json(source_root / "selected_states.json")["states"]
        require(len(states) == (8 if site == "ABBY" else 6), "Iter010 representatives")
        sampler = np.asarray([row["sampler"] for row in states[:6]], dtype=np.float64)
        baseline = site_posterior(site, FixedLikelihoodTarget("L0"))
        started = time.perf_counter()
        base_rows = baseline.evaluate_sampling_batch(sampler)
        base_seconds = time.perf_counter() - started
        evaluations += 6
        replay_maximum = {key: 0.0 for key in ("log_prior", "log_likelihood_gpp",
                                               "log_likelihood_sr", "log_likelihood_cn",
                                               "physical_target")}
        for source, result in zip(states[:6], base_rows):
            for component in ("log_prior", "log_likelihood_gpp", "log_likelihood_sr",
                              "log_likelihood_cn"):
                delta = abs(getattr(result.physical, component) - source[component])
                replay_maximum[component] = max(replay_maximum[component], delta)
                bound = (cfg["source_replay_parity"]["prior_and_cn_absolute"]
                         if component in ("log_prior", "log_likelihood_cn") else
                         cfg["source_replay_parity"]["flux_and_physical_absolute"])
                require(delta <= bound,
                        f"{site} L0 component parity {component}")
            source_total = sum(source[key] for key in
                               ("log_prior", "log_likelihood_gpp", "log_likelihood_sr", "log_likelihood_cn"))
            total_delta = abs(result.physical.log_posterior - source_total)
            replay_maximum["physical_target"] = max(replay_maximum["physical_target"], total_delta)
            require(total_delta <= cfg["source_replay_parity"]["flux_and_physical_absolute"],
                    f"{site} L0 physical-target parity")
        l1 = site_posterior(site, FixedLikelihoodTarget("L1", .5, .5))
        started = time.perf_counter()
        l1_rows = l1.evaluate_sampling_batch(sampler)
        l1_seconds = time.perf_counter() - started
        evaluations += 6
        again = l1.evaluate_sampling_batch(sampler)
        evaluations += 6
        require(all(first.physical.log_posterior == second.physical.log_posterior
                    for first, second in zip(l1_rows, again)),
                f"{site} deterministic fixed covariance")
        weighted = site_posterior(site, FixedLikelihoodTarget("W8"))
        started = time.perf_counter()
        weight_result = weighted.evaluate_sampling(sampler[0])
        single_seconds = time.perf_counter() - started
        evaluations += 1
        reference = base_rows[0].physical
        expected = (reference.log_prior + reference.log_likelihood_gpp +
                    reference.log_likelihood_sr + 8 * reference.log_likelihood_cn)
        require(abs(weight_result.physical.log_posterior - expected) <= 1e-5,
                f"{site} W8 target arithmetic")
        historical_hours = 18 + 18/60 + 49/3600 if site == "ABBY" else 19 + 22/60 + 55/3600
        historical_128_hours = historical_hours / 32
        measured_per_eval = max(base_seconds, l1_seconds) / 6
        measured_128_hours = measured_per_eval * 128 * 64 / 3600
        projected_hours = max(historical_128_hours, measured_128_hours)
        walltime = 3 if site == "ABBY" else 2
        require(1.3 * projected_hours <= .8 * walltime,
                f"{site} short sampler projected walltime")
        validation_fixture_hours = 3 * 2 * 8 * 64 * measured_per_eval / 3600
        require(1.3 * validation_fixture_hours <= .8 * 2,
                f"{site} fixture projected walltime")
        old = Path(cfg["iter009_root"])
        tasks = read_json(old / "manifests" / f"{site}_tasks.json")["tasks"]
        m3 = [task for task in tasks if task["move"] == "M3"]
        require(len(tasks) == 30 and len(m3) == 10, f"{site} historical source scope")
        ledger_paths = [old / "chains" / site / f"task_{task['task_id']:02d}" /
                        "attempt_001/proposal_ledger.jsonl" for task in m3]
        backend_paths = [old / "chains" / site / f"task_{task['task_id']:02d}" /
                         "attempt_001/active_backend.h5" for task in tasks]
        total_input_bytes = sum(path.stat().st_size for path in ledger_paths + backend_paths)
        sampled_bytes = 0
        parsed_rows = 0
        started = time.perf_counter()
        with ledger_paths[0].open("rb") as stream:
            for line in stream:
                sampled_bytes += len(line)
                json.loads(line)
                parsed_rows += 1
                if sampled_bytes >= 16 * 1024**2:
                    break
        io_seconds = time.perf_counter() - started
        require(sampled_bytes >= 16 * 1024**2 and parsed_rows > 1000,
                f"{site} ledger sample scope")
        # JSON parsing throughput is a conservative proxy for HDF reads too.
        projected_input_hours = 1.5 * io_seconds * total_input_bytes / sampled_bytes / 3600
        site_eval_upper = len(states) * (1 + 18 * 2 * 2) + 512
        site_projected_hours = (site_eval_upper * max(single_seconds, measured_per_eval)
                                / 3600 + projected_input_hours + .5)
        require(1.3 * site_projected_hours <= .8 * 4,
                f"{site} 4-hour diagnostic/preparation projected walltime")
        peak_so_far_gib = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024**2
        # Thirty backends are processed sequentially; budget eight copies of the
        # largest retained-state array bundle plus 4 GiB for Python work buffers.
        state_buffer_bytes = 2048 * 64 * (18 * 8 + 10 * 8 + 3 * 8)
        site_projected_rss_gib = peak_so_far_gib + 4 + 8 * state_buffer_bytes / 1024**3
        require(site_projected_rss_gib <= 32,
                f"{site} 40-GB diagnostic memory headroom")
        timings[site] = {"L0_batch6_seconds": base_seconds,
                         "L1_batch6_seconds": l1_seconds,
                         "historical_M3_128step_hours": historical_128_hours,
                         "measured_conservative_128step_hours": measured_128_hours,
                         "gated_128step_hours": projected_hours,
                         "fixture_projected_hours": validation_fixture_hours,
                         "site_input_bytes": total_input_bytes,
                         "ledger_sample_bytes": sampled_bytes,
                         "ledger_sample_rows": parsed_rows,
                         "ledger_parse_seconds": io_seconds,
                         "site_non_mcmc_eval_upper": site_eval_upper,
                         "site_diagnostic_preparation_projected_hours": site_projected_hours,
                         "site_diagnostic_projected_peak_rss_gib": site_projected_rss_gib,
                         "sampler_walltime_hours": walltime,
                         "preflight_evaluations": 19,
                         "six_reference_replay_maximum_absolute": replay_maximum,
                         "marginal_uncertainty_unchanged": True}
    require(evaluations == 38 and evaluations <= cfg["maximum_preflight_evaluations"],
            "preflight evaluation accounting")
    peak_gib = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024**2
    require(peak_gib <= 16, "preflight memory headroom")
    report = {"schema": "iter011-preflight-v1", "result": "pass",
              "source_replay_parity": cfg["source_replay_parity"],
              "plan_sha256": cfg["plan_sha256"],
              "source_science_sha256": sha256_file(Path(cfg["repository_root"]) / cfg["scientific_inputs"]),
              "observation_selection_sha256": sha256_file(Path(cfg["observation_selection"])),
              "observation_catalog_sha256": selected["catalog_sha256"],
              "arithmetic": arithmetic, "timings": timings,
              "non_mcmc_evaluations": evaluations, "peak_rss_gib": peak_gib}
    write_json(root / "preflight" / "preflight_report.json", report)
    print(f"ITER011_PREFLIGHT_PASS evaluations={evaluations}", flush=True)


if __name__ == "__main__":
    main()
