"""Rebind the exact Iter023 member assignments to the validated EFC split."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

NATIVE = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter023_ppe2_four_site_full_chain_robustness/manifests/repeated_split_manifest.json")
NATIVE_SHA256 = "592c9efa5e95a9365141637487cfcb8979dfeab2f088c03a6a58884b5741af48"
EFC_SPLIT = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe2_vertc_efc_l3s3/surrogate_input_data/splits/member_split.json")


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def generate(split_path: Path = EFC_SPLIT) -> dict:
    assert sha(NATIVE) == NATIVE_SHA256, "Iter023 assignment identity changed"
    original = json.loads(NATIVE.read_text())
    split = json.loads(split_path.read_text())
    dev = set(split["development_member_ids_ranked"])
    fixed = set(split["fixed_test_member_ids_ranked"])
    assert len(original["splits"]) == 20 and len(dev) == 819 and len(fixed) == 205
    for i, row in enumerate(original["splits"]):
        train, valid = row["train_member_ids"], row["validation_member_ids"]
        assert row["split_id"] == i and len(train) == 655 and len(valid) == 164
        assert set(train + valid) == dev and not set(train + valid).intersection(fixed)
    return {**original, "schema": "three-stage-iter025-efc-rebound-splits-v1",
            "dataset_id": "NEON_ppe2_vertc_efc_l3s3",
            "native_iter023_assignment_sha256": NATIVE_SHA256,
            "source_global_split_sha256": sha(split_path)}


def write_manifest(path: Path, split_path: Path = EFC_SPLIT) -> str:
    text = json.dumps(generate(split_path), indent=2, sort_keys=True) + "\n"
    if path.exists():
        assert path.read_text() == text, "existing EFC manifest changed"
    else:
        path.write_text(text)
    return sha(path)
