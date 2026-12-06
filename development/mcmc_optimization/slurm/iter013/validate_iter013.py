"""Independent cache, figure and ELM export validation for Iter013."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import netCDF4 as nc
import numpy as np
import matplotlib.pyplot as plt

from model_ELM.mcmc_calibration_figures import plot_gap_safe_flux
from model_ELM.mcmc_parameter_export import parameter_mapping, sha256, target_index
from model_ELM.mcmc_prior import PARAMETER_NAMES


ROOT = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter013_ppe1_finalization_ppe2_readiness")
OLD = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter012_reusable_pipeline_production")
MAPPING = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe_vertc/params/NEON_ppe_vertc_parmfile")
CONTROL = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe2_vertc/params")
IDS = {"ABBY": ["abby_c05703", "abby_c06212", "abby_c06288"],
       "JERC": ["jerc_c05803", "jerc_c04159", "jerc_c03912"]}
INVENTORY_HASH = {"ABBY": "0c403275b62151ffe7fc74c7b2f004c9965f7c5c3a6274c559b1c2a7eaf6dd5b",
                  "JERC": "997cde3edeb7ce2165e798e4dfd902ea1ae66e3523df542c24ec89101318e2dc"}
CONTROL_HASH = "3876806bdaf2c432dde41db748b139b962068f6c1b0a1c86324c60eaf91042e9"


def read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def raw(variable: object) -> np.ndarray:
    variable.set_auto_maskandscale(False)
    return np.asarray(variable[...]).copy()


def validate_gap_color_fixture() -> None:
    days = np.asarray([1, 2, 3, 10, 11, 20], dtype=np.int64)
    candidates = [{"candidate_id": "balanced"}, {"candidate_id": "medoid"}]
    predictions = np.asarray([[1., 2., 3., 4., 5., 6.],
                              [2., 3., 4., 5., 6., 7.]])
    figure, axis = plt.subplots()
    try:
        plot_gap_safe_flux(axis, days=days, observed=np.arange(6., dtype=float),
                           sigma=np.ones(6), quantiles=np.tile(np.arange(6.), (3, 1)),
                           candidates=candidates, shown=[0, 1], predictions=predictions,
                           winner=0)
        _, labels = axis.get_legend_handles_labels()
        for candidate in candidates:
            key = f"candidate:{candidate['candidate_id']}"
            lines = [line for line in axis.get_lines() if line.get_gid() == key]
            if len(lines) != 3 or len({line.get_color() for line in lines}) != 1:
                raise RuntimeError(f"F02 candidate color changes across gaps: {key}")
            if sum(candidate["candidate_id"] in label for label in labels) != 1:
                raise RuntimeError(f"F02 candidate legend multiplicity mismatch: {key}")
            if any(np.any(np.diff(line.get_xdata()) != 1) for line in lines):
                raise RuntimeError(f"F02 line connects ineligible calendar periods: {key}")
    finally:
        plt.close(figure)


def validate(mode: str) -> dict:
    if mode not in ("staged", "final"):
        raise ValueError(mode)
    validate_gap_color_fixture()
    base = ROOT / "staging" if mode == "staged" else ROOT / "products"
    derived = (base / "products" / "ppe1_derived" / "release_0001") if mode == "staged" else (base / "ppe1_derived" / "release_0001")
    exports = (base / "parameter_exports") if mode == "staged" else (base / "parameter_exports")
    manifest = read(derived / "manifest.json")
    plotting = read(derived / "plotting_manifest.json")
    figures = plotting["figures"]
    if manifest["sites"] != ["ABBY", "JERC"] or set(figures) != {f"F{i:02d}" for i in range(1, 12)}:
        raise RuntimeError("derived site/figure framework mismatch")
    if manifest["new_surrogate_evaluations"] != 0 or manifest["new_proposals"] != 0:
        raise RuntimeError("scientific-work cap violated")
    if sha256(derived / "plotting_manifest.json") != manifest["plotting_manifest_sha256"]:
        raise RuntimeError("plotting manifest hash mismatch")
    if sha256(derived / "summary.md") != manifest["summary_sha256"]:
        raise RuntimeError("derived scientific summary hash mismatch")
    sources = plotting["data_sources_by_figure_group"]
    if set(sources) != set(figures):
        raise RuntimeError("figure/data source groups differ")
    source_count = 0
    for group, rows in sources.items():
        if not rows:
            raise RuntimeError(f"figure {group} has no machine-readable source")
        for row in rows:
            path = Path(row["path"])
            if not path.is_file() or sha256(path) != row["sha256"]:
                raise RuntimeError(f"figure source changed: {group}/{path}")
            source_count += 1
    expected_historical = {
        "figure_correction": "f588784207defaf7e8c207caef8b8015c89d22b16e1a8a5de0e0b60b787435b9"}
    for name, expected in expected_historical.items():
        if plotting["verified_historical_manifests"].get(name) != expected:
            raise RuntimeError(f"historical manifest mismatch: {name}")
    count = 0
    for rows in figures.values():
        for row in rows:
            for extension in ("png", "svg"):
                path = derived / "figures" / row[extension]
                if sha256(path) != row[f"{extension}_sha256"]:
                    raise RuntimeError(f"figure hash mismatch: {path}")
            count += 1
    if count != manifest["figure_count"]:
        raise RuntimeError("derived figure count mismatch")
    mapping = parameter_mapping(MAPPING)
    exports_manifest = read(exports / "manifest.json")
    if set(exports_manifest["sites"]) != set(IDS):
        raise RuntimeError("parameter export site scope mismatch")
    site_results = {}
    for site, ids in IDS.items():
        candidate_path = OLD / "products" / site / "candidate_inventory.json"
        if sha256(candidate_path) != INVENTORY_HASH[site]:
            raise RuntimeError("historical candidate inventory drift")
        candidates = {row["candidate_id"]: row for row in read(candidate_path)["candidates"]}
        vectors = np.asarray([candidates[identifier]["physical"] for identifier in ids], dtype=np.float64)
        site_export = exports / site
        text = (site_export / "selected_parameters.txt").read_text(encoding="ascii")
        if any(line.startswith("#") or "," in line or len(line.split()) != 18
               for line in text.splitlines()) or len(text.splitlines()) != 3:
            raise RuntimeError(f"OLMT table format mismatch: {site}")
        if not np.array_equal(np.loadtxt(site_export / "selected_parameters.txt"), vectors):
            raise RuntimeError(f"OLMT table value/order mismatch: {site}")
        site_manifest = read(site_export / "export_manifest.json")
        if [row["candidate_id"] for row in site_manifest["row_mapping"]] != ids:
            raise RuntimeError(f"export row provenance mismatch: {site}")
        if site_manifest["parameter_order"] != list(PARAMETER_NAMES):
            raise RuntimeError(f"export parameter order mismatch: {site}")
        template = CONTROL / site / "clm_params_c211124.nc"
        if sha256(template) != CONTROL_HASH:
            raise RuntimeError(f"control template changed: {site}")
        with nc.Dataset(template, "r") as original, nc.Dataset(site_export / "clm_params_opt.nc", "r") as optimized:
            if set(original.variables) != set(optimized.variables) or set(original.dimensions) != set(optimized.dimensions):
                raise RuntimeError(f"NetCDF structure mismatch: {site}")
            for index, (name, pft) in enumerate(mapping):
                location = target_index(original.variables[name], pft, name)
                value = raw(optimized.variables[name])[location]
                expected = np.asarray(vectors[0, index], dtype=original.variables[name].dtype).item()
                if value != expected:
                    raise RuntimeError(f"NetCDF independent round-trip mismatch: {site}/{name}")
            for name in original.variables:
                before = raw(original.variables[name])
                after = raw(optimized.variables[name])
                if name in PARAMETER_NAMES:
                    index = PARAMETER_NAMES.index(name)
                    before[target_index(original.variables[name], mapping[index][1], name)] = after[
                        target_index(original.variables[name], mapping[index][1], name)]
                if before.tobytes() != after.tobytes():
                    raise RuntimeError(f"unrelated NetCDF value changed: {site}/{name}")
        site_report = read(derived / site / "site_report.json")
        if site_report["balanced_winner"] != ids[0] or site_report["balanced_winner_physical"] != vectors[0].tolist():
            raise RuntimeError(f"derived selected candidate changed: {site}")
        data = np.load(derived / site / "F02_plotting_data.npz", allow_pickle=False)
        for variable in ("gpp", "sr"):
            days = data[f"{variable}_days"]
            if len(days) != len(data[f"{variable}_observed"]) or not np.all(np.diff(days) > 0):
                raise RuntimeError(f"F02 eligible date/data mismatch: {site}/{variable}")
            if not np.any(np.diff(days) > 1):
                raise RuntimeError(f"F02 gap fixture absent from actual site data: {site}/{variable}")
        site_results[site] = {"candidate_count": site_report["candidate_count"],
                              "balanced_winner": ids[0], "text_rows": 3, "netcdf_round_trip": "pass",
                              "unrelated_values": "unchanged", "template_sha256": CONTROL_HASH}
    return {"result": "pass", "mode": mode, "figure_pairs": count,
            "gap_color_fixture": "pass",
            "figure_data_sources_verified": source_count,
            "sites": site_results, "new_surrogate_evaluations": 0,
            "new_proposals": 0}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("staged", "final"), required=True)
    arguments = parser.parse_args()
    report = validate(arguments.mode)
    destination = ROOT / "validation" / f"{arguments.mode}_integrity.json"
    destination.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(f"ITER013_{arguments.mode.upper()}_INTEGRITY_PASS figures={report['figure_pairs']}", flush=True)


if __name__ == "__main__":
    main()
