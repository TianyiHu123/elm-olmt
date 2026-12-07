#!/usr/bin/env python3
"""Run one immutable site/target/population M3 calibration chain."""
from __future__ import annotations

import argparse
from pathlib import Path

from model_ELM.mcmc_calibration_config import load_config
from model_ELM.mcmc_calibration_sampling import sample_integration_fixture, sample_production


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--site", required=True)
    parser.add_argument("--task", type=int, required=True)
    parser.add_argument("--threads", type=int, required=True)
    parser.add_argument("--attempt", type=int, default=1)
    parser.add_argument("--source-manifest", type=Path)
    args = parser.parse_args()
    config = load_config(args.config)
    if config.get("run_kind") == "integration_validation_fixture":
        if args.source_manifest is None:
            raise ValueError("integration fixture requires an immutable submitted source manifest")
        report = sample_integration_fixture(config, site=args.site,
                                            task=args.task, threads=args.threads,
                                            source_manifest=args.source_manifest,
                                            attempt=args.attempt)
    else:
        report = sample_production(config, site=args.site,
                                   task=args.task, threads=args.threads,
                                   attempt=args.attempt)
    print(f"CALIBRATION_SAMPLER_PASS site={args.site} task={args.task} "
          f"target={report['target']['target_id']} population={report['population_id']}", flush=True)


if __name__ == "__main__":
    main()
