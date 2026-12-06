#!/usr/bin/env python3
"""Independent CLI for OLMT ensemble and standalone NetCDF parameter exports."""
from __future__ import annotations

import argparse
from pathlib import Path

from model_ELM.mcmc_parameter_export import export


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args()
    report = export(args.config)
    print(f"PARAMETER_EXPORT_PASS sites={','.join(report['sites'])}", flush=True)


if __name__ == "__main__":
    main()
