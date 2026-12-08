"""Reproducible F01–F11 calibration figures from machine-readable products."""
from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
from sklearn.decomposition import PCA


plt.rcParams.update({"font.size": 10, "axes.spines.top": False,
                     "axes.spines.right": False, "savefig.facecolor": "white"})


def _save(fig: Any, path: Path, *, fixture: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if fixture:
        fig.text(.5, .005, "Integration validation fixture — no production calibration claim",
                 ha="center", va="bottom", fontsize=8, color="#7a3030")
    fig.savefig(path.with_suffix(".png"), dpi=300, bbox_inches="tight")
    fig.savefig(path.with_suffix(".svg"), bbox_inches="tight")
    plt.close(fig)


def contiguous_slices(days: np.ndarray) -> list[slice]:
    """Return maximal runs of adjacent eligible calendar days."""
    values = np.asarray(days, dtype=np.int64)
    if values.ndim != 1 or (values.size and np.any(np.diff(values) <= 0)):
        raise ValueError("eligible calendar days must be strictly increasing")
    if not values.size:
        return []
    starts = np.r_[0, np.flatnonzero(np.diff(values) != 1) + 1]
    ends = np.r_[starts[1:], values.size]
    return [slice(int(a), int(b)) for a, b in zip(starts, ends)]


def plot_gap_safe_flux(axis: Any, *, days: np.ndarray, observed: np.ndarray,
                       sigma: np.ndarray, quantiles: np.ndarray,
                       candidates: list[dict[str, Any]], shown: list[int],
                       predictions: np.ndarray, winner: int,
                       envelope_label: str) -> None:
    """Render each candidate with one color across all eligible calendar runs."""
    palette = plt.get_cmap("tab10")
    for segment_number, segment in enumerate(contiguous_slices(days)):
        first = segment_number == 0
        isolated = segment.stop - segment.start == 1
        if isolated:
            axis.vlines(days[segment], quantiles[0][segment], quantiles[2][segment],
                        color="silver", lw=5, alpha=.55,
                        label=envelope_label if first else None)
            axis.errorbar(days[segment], observed[segment], yerr=sigma[segment],
                          fmt="o", markersize=2.5, color="black", capsize=2,
                          label="eligible observation ±1 sigma" if first else None)
        else:
            axis.fill_between(days[segment], quantiles[0][segment], quantiles[2][segment],
                              color="silver", alpha=.55,
                              label=envelope_label if first else None)
            axis.fill_between(days[segment], observed[segment]-sigma[segment],
                              observed[segment]+sigma[segment], color="black", alpha=.12,
                              label="observation ±1 sigma" if first else None)
            axis.plot(days[segment], observed[segment], color="black", lw=.8, alpha=.7,
                      label="eligible observation" if first else None)
        for color_index, index in enumerate(shown):
            candidate_id = candidates[index]["candidate_id"]
            axis.plot(days[segment], predictions[index, segment], lw=.8,
                      marker="o" if isolated else None, markersize=3,
                      color=palette(color_index % 10), gid=f"candidate:{candidate_id}",
                      label=(f"{candidate_id} "
                             f"({'balanced' if index == winner else 'medoid'})") if first else None)


def _family_colors(families: dict[str, Any], count: int) -> tuple[np.ndarray, list[str]]:
    values = families["assignment"]
    palette = plt.get_cmap("tab10")
    colors = np.empty((count, 4), dtype=float)
    labels = []
    for index, family in enumerate(values):
        colors[index] = palette(int(family) % 10) if family is not None else (.5, .5, .5, .5)
        labels.append(f"family {family}" if family is not None else "unassigned")
    return colors, labels


def _family_legend(axis: Any, families: dict[str, Any]) -> None:
    palette = plt.get_cmap("tab10")
    handles = [Line2D([], [], marker="o", linestyle="", markersize=5,
                      color=palette(int(row["family"]) % 10),
                      label=f"family {row['family']}") for row in families["families"]]
    if any(value is None for value in families["assignment"]):
        handles.append(Line2D([], [], marker="o", linestyle="", markersize=5,
                              color="gray", label="unassigned"))
    if handles:
        axis.legend(handles=handles, fontsize=7, loc="best")


def figure_framework(output: Path, *, sobol_count: int, population_count: int,
                     release_label: str, fixture: bool = False) -> None:
    fig, ax = plt.subplots(figsize=(12, 3.5))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 3)
    ax.axis("off")
    boxes = [
        (0.1, f"Fresh {release_label} Sobol\n{sobol_count:,}/site"),
        (2.1, "Cached coupled\nsurrogate predictions"),
        (4.1, "Estimate fixed AR(1)\nand freeze L1/W8"),
        (6.1, f"{population_count} M3\npopulations/target"),
        (8.1, "Balanced candidates\nand scientific figures"),
    ]
    for x, label in boxes:
        ax.text(x+0.8, 1.5, label, ha="center", va="center",
                bbox={"boxstyle": "round,pad=.5", "facecolor": "#e5f1f6", "edgecolor": "#22577a"})
    for x in (1.8, 3.8, 5.8, 7.8):
        ax.annotate("", xy=(x+.3, 1.5), xytext=(x, 1.5),
                    arrowprops={"arrowstyle": "->", "lw": 2, "color": "#22577a"})
    ax.text(5, .3, "Each site has its own immutable targets, chains and candidate set; L0 is the recorded fallback.",
            ha="center", fontsize=9)
    _save(fig, output / "F01_framework", fixture=fixture)


def plot_site(*, site: str, output: Path, posterior: Any,
              candidates: list[dict[str, Any]], origins: dict[str, Any],
              predictions: dict[str, np.ndarray], metrics: dict[str, np.ndarray],
              families: dict[str, Any], selection: dict[str, Any],
              ranges: dict[str, Any], envelope: dict[str, Any],
              route: dict[str, Any], sobol: dict[str, np.ndarray],
              fixture: bool = False) -> None:
    """Render F02/F03/F04/F05/F08/F09/F10 per site."""
    count = len(candidates)
    colors, _ = _family_colors(families, count)
    ids = {candidate["candidate_id"]: index for index, candidate in enumerate(candidates)}
    winner = ids[selection["site_balanced_winner"]]
    family_medoids = [ids[row["medoid_candidate_id"]] for row in families["families"]]
    shown = list(dict.fromkeys([winner] + family_medoids))[:4]
    # F02: observations, development PPE envelope, selected flux and stocks.
    fig, axes = plt.subplots(3, 1, figsize=(12, 10), constrained_layout=True)
    for axis, variable, unit in zip(axes[:2], ("gpp", "sr"),
                                     ("gC m$^{-2}$ day$^{-1}$", "gC m$^{-2}$ day$^{-1}$")):
        operator = getattr(posterior, f"{variable}_operator")
        days = getattr(posterior, f"{variable}_calendar_days")
        quantiles = envelope["quantiles"][variable]
        if len(days) != operator.count or predictions[variable].shape[1] != operator.count:
            raise ValueError("F02 date, observation and prediction eligibility mismatch")
        sigma = np.asarray(operator.observation_sigma, dtype=float)
        if sigma.shape != (operator.count,):
            raise ValueError("F02 observation uncertainty shape mismatch")
        plot_gap_safe_flux(axis, days=np.asarray(days), observed=operator.observed,
                           sigma=sigma, quantiles=quantiles, candidates=candidates,
                           shown=shown, predictions=predictions[variable], winner=winner,
                           envelope_label=envelope["label"])
        axis.set(ylabel=f"{variable.upper()} ({unit})",
                 xlabel="No-leap calendar day since 2018-01-01")
        axis.legend(fontsize=7, ncol=2)
    soil = posterior.observations.soil_cn
    stock = predictions["stocks_depth"]
    x = np.arange(2)
    axes[2].bar(x-.25, soil.observed_stocks, .2, color="black", label="observed")
    palette = plt.get_cmap("tab10")
    for number, index in enumerate(shown):
        axes[2].bar(x-.05+number*.17, stock[index], .16,
                    color=palette(number % 10), label=candidates[index]["candidate_id"])
    axes[2].set(xticks=x, xticklabels=["C (gC m$^{-2}$)", "N (gN m$^{-2}$)"],
                ylabel="Depth-adjusted stock", yscale="log")
    axes[2].legend(fontsize=7, ncol=3)
    fig.suptitle(f"F02 {site}: observation-aligned predictions; lines break at missing days", fontsize=13)
    _save(fig, output / f"F02_{site}_predictions", fixture=fixture)
    # F03: four-error trade-offs and Pareto.
    err = metrics["errors"]
    pareto = np.asarray(selection["site_pareto_mask"], dtype=bool)
    fig, axes = plt.subplots(2, 2, figsize=(10, 9), constrained_layout=True)
    panels = [(0, 1, "GPP standardized RMS", "SR standardized RMS"),
              (0, 2, "GPP standardized RMS", "C standardized log ratio"),
              (1, 3, "SR standardized RMS", "N standardized log ratio"),
              (2, 3, "C standardized log ratio", "N standardized log ratio")]
    for axis, (xcol, ycol, xlabel, ylabel) in zip(axes.ravel(), panels):
        axis.scatter(err[:, xcol], err[:, ycol], c=colors, s=8, alpha=.55, label="explored")
        axis.scatter(err[pareto, xcol], err[pareto, ycol], facecolors="none",
                     edgecolors="black", s=14, lw=.4, label="site Pareto")
        axis.scatter(err[winner, xcol], err[winner, ycol], marker="*", color="red",
                     s=90, label="site balance winner")
        axis.set(xlabel=xlabel, ylabel=ylabel)
        axis.legend(fontsize=7)
    fig.suptitle(f"F03 {site}: common four-error trade-offs", fontsize=13)
    _save(fig, output / f"F03_{site}_tradeoffs", fixture=fixture)
    # F04: PCA, family diagnostic and target composition.
    unit = np.asarray([row["unit"] for row in candidates], dtype=float)
    pca = PCA(n_components=2).fit_transform(unit)
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.5), constrained_layout=True)
    axes[0].scatter(pca[:, 0], pca[:, 1], c=colors, s=7, alpha=.65)
    axes[0].set(xlabel="PCA 1 (prior-unit coordinates)", ylabel="PCA 2", title="Descriptive families")
    _family_legend(axes[0], families)
    diag = families["diagnostics"]
    axes[1].plot([row["k"] for row in diag if "silhouette" in row],
                 [row["silhouette"] for row in diag if "silhouette" in row], marker="o")
    axes[1].axhline(.25, color="red", linestyle="--", label="eligibility threshold")
    axes[1].set(xlabel="Family count K", ylabel="Silhouette score", title="Clustering diagnostics")
    axes[1].legend(fontsize=7)
    target_counts = {}
    for origin in origins["origins"]:
        target_counts[origin["target_id"]] = target_counts.get(origin["target_id"], 0) + 1
    axes[2].bar(list(target_counts), list(target_counts.values()))
    axes[2].set(xlabel="Originating target", ylabel="Candidate origin rows",
                title="Run-balanced target composition")
    fig.suptitle(f"F04 {site}: parameter-space structure", fontsize=13)
    _save(fig, output / f"F04_{site}_families", fixture=fixture)
    # F05: all 18 prior-unit fingerprints.
    fig, axis = plt.subplots(figsize=(13, 6), constrained_layout=True)
    for family in families["families"]:
        mask = np.asarray(families["assignment"], dtype=object) == family["family"]
        if np.any(mask):
            axis.plot(range(18), np.median(unit[mask], axis=0), marker="o", ms=3,
                      label=f"family {family['family']} median")
    selected_unit = unit[shown]
    for index, row in zip(shown, selected_unit):
        axis.plot(range(18), row, alpha=.35, lw=.8, label=f"{candidates[index]['candidate_id']} actual")
    axis.set(xticks=range(18), xticklabels=ranges["parameter_names"],
             ylim=(0, 1), xlabel="Physical parameter", ylabel="Prior-unit coordinate")
    axis.tick_params(axis="x", rotation=65)
    axis.legend(fontsize=7, ncol=2)
    fig.suptitle(f"F05 {site}: family fingerprints and actual representatives")
    _save(fig, output / f"F05_{site}_fingerprints", fixture=fixture)
    # F08: named compensation groups, rates on physical log axes.
    names = ranges["parameter_names"]
    physical = np.asarray([row["physical"] for row in candidates], dtype=float)
    prior = np.asarray(sobol["physical"], dtype=float)
    index = {name: position for position, name in enumerate(names)}
    groups = [[("k_s3", "k_s4")],
              [("k_s1", "rf_s1s2"), ("k_s2", "rf_s2s3"), ("k_s3", "rf_s3s4")],
              [("k_frag", "k_l1"), ("k_frag", "k_l2"), ("k_frag", "k_l3")]]
    group_four_parameters = ("k_l1", "k_l2", "k_l3", "k_s1", "k_s2", "k_s3",
                             "k_s4", "k_frag", "rf_s1s2", "rf_s2s3", "rf_s3s4")
    groups.extend([[(trait, other) for other in group_four_parameters]
                   for trait in ("act25", "leaf_long", "leafcn", "frootcn")])
    for group_number, pairs in enumerate(groups, start=1):
        columns = min(4, len(pairs))
        rows = math.ceil(len(pairs) / columns)
        fig, axes = plt.subplots(rows, columns, figsize=(4.1*columns, 3.5*rows),
                                 constrained_layout=True)
        axes = np.atleast_1d(axes).ravel()
        for axis, (first, second) in zip(axes, pairs):
            i, j = index[first], index[second]
            axis.scatter(prior[:, i], prior[:, j], color="silver", s=4, alpha=.2,
                         label="Sobol reference")
            axis.scatter(physical[:, i], physical[:, j], c=colors, s=6, alpha=.5,
                         label="explored candidates")
            if first.startswith("k_"):
                axis.set_xscale("log")
            if second.startswith("k_"):
                axis.set_yscale("log")
            axis.set(xlabel=f"{first} (physical)", ylabel=f"{second} (physical)")
        for axis in axes[len(pairs):]:
            axis.axis("off")
        _family_legend(axes[0], families)
        label = group_number if group_number <= 3 else f"4, {pairs[0][0]}"
        fig.suptitle(f"F08 {site}: compensation group {label} (descriptive)")
        _save(fig, output / f"F08_{site}_group_{group_number}", fixture=fixture)
    # F09: joint stocks, ratio and covariance decomposition.
    stock = predictions["stocks_depth"]
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.5), constrained_layout=True)
    axes[0].scatter(stock[:, 0], stock[:, 1], c=colors, s=7, alpha=.6)
    axes[0].scatter([soil.observed_stocks[0]], [soil.observed_stocks[1]], marker="*",
                    s=110, color="red", label="observed")
    axes[0].set(xscale="log", yscale="log", xlabel="Predicted depth C (gC m$^{-2}$)",
                ylabel="Predicted depth N (gN m$^{-2}$)")
    axes[0].legend(fontsize=8)
    axes[1].scatter(metrics["common_log_magnitude_error"], metrics["log_cn_ratio_error"],
                    c=colors, s=7, alpha=.6)
    axes[1].axhline(0, color="black", lw=.6)
    axes[1].axvline(0, color="black", lw=.6)
    axes[1].set(xlabel="Common log-stock magnitude error", ylabel="Log C:N ratio error")
    axes[2].scatter(metrics["mahalanobis_common"],
                    metrics["mahalanobis_conditional_contrast"], c=colors, s=7, alpha=.6)
    axes[2].set(xlabel="Common-mode Mahalanobis contribution",
                ylabel="Conditional contrast contribution")
    fig.suptitle(f"F09 {site}: C/N stoichiometry; observed C:N={float(metrics['observed_cn_ratio']):.2f}")
    _save(fig, output / f"F09_{site}_stoichiometry", fixture=fixture)
    # F10: estimation and assessment residual-dependence diagnostics.
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.5), constrained_layout=True)
    for axis, variable in zip(axes, ("gpp", "sr")):
        diagnostic = route["flux_diagnostics"][variable]
        early = [row["lag1"] for row in diagnostic["state_estimates"]]
        late = [row["lag1"] for row in diagnostic["assessment"]]
        frozen_harmonic_assessment = (
            diagnostic.get("diagnostic_processing") == "same_estimation_harmonic_v1"
            or (bool(diagnostic["assessment"])
                and all("detrended_residual_lag1" in row
                        and row["detrended_residual_lag1"] == row.get("lag1")
                        for row in diagnostic["assessment"])))
        assessment_label = ("assessment detrended with frozen estimation harmonic"
                            if frozen_harmonic_assessment
                            else "assessment raw (historical)")
        for position, values, label in ((0, early, "estimation detrended"),
                                        (1, late, assessment_label)):
            valid = [value for value in values if value is not None]
            axis.scatter(np.full(len(valid), position), valid, alpha=.6, label=label)
        axis.axhline(.20, color="red", linestyle="--", label="qualification threshold")
        if diagnostic.get("qualified") and diagnostic.get("median_estimation_rho") is not None:
            axis.axhline(diagnostic["median_estimation_rho"], color="#156082", linestyle=":",
                         label="frozen likelihood rho")
        axis.set(xticks=[0, 1], xticklabels=["first 2/3", "last 1/3"],
                 ylabel="Actual adjacent-day Pearson lag-one", title=variable.upper())
        axis.legend(fontsize=7)
    fig.suptitle(f"F10 {site}: fixed AR(1) estimation and temporal assessment")
    _save(fig, output / f"F10_{site}_temporal", fixture=fixture)


def plot_cross_site(*, output: Path, sites: list[str],
                    site_products: dict[str, dict[str, Any]],
                    transfer: list[dict[str, Any]],
                    performance: dict[str, dict[str, Any]],
                    sobol_count: int = 2048, population_count: int = 6,
                    release_label: str = "PPE1", fixture: bool = False) -> None:
    """Render F01/F06/F07/F11 after both site products are complete."""
    figure_framework(output, sobol_count=sobol_count,
                     population_count=population_count, release_label=release_label,
                     fixture=fixture)
    # F06: prior/explored/selected range restriction across sites.
    fig, axes = plt.subplots(len(sites), 1, figsize=(13, 4*len(sites)), constrained_layout=True)
    axes = np.atleast_1d(axes)
    for axis, site in zip(axes, sites):
        ranges = site_products[site]["ranges"]
        names = ranges["parameter_names"]
        for label, color, offset in (("sobol", "gray", -.24),
                                     ("explored", "#247ba0", -.08),
                                     ("best_20_percent", "#44a05b", .08)):
            data = ranges["prior_unit"][label]
            axis.vlines(np.arange(18) + offset, data["q25"], data["q75"],
                        color=color, alpha=.8, lw=3,
                        label=f"{label} IQR")
        selected = ranges["prior_unit"]["selected"]
        if ranges["counts"]["selected"] == 1:
            axis.scatter(np.arange(18) + .24, selected["median"],
                         color="#d43d39", marker="D", s=20, zorder=4,
                         label="selected singleton (no IQR)")
        else:
            axis.vlines(np.arange(18) + .24, selected["q25"], selected["q75"],
                        color="#d43d39", lw=3, label="selected IQR")
        axis.set(xticks=range(18), xticklabels=names, ylim=(0, 1),
                 ylabel=f"{site} prior-unit coordinate")
        axis.tick_params(axis="x", rotation=65)
        axis.legend(fontsize=8, ncol=3)
    fig.suptitle("F06: Sobol, explored, best-20%-balance ranges and selected vectors")
    _save(fig, output / "F06_parameter_ranges", fixture=fixture)
    # F07: cross-site receiving errors beside local balance reference.
    fig, axes = plt.subplots(1, len(sites), figsize=(6*len(sites), 4.5), constrained_layout=True)
    axes = np.atleast_1d(axes)
    all_errors = [np.asarray(site_products[site]["local_reference_errors"], dtype=float)
                  for site in sites]
    all_errors.extend(np.asarray(row["errors"], dtype=float) for row in transfer)
    common_max = max(float(np.max(values)) for values in all_errors)
    if not np.isfinite(common_max) or common_max <= 0:
        raise ValueError("F07 requires finite positive common-error scale")
    image = None
    for axis, receiving in zip(axes, sites):
        rows = [row for row in transfer if row["receiving_site"] == receiving]
        local = site_products[receiving]["local_reference_errors"]
        if not rows:
            axis.text(.5, .5, "No supported cross-site evaluation", ha="center", va="center",
                      transform=axis.transAxes)
            axis.set_axis_off()
            continue
        labels = ["local balance"] + [row["source_candidate_id"] for row in rows]
        matrix = np.asarray([local] + [row["errors"] for row in rows], dtype=float)
        image = axis.imshow(matrix, aspect="auto", cmap="viridis",
                            vmin=0.0, vmax=common_max)
        axis.set(xticks=range(4), xticklabels=["GPP", "SR", "C", "N"],
                 yticks=range(len(labels)), yticklabels=labels,
                 title=f"Receiving site {receiving}")
    if image is not None:
        fig.colorbar(image, ax=axes.tolist(), label="Common standardized error; shared 0-to-max scale")
    fig.suptitle("F07: available cross-site transfer versus local fit; shared error scale")
    _save(fig, output / "F07_transferability", fixture=fixture)
    # F11: chain movement, terminal cross-population spread and measured threading.
    fig, axes = plt.subplots(3, len(sites), figsize=(6*len(sites), 11), constrained_layout=True)
    if len(sites) == 1:
        axes = axes.reshape(3, 1)
    for column, site in enumerate(sites):
        runs = site_products[site]["runs"]
        labels = [f"{row['target_id']}/p{row['population_id']}" for row in runs]
        walkers = max((row.get("walkers", 64) for row in runs), default=64)
        axes[0, column].bar(range(len(runs)), [row["moved_walkers"] for row in runs],
                            label="moved walkers")
        axes[0, column].set(xticks=range(len(runs)), xticklabels=labels,
                            ylim=(0, walkers), ylabel=f"Moved of {walkers} walkers", title=f"{site} chain health")
        axes[0, column].tick_params(axis="x", rotation=70)
        agreement = site_products[site]["cross_population_agreement"]
        for row in agreement:
            within_target = np.asarray(row["physical_target_median_by_population"], dtype=float)
            axes[1, column].plot(row["population_ids"],
                                 within_target - np.median(within_target), marker="o",
                                 label=f"{row['target_id']} centered within target")
        axes[1, column].axhline(0, color="gray", lw=.7)
        axes[1, column].set(xlabel="Starting population", ylabel="Terminal-half target score minus own-target median",
                            title=f"{site} cross-population comparison")
        axes[1, column].legend(fontsize=7)
        timing = performance[site]
        if "median_end_to_end_seconds" in timing:
            times = timing["median_end_to_end_seconds"]
            timing_label = "Median paired eight-step sampler seconds"
        else:
            times = timing["median_warm_prediction_seconds"]
            timing_label = "Median warm 16-member prediction seconds"
        axes[2, column].bar([int(key) for key in times], list(times.values()))
        axes[2, column].set(xlabel="Numerical-library threads (4 CPUs allocated)",
                            ylabel=timing_label,
                            title=f"{site} measured threading")
    fig.suptitle("F11: movement, convergence limitations and preflight efficiency")
    _save(fig, output / "F11_chain_health_threading", fixture=fixture)
