"""Independent native-source reconstruction for Iter014 staged observations."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

from development.mcmc_optimization.slurm.iter002 import run_iter002 as old


NATIVE_ROOT = Path("/xdisk/chopinsong/chopinsong/CTSM_inputdata/lnd/clm2/neon_ncar/NEON/eval_files/v4")
ORIGIN = pd.Timestamp("2018-01-01 00:00:00")
END = pd.Timestamp("2025-01-01 00:00:00")
FACTOR = 12e-6 * 86400.0


def require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def _native_method(site: str, audit: dict) -> tuple[pd.DatetimeIndex, np.ndarray, np.ndarray, np.ndarray, np.ndarray, dict]:
    values = {name: [] for name in ("GPP_DT", "GPP", "qfNEE", "NEE_fqc", "GPP_fqc")}
    times = []
    identities = audit["four_site_raw_source_audit"][site]["raw_months"]["file_sha256"]
    for year in range(2018, 2025):
        for month in range(1, 13):
            name = f"{site}_eval_{year:04d}-{month:02d}.nc"
            path = NATIVE_ROOT / site / name
            require(old.sha256(path) == identities[name], f"{site} independent native source hash {name}")
            with xr.open_dataset(path) as opened:
                ds = opened.load()
            times.append(np.asarray(ds.time.values, dtype="datetime64[ns]"))
            for field in values:
                values[field].append(np.asarray(ds[field].values[:, 0, 0], dtype=np.float64))
    grid = pd.date_range(ORIGIN, END, freq="30min", inclusive="left")
    actual = pd.DatetimeIndex(np.concatenate(times))
    require(actual.equals(grid) and len(actual) == 122736, f"{site} independent native chronology")
    source = {name: np.concatenate(parts) for name, parts in values.items()}
    qc = ((source["qfNEE"] == 0)
          & np.isin(source["NEE_fqc"], (0, 2))
          & np.isin(source["GPP_fqc"], (0, 2)))
    outputs = []
    counts = []
    accepted = {}
    for name in ("GPP_DT", "GPP"):
        raw = source[name].reshape(-1, 2)
        good = (qc & np.isfinite(source[name])).reshape(-1, 2)
        count = good.sum(axis=1).astype(np.int8)
        mean = np.full(count.size, np.nan, dtype=np.float64)
        numerator = np.where(good[:, 0], raw[:, 0], 0.0) + np.where(good[:, 1], raw[:, 1], 0.0)
        np.divide(numerator, count, out=mean, where=count > 0)
        outputs.append(mean)
        counts.append(count)
        accepted[name] = int(np.count_nonzero(qc & np.isfinite(source[name])))
    return pd.date_range(ORIGIN, END, freq="h", inclusive="left"), outputs[0], outputs[1], counts[0], counts[1], accepted


def _missing_run_lengths(supported: np.ndarray) -> np.ndarray:
    lengths = np.zeros(supported.size, dtype=np.int32)
    position = 0
    while position < supported.size:
        if supported[position]:
            position += 1
            continue
        start = position
        while position < supported.size and not supported[position]:
            position += 1
        bracketed = start > 0 and position < supported.size and supported[start - 1] and supported[position]
        lengths[start:position] = position - start if bracketed else 32767
    return lengths


def _filled(values: np.ndarray, supported: np.ndarray, eligible: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    result = values.copy()
    fill = eligible & ~supported
    positions = np.arange(values.size)
    if np.any(fill):
        require(np.any(supported) and positions[fill].min() > positions[supported].min()
                and positions[fill].max() < positions[supported].max(),
                "independent interpolation requires brackets")
        result[fill] = np.interp(positions[fill], positions[supported], values[supported])
    return result, fill


def _same(actual: np.ndarray, expected: np.ndarray, label: str) -> None:
    np.testing.assert_allclose(np.asarray(actual), np.asarray(expected),
                               rtol=0, atol=1e-12, equal_nan=True,
                               err_msg=label)


def validate_native_gpp(site: str, hourly: xr.Dataset, daily: xr.Dataset,
                        audit: dict, *, dt_only: bool) -> dict:
    chronology, dt, nt, dt_count, nt_count, accepted = _native_method(site, audit)
    nday = len(chronology) // 24
    eligible_by_method = {}
    for method, count in (("DT", dt_count), ("NT", nt_count)):
        support = count > 0
        gap = _missing_run_lengths(support)
        eligible_by_method[method] = ((support.reshape(nday, 24).sum(axis=1) >= 20)
                                      & (gap.reshape(nday, 24).max(axis=1) <= 2))
    day = eligible_by_method["DT"] if dt_only else (eligible_by_method["DT"] & eligible_by_method["NT"])
    eligible_hours = np.repeat(day, 24)
    dt, dt_fill = _filled(dt, dt_count > 0, eligible_hours)
    if dt_only:
        require(np.all(np.isnan(nt)) and accepted["GPP"] == 0,
                "SOAP independently verified NT absence")
        nt_fill = np.zeros_like(dt_fill)
    else:
        nt, nt_fill = _filled(nt, nt_count > 0, eligible_hours)
    keep = ~((chronology.month == 2) & (chronology.day == 29))
    retained_day = ~((chronology[::24].month == 2) & (chronology[::24].day == 29))
    dt, nt = dt[keep] * FACTOR, nt[keep] * FACTOR
    dt_count, nt_count = dt_count[keep], nt_count[keep]
    dt_fill, nt_fill = dt_fill[keep], nt_fill[keep]
    noleap_days = np.arange(61320) // 24
    raw = dt if dt_only else (dt + nt) / 2.0
    half = np.full(raw.shape, np.nan) if dt_only else (dt - nt) / 2.0
    gated = np.maximum(raw, 0.0)
    sigma = (np.maximum(0.10 * np.abs(raw), 0.05) if dt_only else
             np.maximum.reduce([np.abs(half), 0.10 * np.abs(raw),
                                np.full(raw.size, 0.05)]))
    valid = np.isfinite(raw) & (np.arange(raw.size) >= 720)
    require(np.array_equal(np.asarray(hourly.gpp_time.values), np.arange(61320)),
            f"{site} independent noleap GPP coordinate")
    for name, expected in (("GPP_DT", dt), ("GPP_NT", nt),
                           ("GPP_raw", raw), ("GPP_halfdiff", half),
                           ("GPP_gated", gated), ("GPP_obs_sigma", sigma)):
        _same(hourly[name].values, expected, f"{site} independent {name}")
    for name, expected in (("GPP_DT_accepted_half_count", dt_count),
                           ("GPP_NT_accepted_half_count", nt_count),
                           ("GPP_DT_interpolated", dt_fill),
                           ("GPP_NT_interpolated", nt_fill),
                           ("GPP_valid", valid)):
        require(np.array_equal(np.asarray(hourly[name].values, dtype=bool if name.endswith("interpolated") or name == "GPP_valid" else np.int64),
                               np.asarray(expected, dtype=bool if name.endswith("interpolated") or name == "GPP_valid" else np.int64)),
                f"{site} independent {name}")
    frozen = day[retained_day]
    observed_frozen = np.asarray(daily.GPP_pre_fill_eligible.values, dtype=bool)
    observed_eligible = np.asarray(daily.GPP_eligible.values, dtype=bool)
    require(np.array_equal(observed_frozen, frozen)
            and np.array_equal(observed_eligible, frozen & (np.arange(2555) >= 30)),
            f"{site} independently frozen GPP eligibility")
    for day_number in np.flatnonzero(observed_eligible):
        selected = valid[noleap_days == day_number]
        require(np.count_nonzero(selected) == 24, f"{site} independent eligible 24-hour day")
        _same(daily.GPP_raw.values[day_number], np.mean(raw[noleap_days == day_number][selected]),
              f"{site} independent daily raw GPP")
        _same(daily.GPP_gated.values[day_number], np.mean(gated[noleap_days == day_number][selected]),
              f"{site} independent daily gated GPP")
        _same(daily.GPP_obs_sigma.values[day_number],
              np.sqrt(np.mean(np.square(sigma[noleap_days == day_number][selected]))),
              f"{site} independent daily GPP sigma")
    return {
        "native_qc_finite_dt_half_hours": accepted["GPP_DT"],
        "native_qc_finite_nt_half_hours": accepted["GPP"],
        "eligible_days": int(observed_eligible.sum()),
        "dt_interpolated_hours_noleap": int(dt_fill.sum()),
        "dt_interpolated_hours_after_history": int(np.count_nonzero(
            dt_fill & (np.arange(dt_fill.size) >= 720))),
    }


def validate_sr(site: str, hourly: xr.Dataset, daily: xr.Dataset,
                audit: dict) -> dict:
    record = audit["four_site_raw_source_audit"][site]["files"]["sr"]
    path = Path(record["path"])
    require(old.sha256(path) == record["sha256"], f"{site} independent SR source hash")
    with xr.open_dataset(path) as opened:
        source = opened.load()
    _, hours, keep = old.normalized_noleap_time(source.time.values, str(ORIGIN))
    sr = np.asarray(source.SR.values[keep], dtype=np.float64) * 86400.0
    supplied = None
    if "SR_err" in source:
        supplied = np.asarray(source.SR_err.values[keep], dtype=np.float64) * 86400.0
    fallback = np.maximum(0.10 * np.abs(sr), 0.05)
    if supplied is None:
        sigma = fallback
        flags = np.full(sr.size, 3, dtype=np.int8)
    else:
        valid_error = np.isfinite(supplied) & (supplied > 0)
        sigma = np.where(valid_error, supplied, fallback)
        flags = np.where(valid_error, 2, 3).astype(np.int8)
    source_valid = np.isfinite(sr)
    valid = source_valid & (hours >= 720)
    sigma[~source_valid] = np.nan
    flags[~source_valid] = 0
    require(np.array_equal(np.asarray(hourly.sr_time.values), hours),
            f"{site} independent SR noleap coordinate")
    _same(hourly.SR.values, sr, f"{site} independent hourly SR")
    _same(hourly.SR_obs_sigma.values, sigma, f"{site} independent hourly SR sigma")
    require(np.array_equal(hourly.SR_error_source.values, flags)
            and np.array_equal(np.asarray(hourly.SR_valid.values, dtype=bool), valid),
            f"{site} independent SR flags/eligibility")
    for index, day in enumerate(np.asarray(daily.sr_day.values, dtype=np.int64)):
        use = (hours // 24 == day) & valid
        eligible = np.count_nonzero(use) == 24
        require(bool(daily.SR_eligible.values[index]) == eligible,
                f"{site} independent SR daily coverage")
        if eligible:
            _same(daily.SR.values[index], np.mean(sr[use]), f"{site} independent daily SR")
            _same(daily.SR_obs_sigma.values[index], np.sqrt(np.mean(np.square(sigma[use]))),
                  f"{site} independent daily SR sigma")
    return {"eligible_days": int(np.count_nonzero(daily.SR_eligible.values)),
            "supplied_error_hours": int(np.count_nonzero(flags == 2)),
            "fallback_error_hours": int(np.count_nonzero(flags == 3))}


def validate_processed_soil(site: str, soil_payload: dict, soil_csv: Path,
                            soil_csv_sha256: str) -> None:
    require(old.sha256(soil_csv) == soil_csv_sha256,
            "independent processed soil source hash")
    frame = pd.read_csv(soil_csv)
    selected = frame.loc[frame.siteID == site]
    require(len(selected) == 1, f"{site} processed soil source row")
    row = selected.iloc[0]
    for source, product in (("totalSoilC_gC_m2", "TOTSOMC_gC_m2"),
                            ("totalSoilN_gN_m2", "TOTSOMN_gN_m2"),
                            ("CN_ratio", "CN_ratio"),
                            ("effectiveDepth_m", "effective_depth_m")):
        require(float(row[source]) == float(soil_payload[product]),
                f"{site} independent processed soil {product}")


def validate_uncertainty_depth(site: str, uncertainty: xr.Dataset,
                               audit: dict, release_root: Path) -> dict:
    manifest = json.loads((release_root / "release_manifest.json").read_text())
    records = {record["path"]: record for record in manifest["files"]}
    names = ("metric_summary.csv", "cn_member_balanced_summary.csv",
             "cn_member_balanced_covariance.csv")
    frames = {}
    for name in names:
        relative = "uncertainty/products/" + name
        path = release_root / relative
        require(old.sha256(path) == records[relative]["sha256"],
                f"{site} independently released uncertainty source {name}")
        frames[name] = pd.read_csv(path)
    metric = frames["metric_summary.csv"]
    summary = frames["cn_member_balanced_summary.csv"]
    covariance = frames["cn_member_balanced_covariance.csv"]
    for stage, prefix in (("gpp", "GPP"), ("sr", "SR")):
        for metric_name in ("rmse", "bias"):
            observed = np.asarray(uncertainty[f"{prefix}_surrogate_{metric_name}"].values,
                                  dtype=np.float64)
            for index, resolution in enumerate(("hourly", "daily")):
                rows = metric.loc[(metric.site == site) & (metric.stage == stage)
                                  & (metric.partition == "validation")
                                  & (metric.scale == "physical")
                                  & (metric.resolution == resolution)
                                  & (metric.metric == metric_name)]
                require(len(rows) == 1 and observed[index] == float(rows.iloc[0]["mean"]),
                        f"{site} independently released {stage}/{resolution}/{metric_name}")
    surrogate_bias = np.empty(2, dtype=np.float64)
    surrogate_cov = np.empty((2, 2), dtype=np.float64)
    for i, target in enumerate(("TOTSOMC", "TOTSOMN")):
        rows = summary.loc[(summary.site == site) & (summary.target == target)
                           & (summary.member_balanced_metric == "mean_log_error")]
        require(len(rows) == 1 and int(rows.iloc[0]["equal_weight_member_rows"]) == 819,
                f"{site} independent surrogate bias population")
        surrogate_bias[i] = float(rows.iloc[0]["mean"])
        for j, other in enumerate(("TOTSOMC", "TOTSOMN")):
            pair = covariance.loc[(covariance.site == site)
                                  & (covariance.row_target == target)
                                  & (covariance.column_target == other)]
            require(len(pair) == 1 and int(pair.iloc[0]["equal_weight_members"]) == 819,
                    f"{site} independent surrogate covariance population")
            surrogate_cov[i, j] = float(pair.iloc[0]["member_balanced_log_error_covariance"])
    _same(uncertainty.surrogate_log_bias.values, surrogate_bias,
          f"{site} independent surrogate C/N bias")
    _same(uncertainty.surrogate_log_covariance.values, surrogate_cov,
          f"{site} independent surrogate C/N covariance")
    source = audit["four_site_raw_source_audit"][site]["files"]["ppe2_preprocess"]
    depth_path = Path(source["path"])
    require(old.sha256(depth_path) == source["sha256"],
            f"{site} independent PPE2 depth source identity")
    with xr.open_dataset(depth_path) as opened:
        ds = opened.load()
    require(ds.sizes.get("member") == 1024
            and np.array_equal(ds.member.values, np.arange(1, 1025)),
            f"{site} independent PPE2 depth member population")
    member_fraction = np.stack((ds.SOC_DEPTH_FRACTION.values,
                                ds.SON_DEPTH_FRACTION.values), axis=1).astype(np.float64)
    require(member_fraction.shape == (1024, 2)
            and np.all(np.isfinite(member_fraction))
            and np.all((member_fraction > 0) & (member_fraction < 1)),
            f"{site} independent PPE2 member depth fractions")
    fraction = member_fraction.sum(axis=0) / 1024.0
    full = np.stack((ds.TOTSOMC.values, ds.TOTSOMN.values), axis=1).astype(np.float64)
    shallow = np.stack((ds.TOTSOMC_NEONDEPTH.values,
                        ds.TOTSOMN_NEONDEPTH.values), axis=1).astype(np.float64)
    residual = np.log(fraction.reshape(1, 2) * full / shallow)
    depth_bias = residual.sum(axis=0) / 1024.0
    depth_cov = np.cov(residual.T, ddof=1)
    _same(uncertainty.depth_fraction.values, fraction,
          f"{site} independent full-ensemble depth fraction")
    _same(uncertainty.depth_log_bias.values, depth_bias,
          f"{site} independent paired depth bias")
    _same(uncertainty.depth_log_covariance.values, depth_cov,
          f"{site} independent paired depth covariance")
    for index, cv in enumerate((0.2, 0.3, 0.5)):
        expected = np.eye(2) * np.log1p(cv * cv) + surrogate_cov + depth_cov
        _same(uncertainty.total_log_covariance.values[index], expected,
              f"{site} independent total C/N covariance")
        np.linalg.cholesky(expected)
    _same(uncertainty.total_log_bias_correction.values,
          surrogate_bias + depth_bias,
          f"{site} independent total C/N bias")
    return {"surrogate_member_count": 819, "depth_member_count": 1024,
            "depth_fraction": fraction.tolist(),
            "depth_covariance": depth_cov.tolist()}
