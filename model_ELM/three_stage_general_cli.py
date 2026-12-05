"""Reusable configured preparation, direct fitting, evaluation, and release entrypoints.

Each command consumes an explicit JSON configuration and refuses an existing output.
Iteration-specific drivers remain responsible for their approved resource and scope limits.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .three_stage_data import require, sha256_file
from .three_stage_general import (
    CampaignSnapshot, evaluate_chain, fit_direct_chain, load_general_release,
    plot_flux_diagnostics, prepare_snapshot, stage_release_envelope, validate_run_config, _write_json,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("prepare", "fit", "evaluate", "plot", "release"))
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    config = json.loads(args.config.read_text(encoding="utf-8"))
    require(config.get("schema") == "three-stage-general-cli-config-v1", "general CLI config schema invalid")
    require(config.get("command") == args.command, "general CLI command identity mismatch")
    require(not args.output.exists(), "general CLI output exists")
    if args.command == "prepare":
        snapshot = prepare_snapshot(Path(config["source_root"]), args.output,
                                    sites=config["sites"], hour_count_by_site=config["hour_count_by_site"])
        require(snapshot.snapshot_sha256 == sha256_file(snapshot.snapshot_path), "prepared snapshot hash mismatch")
        return 0
    snapshot = CampaignSnapshot(Path(config["snapshot_root"]), verify_components=True)
    run_config = config["run_config"]
    resolved = validate_run_config(run_config, snapshot)
    require(run_config["snapshot_root"] == str(snapshot.root), "run snapshot root mismatch")
    if args.command == "fit":
        fit_direct_chain(snapshot, run_config, args.output)
        return 0
    package = Path(config["artifact_directory"])
    engine = load_general_release(snapshot.root, package,
                                  expected_snapshot_sha256=snapshot.snapshot_sha256,
                                  expected_split_sha256=sha256_file(snapshot.split_path),
                                  expected_manifest_sha256=config["artifact_manifest_sha256"])
    if args.command == "evaluate":
        report = evaluate_chain(snapshot, engine, run_config)
        _write_json(args.output, {**report, "resolved_config_sha256": sha256_file(args.config)})
    elif args.command == "plot":
        plot_flux_diagnostics(snapshot, engine, run_config, args.output)
    else:
        require(args.command == "release", "unsupported general CLI command")
        stage_release_envelope(snapshot, package, args.output,
                               release_name=resolved["release_name"],
                               fixture_only=resolved["mode"] == "fixture_only",
                               run_config=resolved)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
