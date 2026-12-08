#!/usr/bin/env python3
"""Validate exact current-target restart and cross-target isolation at one site."""
from __future__ import annotations

import argparse
from pathlib import Path

from model_ELM.mcmc_calibration_config import load_config
from model_ELM.mcmc_calibration_initialization import write_json_exclusive
from model_ELM.mcmc_calibration_sampling import (
    sample_production_validation, validate_target_restart,
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--site")
    parser.add_argument("--task", type=int)
    parser.add_argument("--threads", type=int, required=True)
    parser.add_argument("--source-manifest", type=Path)
    parser.add_argument("--attempt", type=int, default=1)
    args = parser.parse_args()
    config = load_config(args.config)
    if config.get("schema") == "mcmc-calibration-scientific-config-v2" \
            and config.get("run_kind") == "production":
        if args.task is None or args.source_manifest is None:
            raise ValueError("production restart validation requires task and source manifest")
        report = sample_production_validation(
            config, task=args.task, threads=args.threads,
            source_manifest=args.source_manifest, attempt=args.attempt)
        site = report["site"]
    else:
        if args.site is None or args.task is not None:
            raise ValueError("historical restart validation requires site only")
        site = args.site
        report = validate_target_restart(config, site=site, threads=args.threads)
        path = Path(config["runtime_root"]) / "validation" / site / "restart_report.json"
        write_json_exclusive(path, report)
    print(f"CALIBRATION_RESTART_PASS site={site} threads={args.threads}", flush=True)


if __name__ == "__main__":
    main()
