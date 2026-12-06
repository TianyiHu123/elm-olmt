#!/usr/bin/env python3
"""Run one immutable site/target/population M3 calibration chain."""
from __future__ import annotations

import argparse
from pathlib import Path

from model_ELM.mcmc_calibration_config import load_config
from model_ELM.mcmc_calibration_sampling import sample_production


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--site", required=True)
    parser.add_argument("--task", type=int, required=True)
    parser.add_argument("--threads", type=int, required=True)
    parser.add_argument("--attempt", type=int, default=1)
    args = parser.parse_args()
    report = sample_production(load_config(args.config), site=args.site,
                               task=args.task, threads=args.threads,
                               attempt=args.attempt)
    print(f"CALIBRATION_SAMPLER_PASS site={args.site} task={args.task} "
          f"target={report['target']['target_id']} population={report['population_id']}", flush=True)


if __name__ == "__main__":
    main()
