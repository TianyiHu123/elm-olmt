"""Reviewed, text-only WU3 completion from frozen Iter010 diagnostics."""

import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess


ROOT = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter010_topology_equifinality")
ORIGINAL_SUMMARY = "c17d7fd3dd10ece06257307a8b8040eb135b5aed93fb94ebbd63a79401594a5f"
ORIGINAL_GATE = "26b32b3a4b3c825f10bede75e0bfbddc05d3b2e4360f8a096b3a8f39027398de"
SOURCE_SHA = "8dd4e5e5cc461a52eb3a40177157e4658a2b9f8b55f69345b107b88678e695d0"
PACKAGE_SHA = "b1117fed3222314b83360195b8fe96da8a9422b9c3cfa78d0ba1ccaa2d1447ea"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def winner_margin(values):
    ranked = sorted(enumerate(values), key=lambda entry: entry[1], reverse=True)
    return ranked[0][0], ranked[0][1] - ranked[1][1]


def main():
    require(os.environ.get("SLURM_JOB_ID") and os.environ.get("SLURM_JOB_NODELIST"), "Slurm compute node required")
    require(os.environ.get("ITER010_ATTEMPT") == "3" and Path.cwd().resolve() == ROOT, "approved attempt/root")
    summary = ROOT / "summary.md"
    gate = ROOT / "validation/synthesis_pass.json"
    manifest = ROOT / "validation/synthesis_outputs.sha256"
    require(sha(summary) == ORIGINAL_SUMMARY and sha(gate) == ORIGINAL_GATE, "frozen attempt-2 identities")
    previous_gate = json.loads(gate.read_text())
    require(previous_gate["outcome"] == "pass" and previous_gate["attempt"] == 2, "attempt-2 gate")
    require(previous_gate["source_manifest_sha256"] == SOURCE_SHA and previous_gate["package_manifest_sha256"] == PACKAGE_SHA, "frozen source/package")
    for name, expected in (("source", SOURCE_SHA), ("package", PACKAGE_SHA)):
        path = ROOT / f"submitted/{name}.sha256"
        require(sha(path) == expected, f"{name} manifest identity")
        subprocess.run(["sha256sum", "-c", str(path)], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    for key in ("preflight", "topology_ABBY", "topology_JERC", "predict_ABBY", "predict_JERC", "synthesis"):
        subprocess.run(["sha256sum", "-c", str(ROOT / f"validation/{key}_outputs.sha256")],
                       cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    require(sha(ROOT / "failed_attempts/synthesis/attempt_001/summary.md") ==
            "ddf6fa8d3eb12e310dd5ac6bcc117756fcfcd0eb807e9d1ee93ef4bc8164b19a", "attempt-1 preserved")

    evidence = {}
    for site in ("ABBY", "JERC"):
        top = json.loads((ROOT / f"diagnostics/{site}/topology.json").read_text())
        prediction = json.loads((ROOT / f"diagnostics/{site}/predictions.json").read_text())
        weights = {}
        for weight in (1, 2, 4, 8):
            weights[weight] = winner_margin([row["rescored"] for row in top["offline_weight_sensitivity"][str(weight)]])
        flux = winner_margin([row["rescored"] for row in top["descriptive_flux_per_observation"]])
        evidence[site] = (weights, flux, prediction)
    aw, af, ap = evidence["ABBY"]
    jw, jf, jp = evidence["JERC"]
    require([aw[w][0] for w in (1, 2, 4, 8)] == [0, 0, 0, 2] and af[0] == 0, "ABBY winners")
    require([jw[w][0] for w in (1, 2, 4, 8)] == [1, 1, 1, 1] and jf[0] == 0, "JERC winners")
    require(math.isclose(aw[8][1], 10.8326877, abs_tol=.001) and math.isclose(jf[1], 2.4531708, abs_tol=.001), "score margins")
    am = {row["region"]: row for row in ap["states"] if row["role"] == "maximum_physical_posterior"}
    jm = {row["region"]: row for row in jp["states"] if row["role"] == "maximum_physical_posterior"}
    ab = min((row for row in ap["states"] if row["role"] == "best_balance"), key=lambda row: row["mahalanobis_q"])
    jb = min((row for row in jp["states"] if row["role"] == "best_balance"), key=lambda row: row["mahalanobis_q"])
    require(ab["sr_standardized_rmse"] > am[0]["sr_standardized_rmse"] and
            jb["sr_standardized_rmse"] > jm[1]["sr_standardized_rmse"], "balance trade-off")
    require([ap["states"][0][f"gpp_residual_lag{lag}"]["pairs"] for lag in (1, 7)] == [161, 115], "ABBY GPP dates")
    require([ap["states"][0][f"sr_residual_lag{lag}"]["pairs"] for lag in (1, 7)] == [1070, 1064], "ABBY SR dates")
    require([jp["states"][0][f"gpp_residual_lag{lag}"]["pairs"] for lag in (1, 7)] == [277, 185], "JERC GPP dates")
    require([jp["states"][0][f"sr_residual_lag{lag}"]["pairs"] for lag in (1, 7)] == [1970, 1950], "JERC SR dates")

    insertion = [
        "### Offline likelihood sensitivity and four-observable balance",
        "",
        "The unchanged baseline is weight 1: `log_prior + LL_GPP + LL_SR + LL_CN`. We rescored only explored retained states at relative C/N weights 2, 4 and 8. The separate flux-per-observation diagnostic is `log_prior + LL_GPP/n_GPP + LL_SR/n_SR + LL_CN`; it is descriptive group normalization, not a sampled or estimated alternative posterior. Each entry below is the winning candidate region and its best-state score margin above the next region (log-score units within that column).",
        "",
        "| Site | Baseline C/N ×1 | C/N ×2 | C/N ×4 | C/N ×8 | Flux per observation |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for site, (weights, flux, _) in evidence.items():
        cells = [f"R{weights[w][0]} (+{weights[w][1]:.3f})" for w in (1, 2, 4, 8)]
        cells.append(f"R{flux[0]} (+{flux[1]:.3f})")
        insertion.append("| " + site + " | " + " | ".join(cells) + " |")
    insertion.extend([
        "",
        "Thus ABBY's explored-region preference changes from region 0 to 2 at C/N ×8; JERC's changes from region 1 at all tested C/N weights to region 0 under flux-per-observation normalization. These are finite-state sensitivity results; neither establishes a preferred likelihood design or posterior mode probability.",
        "",
        f"Selected balance states improve GPP and joint C/N fit relative to the named high-score state but worsen SR: ABBY GPP standardized RMSE {ab['gpp_standardized_rmse']:.3f}, C/N Q {ab['mahalanobis_q']:.3f}, SR standardized RMSE {ab['sr_standardized_rmse']:.3f} versus region-0 SR {am[0]['sr_standardized_rmse']:.3f}; JERC GPP {jb['gpp_standardized_rmse']:.3f}, C/N Q {jb['mahalanobis_q']:.3f}, SR {jb['sr_standardized_rmse']:.3f} versus region-1 SR {jm[1]['sr_standardized_rmse']:.3f}. Relative to those named high-score states, neither selected balance state improves GPP, SR and joint C/N together because SR worsens. Individual C and N predictions and their common/contrast penalties remain in the state table; the retained-state search is descriptive.",
        "",
        "Residual correlation respects missing dates: ABBY has lag-1 GPP/SR 161/1070 and lag-7 115/1064 eligible date pairs; JERC has lag-1 277/1970 and lag-7 185/1950. These are fewer than the corresponding observation counts when dates are absent.",
        "",
    ])
    body = summary.read_text()
    marker = "### Earlier coupling evidence and recommendation"
    require(body.count(marker) == 1 and "### Offline likelihood sensitivity and four-observable balance" not in body, "unique insertion point")
    revised = body.replace(marker, "\n".join(insertion) + "\n" + marker, 1)
    archive = ROOT / "failed_attempts/synthesis/attempt_002"
    require(not archive.exists(), "attempt-2 archive already exists")
    archive.mkdir(parents=True)
    for path in (summary, manifest, gate):
        shutil.copy2(path, archive / path.name)
    require(sha(archive / "summary.md") == ORIGINAL_SUMMARY, "attempt-2 archive")
    temporary = ROOT / "summary.md.attempt_003.tmp"
    temporary.write_text(revised)
    os.replace(temporary, summary)
    output_sha = sha(summary)
    manifest.write_text(f"{output_sha}  {summary}\n")
    subprocess.run(["sha256sum", "-c", str(manifest)], cwd=ROOT, check=True)
    new_gate = dict(previous_gate)
    new_gate.update(attempt=3, job_id=os.environ["SLURM_JOB_ID"], output_manifest_sha256=sha(manifest),
                    correction="reviewed text-only WU3 sensitivity and balance completion; prior outputs preserved in failed_attempts/synthesis/attempt_001 and attempt_002")
    gate_temp = ROOT / "validation/synthesis_pass.json.attempt_003.tmp"
    gate_temp.write_text(json.dumps(new_gate, indent=2, sort_keys=True) + "\n")
    os.replace(gate_temp, gate)
    print(f"ITER010_WU3_CORRECTION_PASS job={os.environ['SLURM_JOB_ID']} summary_sha256={output_sha}", flush=True)


if __name__ == "__main__":
    main()
