#!/usr/bin/env python3
"""Cache-only Iter013 PPE1 scientific product derivation."""
from __future__ import annotations

import argparse
from pathlib import Path

from model_ELM.mcmc_calibration_derived import derive_site, synthesize_derived


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--historical-root", type=Path, required=True)
    parser.add_argument("--output-root", type=Path, required=True)
    parser.add_argument("--site")
    parser.add_argument("--synthesize", action="store_true")
    arguments = parser.parse_args()
    if arguments.synthesize == bool(arguments.site):
        parser.error("choose exactly one of --site or --synthesize")
    if arguments.site:
        report = derive_site(historical_root=arguments.historical_root,
                             output_root=arguments.output_root, site=arguments.site)
        print(f"DERIVED_SITE_PASS site={report['site']} candidates={report['candidate_count']}", flush=True)
    else:
        report = synthesize_derived(historical_root=arguments.historical_root,
                                    output_root=arguments.output_root)
        print(f"DERIVED_SYNTHESIS_PASS figures={report['figure_count']}", flush=True)


if __name__ == "__main__":
    main()
