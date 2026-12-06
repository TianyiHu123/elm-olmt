#!/usr/bin/env python3
"""Validate exact current-target restart and cross-target isolation at one site."""
from __future__ import annotations

import argparse
from pathlib import Path

from model_ELM.mcmc_calibration_config import load_config
from model_ELM.mcmc_calibration_initialization import write_json_exclusive
from model_ELM.mcmc_calibration_sampling import validate_target_restart


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--site", required=True)
    parser.add_argument("--threads", type=int, required=True)
    args = parser.parse_args()
    config = load_config(args.config)
    report = validate_target_restart(config, site=args.site, threads=args.threads)
    path = Path(config["runtime_root"]) / "validation" / args.site / "restart_report.json"
    write_json_exclusive(path, report)
    print(f"CALIBRATION_RESTART_PASS site={args.site} threads={args.threads}", flush=True)


if __name__ == "__main__":
    main()
