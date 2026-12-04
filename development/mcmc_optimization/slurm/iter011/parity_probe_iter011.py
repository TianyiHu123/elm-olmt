#!/usr/bin/env python3
"""Bounded JERC inventory parity diagnosis on the approved compute node."""
from __future__ import annotations

from pathlib import Path

import numpy as np

from common_iter011 import read_json, require, settings, site_posterior, write_json
from model_ELM.mcmc_three_stage_likelihood import FixedLikelihoodTarget
from prepare_iter011 import backend_for, candidate_indices, choose_sources, scores_from_blobs, source_rows

COMPONENTS = ("log_prior", "log_likelihood_gpp", "log_likelihood_sr", "log_likelihood_cn")


def main() -> None:
    cfg, _, _ = settings()
    site = "JERC"
    tasks, labeled = source_rows(site, cfg)
    chosen = choose_sources(site, cfg, tasks, labeled)
    source_task = int(chosen[0]["task_id"])
    backend = backend_for(site, source_task, cfg)
    chain = backend.get_chain(discard=2048)
    blob = backend.get_blobs(discard=2048)
    indices = candidate_indices(site, 0, chain, scores_from_blobs(blob))[:16]
    require(len(indices) == 16, "bounded first sixteen source states")
    positions = [np.unravel_index(index, (2048, 64)) for index in indices]
    sampler = np.asarray([chain[step, walker] for step, walker in positions], dtype=np.float64)
    posterior = site_posterior(site, FixedLikelihoodTarget("L0"))
    posterior.member_chunk = 8
    old8 = posterior.evaluate_sampling_batch(sampler[:8])
    posterior.member_chunk = 16
    new16 = posterior.evaluate_sampling_batch(sampler)
    rows = []
    for local, (step, walker) in enumerate(positions[:8]):
        source = {component: float(blob[step, walker][component]) for component in COMPONENTS}
        source["physical_target"] = float(blob[step, walker]["log_physical_posterior"])
        comparisons = {}
        for label, result in (("outer8_chunk8", old8[local]),
                              ("outer16_chunk16", new16[local])):
            physical = result.physical
            values = {component: float(getattr(physical, component)) for component in COMPONENTS}
            values["physical_target"] = float(physical.log_posterior)
            comparisons[label] = {"values": values,
                                  "delta_from_source": {key: values[key] - source[key]
                                                        for key in source}}
        rows.append({"source_task": source_task, "step": int(step + 2049),
                     "walker": int(walker), "source": source, "comparisons": comparisons})
    maximum = {label: {component: max(abs(row["comparisons"][label]["delta_from_source"][component])
                                     for row in rows)
                       for component in (*COMPONENTS, "physical_target")}
               for label in ("outer8_chunk8", "outer16_chunk16")}
    parity16 = all(value <= 1e-5 for value in maximum["outer16_chunk16"].values())
    root = Path(cfg["runtime_root"])
    write_json(root / "validation" / "JERC" / "parity_probe.json", {
        "schema": "iter011-bounded-parity-probe-v1", "site": site,
        "result": "diagnosis_complete", "source_task": source_task,
        "source_states": len(rows), "outer8_chunk8_evaluations": 8,
        "outer16_chunk16_evaluations": 16, "total_retry_evaluations": 24,
        "maximum_absolute_delta": maximum, "historical_parity_tolerance": 1e-5,
        "outer16_chunk16_within_original_tolerance": parity16,
        "rows": rows,
        "interpretation_limit": "A batch-shape match on eight states is a diagnosis; the full inventory must still pass unchanged per-state parity.",
    })
    print(f"ITER011_PARITY_PROBE_COMPLETE site=JERC source_task={source_task} matched16={parity16}", flush=True)


if __name__ == "__main__":
    main()
