#!/usr/bin/env python3
"""Stage four-site observation-only products for Iter014 release_0003.

ABBY/JERC are byte copies. OSBS follows the paired Iter007 method. SOAP uses
the approved DT-only GPP policy; its unavailable NT and half-difference stay
missing. PPE2 uncertainty and depth products are built by a separate stage.
"""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

from development.mcmc_optimization.slurm.iter002 import run_iter002 as base
from development.mcmc_optimization.slurm.iter007 import run_iter007 as paired


REPO = Path("/xdisk/chopinsong/tianyihu/elm-olmt-mcmc")
REFERENCE_PAYLOADS = ("flux_hourly.nc", "flux_daily.nc", "soil_cn.json", "qc_report.json")
SITES = ("ABBY", "JERC", "OSBS", "SOAP")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def read_json(path: Path) -> dict:
    value = json.loads(path.read_text(encoding="utf-8"))
    require(isinstance(value, dict), f"JSON object required: {path}")
    return value


def load_config(path: Path) -> tuple[dict, dict, dict, dict]:
    cfg = read_json(path)
    require(cfg.get("schema") == "mcmc-iter014-observation-preparation-config-v1", "configuration schema")
    require(tuple(cfg["sites"]) == SITES and cfg["copy_sites"] == ["ABBY", "JERC"]
            and cfg["paired_gpp_sites"] == ["OSBS"]
            and cfg["dt_only_gpp_sites"] == ["SOAP"], "site/policy contract")
    require(Path.cwd().resolve() == REPO.resolve(), "wrong physical worktree")
    require(cfg["calendar"] == "noleap" and cfg["canonical_origin"] == paired.SRC_START
            and cfg["history_hours"] == 720 and cfg["gpp_qc_policy"] == "q0_n02_g02"
            and cfg["gpp_gap_policy"] == "linear_bracketed_v1"
            and cfg["gpp_min_prefill_hours_per_method"] == 20
            and cfg["gpp_max_bracketed_gap_hours"] == 2
            and cfg["daily_required_hours"] == 24
            and cfg["gpp_absolute_floor_gC_m2_day"] == 0.05
            and cfg["sr_absolute_floor_gC_m2_day"] == 0.05, "observation numerical policy")
    base_path = REPO / cfg["base_config"]
    require(base.sha256(base_path) == cfg["base_config_sha256"], "Iter002 source configuration hash")
    base_cfg = read_json(base_path)
    for name in ("soil_csv", "soil_script"):
        record = base_cfg["sources"][name]
        require(base.sha256(Path(record["path"])) == record["sha256"],
                f"processed soil {name} source hash")
    audit_path = Path(cfg["source_audit_path"])
    require(base.sha256(audit_path) == cfg["source_audit_sha256"], "Iter013 source audit hash")
    audit = read_json(audit_path)
    require(set(audit["four_site_raw_source_audit"]) == set(SITES), "Iter013 four-site audit inventory")
    reference = Path(cfg["reference_release_root"])
    for name, key in (("catalog.json", "reference_catalog_sha256"),
                      ("release_manifest.json", "reference_manifest_sha256"),
                      ("validation_report.json", "reference_validation_sha256")):
        require(base.sha256(reference / name) == cfg[key], f"release_0002 {name} hash")
    manifest = read_json(reference / "release_manifest.json")
    for record in manifest["files"]:
        source = reference / record["path"]
        require(source.is_file() and source.stat().st_size == record["size_bytes"]
                and base.sha256(source) == record["sha256"], f"release_0002 payload {source}")
    require(not Path(cfg["published_root"]).exists(), "release_0003 already published")
    stage = Path(cfg["staging_root"])
    require(not stage.exists() or (stage.is_dir() and not any(stage.iterdir())),
            "release_0003 stage is not empty")
    return cfg, base_cfg, audit, manifest


def verify_source_inventory(audit: dict) -> dict:
    verified = {}
    for site in SITES:
        entry = audit["four_site_raw_source_audit"][site]
        for name, record in entry["files"].items():
            path = Path(record["path"])
            require(path.is_file() and base.sha256(path) == record["sha256"],
                    f"{site} {name} source hash")
        months = entry["raw_months"]["file_sha256"]
        require(len(months) == 84, f"{site} native monthly inventory count")
        for filename, digest in months.items():
            source = paired.NATIVE / site / filename
            require(source.is_file() and base.sha256(source) == digest,
                    f"{site} native monthly source hash: {filename}")
        verified[site] = {
            "sources": {name: record["sha256"] for name, record in entry["files"].items()},
            "native_monthly_inventory_sha256": entry["raw_months"]["inventory_sha256"],
            "native_monthly_count": len(months),
        }
    return verified


def _method_eligible(count: np.ndarray, nday: int) -> np.ndarray:
    support = count > 0
    gaps = paired.gap_lengths(support)
    return ((support.reshape(nday, 24).sum(axis=1) >= 20)
            & (gaps.reshape(nday, 24).max(axis=1) <= 2))


def reconstruct_gpp(site: str, *, dt_only: bool, soap_expected: dict) -> dict:
    chronology, dt, nt, dt_count, nt_count = paired.native_site(site)
    require(len(chronology) == 61368 and len(chronology) % 24 == 0,
            f"{site} physical hourly chronology")
    nday = len(chronology) // 24
    native_accepted_dt = int(dt_count.sum())
    native_accepted_nt = int(nt_count.sum())
    dt_support, nt_support = dt_count > 0, nt_count > 0
    dt_eligible = _method_eligible(dt_count, nday)
    nt_eligible = _method_eligible(nt_count, nday)
    physical_eligible = dt_eligible if dt_only else dt_eligible & nt_eligible
    eligible_hours = np.repeat(physical_eligible, 24)
    dt, dt_fill = paired.interpolate_eligible(dt, dt_support, eligible_hours)
    interpolated_gregorian = int(dt_fill.sum())
    if dt_only:
        require(np.all(np.isnan(nt)) and not np.any(nt_count), "SOAP NT must remain missing")
        nt_fill = np.zeros_like(dt_fill)
    else:
        nt, nt_fill = paired.interpolate_eligible(nt, nt_support, eligible_hours)
    require(np.all(np.isfinite(dt.reshape(nday, 24)[physical_eligible])),
            f"{site} DT eligible day unfilled")
    if not dt_only:
        require(np.all(np.isfinite(nt.reshape(nday, 24)[physical_eligible])),
                f"{site} NT eligible day unfilled")
    keep = ~((chronology.month == 2) & (chronology.day == 29))
    normalized, hours, _ = base.normalized_noleap_time(chronology.values, paired.SRC_START)
    require(np.array_equal(hours, np.arange(61320)), f"{site} canonical noleap hours")
    keep_day = ~((chronology[::24].month == 2) & (chronology[::24].day == 29))
    frozen = physical_eligible[keep_day]
    dt, nt = dt[keep] * paired.NATIVE_FACTOR, nt[keep] * paired.NATIVE_FACTOR
    dt_count, nt_count = dt_count[keep], nt_count[keep]
    dt_fill, nt_fill = dt_fill[keep], nt_fill[keep]
    dt_support, nt_support = dt_support[keep], nt_support[keep]
    raw = dt if dt_only else (dt + nt) / 2.0
    half = np.full(raw.shape, np.nan) if dt_only else (dt - nt) / 2.0
    source_valid = dt_support if dt_only else dt_support & nt_support
    valid = np.isfinite(raw) & (hours >= 720)
    sigma = (np.maximum(0.10 * np.abs(raw), 0.05) if dt_only else
             np.maximum.reduce([np.abs(half), 0.10 * np.abs(raw),
                                np.full(raw.size, 0.05)]))
    sigma[~np.isfinite(raw)] = np.nan
    gated = np.maximum(raw, 0.0)
    daily = base.daily_groups(hours, valid, {"GPP_raw": raw, "GPP_gated": gated,
                                                 "GPP_gate_after": gated}, sigma, 24)
    daily["GPP_gate_after"] = np.maximum(daily["GPP_raw"], 0.0)
    require(np.array_equal(daily["eligible"], frozen & (daily["day"] * 24 >= 720)),
            f"{site} daily GPP eligibility changed after fill")
    interpolated_after_history = int(np.count_nonzero(dt_fill & (hours >= 720)))
    interpolated_noleap = int(dt_fill.sum())
    annual = pd.Series(daily["eligible"].astype(np.int8), index=normalized[::24]).groupby(
        normalized[::24].year).sum().astype(int).tolist()
    if dt_only:
        require(soap_expected["native_half_hours"] == 122736,
                "SOAP approved native chronology count")
        diagnostic = {
            "qc_finite_dt_half_hours": native_accepted_dt,
            "finite_nt_half_hours": native_accepted_nt,
            "eligible_days_after_history": int(daily["eligible"].sum()),
            "interpolated_eligible_hours_gregorian": interpolated_gregorian,
            "interpolated_eligible_hours_noleap": interpolated_noleap,
            "interpolated_eligible_hours_after_history": interpolated_after_history,
            "annual_eligible_days_2018_to_2024": annual,
        }
        print("ITER014_SOAP_PRE_GATE " + json.dumps(diagnostic, sort_keys=True), flush=True)
        require(native_accepted_dt == soap_expected["qc_finite_dt_half_hours"]
                and native_accepted_nt == soap_expected["finite_nt_half_hours"],
                "SOAP approved native QC half-hour counts")
        require(int(daily["eligible"].sum()) == soap_expected["eligible_days_after_history"]
                and interpolated_after_history == soap_expected["interpolated_eligible_hours"]
                and annual == soap_expected["annual_eligible_days_2018_to_2024"],
                "SOAP approved DT-only daily/interpolation counts: "
                + json.dumps({"observed": diagnostic, "expected": soap_expected}, sort_keys=True))
    return {
        "time": normalized, "hours": hours, "excluded": chronology[~keep],
        "dt": dt, "nt": nt, "raw": raw, "half": half, "gated": gated,
        "sigma": sigma, "dt_count": dt_count, "nt_count": nt_count,
        "dt_fill": dt_fill, "nt_fill": nt_fill,
        "dt_support": dt_support, "nt_support": nt_support,
        "source_valid": source_valid, "valid": valid, "daily": daily,
        "frozen": frozen, "native_accepted_dt": native_accepted_dt,
        "native_accepted_nt": native_accepted_nt, "annual": annual,
        "dt_interpolated_after_history": interpolated_after_history,
        "dt_interpolated_noleap": interpolated_noleap,
        "dt_interpolated_gregorian": interpolated_gregorian,
    }


def stage_reconstructed_site(cfg: dict, base_cfg: dict, audit: dict, site: str) -> dict:
    stage = Path(cfg["staging_root"])
    source = audit["four_site_raw_source_audit"][site]["files"]
    local = dict(base_cfg)
    local["site_sources"] = dict(base_cfg["site_sources"])
    local["site_sources"][site] = {
        "gpp": [source["gpp"]["path"], source["gpp"]["sha256"]],
        "annual": [source["annual"]["path"], source["annual"]["sha256"]],
        "sr": [source["sr"]["path"], source["sr"]["sha256"]],
        "raw_soil": [source["soil"]["path"], source["soil"]["sha256"]],
        "depth": [source["ppe2_preprocess"]["path"], source["ppe2_preprocess"]["sha256"]],
    }
    local["staging_root"] = str(stage)
    local["gpp_min_hours"] = 24
    local["sr_min_hours"] = 24
    _, arrays = base.prepare_flux_site(local, site)
    root = stage / "sites" / site
    with xr.open_dataset(root / "flux_hourly.nc") as opened:
        hourly = opened.load()
    with xr.open_dataset(root / "flux_daily.nc") as opened:
        daily = opened.load()
    dt_only = site == "SOAP"
    gpp = reconstruct_gpp(site, dt_only=dt_only, soap_expected=cfg["soap_expected"])
    for name, value in (("GPP_DT", gpp["dt"]), ("GPP_NT", gpp["nt"]),
                        ("GPP_raw", gpp["raw"]), ("GPP_halfdiff", gpp["half"]),
                        ("GPP_gated", gpp["gated"]), ("GPP_obs_sigma", gpp["sigma"])):
        hourly[name].values[:] = value
    for name, value in (("GPP_valid_source", gpp["source_valid"]),
                        ("GPP_valid", gpp["valid"])):
        hourly[name].values[:] = np.asarray(value, dtype=np.int8)
    hourly["GPP_error_source"].values[:] = np.where(np.isfinite(gpp["raw"]),
                                                       4 if dt_only else 1, 0).astype(np.int8)
    hourly["GPP_error_source"].attrs.update({
        "flag_values": [0, 1, 4],
        "flag_meanings": "missing paired_halfdiff_relative_floor dt_only_relative_floor",
    })
    for name in ("GPP_source_time_unix_ns", "GPP_normalized_time_unix_ns"):
        hourly[name].values[:] = gpp["time"].asi8
    hourly["GPP_excluded_source_time_unix_ns"].values[:] = gpp["excluded"].asi8
    for name, value in (("GPP_DT_accepted_half_count", gpp["dt_count"]),
                        ("GPP_NT_accepted_half_count", gpp["nt_count"]),
                        ("GPP_DT_pre_fill_support", gpp["dt_support"]),
                        ("GPP_NT_pre_fill_support", gpp["nt_support"]),
                        ("GPP_DT_interpolated", gpp["dt_fill"]),
                        ("GPP_NT_interpolated", gpp["nt_fill"])):
        hourly[name] = (("gpp_time",), np.asarray(value, dtype=np.int8))
    hourly.attrs.update({
        "gpp_qc_policy": "q0_n02_g02",
        "gpp_interpolation_policy": "linear_bracketed_v1",
        "gpp_interpolation_chronology": "Gregorian physical hourly grid before leap-day exclusion",
        "gpp_observation_policy": "dt_only_relative_10_percent_floor_0p05_v1" if dt_only else "paired_dt_nt_halfdiff_v1",
    })
    gd = gpp["daily"]
    for name, key in (("GPP_raw", "GPP_raw"), ("GPP_gated", "GPP_gated"),
                      ("GPP_gate_after_daily", "GPP_gate_after"),
                      ("GPP_obs_sigma", "sigma"), ("GPP_valid_hour_count", "count"),
                      ("GPP_eligible", "eligible"), ("GPP_source_hour_index", "hour_index")):
        daily[name].values[:] = gd[key]
    daily["GPP_pre_fill_eligible"] = (("gpp_day",), gpp["frozen"].astype(np.int8))
    daily["GPP_DT_pre_fill_hour_count"] = (("gpp_day",),
        gpp["dt_count"].reshape(-1, 24).astype(bool).sum(axis=1).astype(np.int8))
    daily["GPP_NT_pre_fill_hour_count"] = (("gpp_day",),
        gpp["nt_count"].reshape(-1, 24).astype(bool).sum(axis=1).astype(np.int8))
    daily.attrs.update({
        "gpp_min_hours": 24, "sr_min_hours": 24,
        "gpp_pre_fill_min_hours": 20, "gpp_reconstructed_hours": 24,
        "gpp_max_physical_gap_hours": 2,
        "gpp_reconstruction_policy": "linear_bracketed_v1",
        "gpp_qc_policy": "q0_n02_g02",
        "gpp_observation_policy": hourly.attrs["gpp_observation_policy"],
    })
    sr_daily = base.daily_groups(arrays["sh"], arrays["svalid"],
        {"SR": np.asarray(hourly.SR.values)}, np.asarray(hourly.SR_obs_sigma.values), 24)
    require(np.array_equal(sr_daily["day"], daily.sr_day.values), f"{site} SR day coordinate")
    for name, key in (("SR", "SR"), ("SR_obs_sigma", "sigma"),
                      ("SR_valid_hour_count", "count"), ("SR_eligible", "eligible"),
                      ("SR_source_hour_index", "hour_index")):
        daily[name].values[:] = sr_daily[key]
    base.write_netcdf(root / "flux_hourly.nc", hourly)
    base.write_netcdf(root / "flux_daily.nc", daily)
    soil = pd.read_csv(base_cfg["sources"]["soil_csv"]["path"])
    row = soil.loc[soil.siteID == site]
    require(len(row) == 1, f"{site} processed soil observation row")
    row = row.iloc[0]
    expected_depth = 2.13 if site == "SOAP" else 2.0
    require(float(row.effectiveDepth_m) == expected_depth
            and float(row.totalSoilC_gC_m2) > 0
            and float(row.totalSoilN_gN_m2) > 0
            and np.isfinite(float(row.CN_ratio)) and float(row.CN_ratio) > 0
            and np.isclose(float(row.CN_ratio),
                           float(row.totalSoilC_gC_m2) / float(row.totalSoilN_gN_m2),
                           rtol=1e-10, atol=0), f"{site} processed soil stock/depth/ratio")
    base.dump_json(root / "soil_cn.json", {
        "schema": "mcmc-soil-cn-observation-v1", "site": site,
        "TOTSOMC_gC_m2": float(row.totalSoilC_gC_m2),
        "TOTSOMN_gN_m2": float(row.totalSoilN_gN_m2),
        "CN_ratio": float(row.CN_ratio),
        "effective_depth_m": expected_depth,
        "source": base_cfg["sources"]["soil_csv"],
        "processing_script": base_cfg["sources"]["soil_script"],
        "definition": "processed NEON soil horizon stocks integrated to effective depth; no Iter014 rederivation",
    })
    eligible_dates = gpp["time"][::24][gd["eligible"]]
    report = {
        "schema": "mcmc-observation-qc-v2", "site": site,
        "gpp_observation_policy": hourly.attrs["gpp_observation_policy"],
        "gpp_qc_policy": "q0_n02_g02",
        "gpp_native_accepted_dt_half_hours": gpp["native_accepted_dt"],
        "gpp_native_accepted_nt_half_hours": gpp["native_accepted_nt"],
        "gpp_eligible_days": int(gd["eligible"].sum()),
        "gpp_dt_interpolated_hours_after_history": gpp["dt_interpolated_after_history"],
        "gpp_dt_interpolated_hours_noleap": gpp["dt_interpolated_noleap"],
        "gpp_dt_interpolated_hours_gregorian": gpp["dt_interpolated_gregorian"],
        "gpp_nt_interpolated_hours_noleap": int(gpp["nt_fill"].sum()),
        "gpp_first_eligible_date": str(eligible_dates[0].date()) if len(eligible_dates) else None,
        "gpp_last_eligible_date": str(eligible_dates[-1].date()) if len(eligible_dates) else None,
        "gpp_annual_eligible_days_2018_to_2024": gpp["annual"],
        "gpp_negative_raw_hours": int(np.count_nonzero(gpp["valid"] & (gpp["raw"] < 0))),
        "sr_eligible_days": int(sr_daily["eligible"].sum()),
        "sr_supplied_error_hours": int(np.count_nonzero(hourly.SR_error_source.values == 2)),
        "sr_fallback_error_hours": int(np.count_nonzero(hourly.SR_error_source.values == 3)),
        "sr_interpolated_hours": 0,
        "gpp_dt_only_error_model": "fixed heuristic, not empirically calibrated partitioning error" if dt_only else None,
    }
    base.dump_json(root / "qc_report.json", report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, required=True)
    args = parser.parse_args()
    cfg, base_cfg, audit, reference_manifest = load_config(args.config)
    verified = verify_source_inventory(audit)
    stage = Path(cfg["staging_root"])
    stage.mkdir(parents=True, exist_ok=True)
    source_records = {record["path"]: record for record in reference_manifest["files"]}
    copied = {}
    for site in cfg["copy_sites"]:
        copied[site] = {}
        target_root = stage / "sites" / site
        target_root.mkdir(parents=True)
        for name in REFERENCE_PAYLOADS:
            relative = f"sites/{site}/{name}"
            source = Path(cfg["reference_release_root"]) / relative
            target = target_root / name
            require(relative in source_records, f"reference payload missing: {relative}")
            shutil.copyfile(source, target)
            digest = base.sha256(target)
            require(digest == source_records[relative]["sha256"]
                    and digest == base.sha256(source), f"copied observation mismatch: {relative}")
            copied[site][name] = digest
    rebuilt = {site: stage_reconstructed_site(cfg, base_cfg, audit, site)
               for site in ("OSBS", "SOAP")}
    diagnostic = {
        "schema": "mcmc-iter014-observation-preparation-v1", "result": "pass",
        "copy_release": "release_0002", "copied_payload_sha256": copied,
        "source_inventory": verified, "rebuilt": rebuilt,
        "soap_policy": "DT-only GPP; sigma=max(0.10*abs(GPP_raw),0.05) gC/m2/day; NT and half-difference unavailable",
    }
    require(base.tree_size(stage) <= 256 * 1024 * 1024, "staged release exceeds 256 MiB cap")
    base.dump_json(stage / "diagnostics/observation_preparation.json", diagnostic)
    print(json.dumps({"result": "pass", "copied": list(copied),
                      "rebuilt": {site: report["gpp_eligible_days"] for site, report in rebuilt.items()},
                      "stage_bytes": base.tree_size(stage)}, sort_keys=True))


if __name__ == "__main__":
    main()
