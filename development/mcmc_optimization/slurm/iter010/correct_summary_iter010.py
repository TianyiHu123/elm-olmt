"""Reviewed, text-only correction of the blocked Iter010 synthesis interpretation."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess


ROOT = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/mcmc_optimization/iter010_topology_equifinality")
EXPECTED_ORIGINAL = "ddf6fa8d3eb12e310dd5ac6bcc117756fcfcd0eb807e9d1ee93ef4bc8164b19a"
EXPECTED_GATE = "5ed92dbeca913164596e5c2d6b953c236bb7ff7af26e3cd1c37783455921c0be"
EXPECTED_SOURCE = "8dd4e5e5cc461a52eb3a40177157e4658a2b9f8b55f69345b107b88678e695d0"
EXPECTED_PACKAGE = "b1117fed3222314b83360195b8fe96da8a9422b9c3cfa78d0ba1ccaa2d1447ea"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def replace_once(body, before, after):
    check(body.count(before) == 1, f"expected one occurrence: {before[:80]}")
    return body.replace(before, after, 1)


def main():
    check(os.environ.get("SLURM_JOB_ID") and os.environ.get("SLURM_JOB_NODELIST"), "compute-node Slurm job required")
    check(Path.cwd().resolve() == ROOT, "approved working directory")
    check(os.environ.get("ITER010_ATTEMPT") == "2", "correction attempt 2 required")
    summary = ROOT / "summary.md"
    gate = ROOT / "validation/synthesis_pass.json"
    manifest = ROOT / "validation/synthesis_outputs.sha256"
    check(digest(summary) == EXPECTED_ORIGINAL, "original summary identity")
    check(digest(gate) == EXPECTED_GATE, "original synthesis gate identity")
    original_gate = json.loads(gate.read_text())
    check(original_gate["outcome"] == "pass" and original_gate["attempt"] == 1, "original synthesis gate")
    check(original_gate["source_manifest_sha256"] == EXPECTED_SOURCE, "frozen source manifest")
    check(original_gate["package_manifest_sha256"] == EXPECTED_PACKAGE, "frozen package manifest")
    for manifest_name in ("source", "package"):
        source = ROOT / f"submitted/{manifest_name}.sha256"
        check(digest(source) == (EXPECTED_SOURCE if manifest_name == "source" else EXPECTED_PACKAGE), "submitted manifest identity")
        subprocess.run(["sha256sum", "-c", str(source)], cwd=ROOT, stdout=subprocess.DEVNULL, check=True)
    for key in ("preflight", "topology_ABBY", "topology_JERC", "predict_ABBY", "predict_JERC", "synthesis"):
        preceding = ROOT / f"validation/{key}_outputs.sha256"
        subprocess.run(["sha256sum", "-c", str(preceding)], cwd=ROOT, stdout=subprocess.DEVNULL, check=True)

    abby = json.loads((ROOT / "diagnostics/ABBY/predictions.json").read_text())
    jerc = json.loads((ROOT / "diagnostics/JERC/predictions.json").read_text())
    jtop = json.loads((ROOT / "diagnostics/JERC/topology.json").read_text())
    abby_labels = {tuple(row["regions"]): row["label"] for row in abby["pairwise"]["rows"]}
    check(abby_labels == {(0, 1): "partial", (0, 2): "partial", (1, 2): "full"}, "ABBY pair classifications")
    check(len(jerc["pairwise"]["rows"]) == 1 and jerc["pairwise"]["rows"][0]["label"] == "full", "JERC selected pair")
    check(jtop["region_run_counts"] == [2, 28] and jtop["between_within_ratio"] < 1.25, "JERC weak separation")

    body = summary.read_text()
    body = replace_once(body,
        "**Hypothesis: separated parameter families predict equivalent observables.**",
        "**Hypothesis: candidate parameter regions predict equivalent observables.**")
    body = replace_once(body,
        "3 cross-region pairs with labels ['partial', 'partial', 'full']; full-equifinality verdict **supported** (partial labels remain separate evidence).",
        "3 selected maximum-score cross-region pairs with labels ['partial', 'partial', 'full']; family-wide full-equifinality verdict **unresolved**. Pair 1/2 is fully equivalent, while high-C region 0 versus regions 1/2 is only partially equivalent because C/N predictive Mahalanobis distances are 4.188/4.591.")
    body = replace_once(body,
        "1 cross-region pairs with labels ['full']; full-equifinality verdict **supported** (partial labels remain separate evidence).",
        "1 selected maximum-score cross-region pair with label ['full']; pair-specific full equivalence is **supported**, while family-wide full-equifinality remains **unresolved**. The 2/28 descriptive split has between/within 1.011 and 758 observed transitions, so a correlated ridge remains plausible.")
    body = replace_once(body,
        "**JERC site difference:** inspect the table and pairwise distances for region separation versus correlated ridges; the ABBY SR-discrepancy mechanism is not assumed for JERC.",
        "**JERC site difference:** the equivalent maximum-score pair predicts C stocks of 12.0–12.7 thousand g/m²; other retained typical and balance states span 4.8–13.2 thousand g/m². Thus the selected-pair result does not establish equivalence across all explored states, and the weakly separated regions may trace a correlated ridge. The ABBY SR-discrepancy mechanism is not assumed for JERC.")
    check(body.count("full-equifinality verdict **supported**") == 0, "overgeneralized verdict remains")
    check(body != summary.read_text(), "no correction made")

    archived = ROOT / "failed_attempts/synthesis/attempt_001"
    check(not archived.exists(), "original archive exists")
    archived.mkdir(parents=True)
    for path in (summary, manifest, gate):
        shutil.copy2(path, archived / path.name)
    check(digest(archived / "summary.md") == EXPECTED_ORIGINAL, "original archive mismatch")
    temporary = ROOT / "summary.md.attempt_002.tmp"
    temporary.write_text(body)
    os.replace(temporary, summary)
    output_hash = digest(summary)
    manifest.write_text(f"{output_hash}  {summary}\n")
    subprocess.run(["sha256sum", "-c", str(manifest)], cwd=ROOT, check=True)
    revised_gate = dict(original_gate)
    revised_gate.update(attempt=2, job_id=os.environ["SLURM_JOB_ID"],
                        output_manifest_sha256=digest(manifest),
                        correction="reviewed text-only family-equifinality qualification; original preserved in failed_attempts/synthesis/attempt_001")
    gate_temp = ROOT / "validation/synthesis_pass.json.attempt_002.tmp"
    gate_temp.write_text(json.dumps(revised_gate, indent=2, sort_keys=True) + "\n")
    os.replace(gate_temp, gate)
    check(digest(summary) == output_hash and revised_gate["output_manifest_sha256"] == digest(manifest), "corrected gate")
    print(f"ITER010_SYNTHESIS_CORRECTION_PASS job={os.environ['SLURM_JOB_ID']} summary_sha256={output_hash}", flush=True)


if __name__ == "__main__":
    main()
