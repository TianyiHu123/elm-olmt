"""Deterministic, balanced Iter023 PPE2 development split construction."""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

REPO = Path("/xdisk/chopinsong/tianyihu/elm-olmt")
SOURCE = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/NEON_ppe2_vertc/surrogate_input_data/splits/member_split.json")
HISTORICAL = Path("/xdisk/chopinsong/tianyihu/E3SM_out/SOIL_project/three_stage_surrogate/iter013_abby_jerc_sr_release/runs/unit1/attempt_1/repeated_split_manifest.json")
HISTORICAL_SHA256 = "c6ab41f1a9dbb7f49bc24a3654b2798dcd0ee6886aa5cc1d169aaa9045c754c4"
SPLIT_SHA256 = "27ac2e43bc531b73359233a56c5cc57a139531626db17f2b3247c50381216936"
SEED = "20261202"


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def generate() -> dict:
    assert sha(SOURCE) == SPLIT_SHA256
    assert sha(HISTORICAL) == HISTORICAL_SHA256
    population = json.loads(SOURCE.read_text())
    dev = list(population["development_member_ids_ranked"])
    fixed = set(population["fixed_test_member_ids_ranked"])
    assert len(dev) == len(set(dev)) == 819 and len(fixed) == 205 and not fixed.intersection(dev)
    previous = [set(row["validation_member_ids"]) for row in json.loads(HISTORICAL.read_text())["splits"][:5]]
    splits = []
    extras = []
    salt = 0
    while True:
        splits.clear()
        extras.clear()
        for round_id in range(4):
            ordered = sorted(dev, key=lambda member: hashlib.sha256(
                f"iter023-v1|{SEED}|{salt}|{round_id}|{member}".encode()).hexdigest())
            groups = [ordered[i * 164:(i + 1) * 164] for i in range(4)] + [ordered[656:]]
            extra = next(member for member in ordered[:656] if member not in extras)
            extras.append(extra)
            groups[4].append(extra)
            for fold, validation in enumerate(groups):
                assert len(validation) == len(set(validation)) == 164
                train = [member for member in dev if member not in set(validation)]
                assert len(train) == 655 and not set(train).intersection(validation)
                splits.append({"split_id": round_id * 5 + fold, "round": round_id, "fold": fold,
                               "train_member_ids": train, "validation_member_ids": validation})
        if all(set(row["validation_member_ids"]) not in previous for row in splits):
            break
        salt += 1
        assert salt <= 1000, "deterministic no-reuse search exhausted"
    counts = Counter(member for row in splits for member in row["validation_member_ids"])
    assert len(counts) == 819 and Counter(counts.values()) == {4: 815, 5: 4}
    return {"schema": "three-stage-iter023-balanced-splits-v1", "seed": SEED,
            "salt": salt, "algorithm": "SHA256-sort four rounds; five fold sizes 164,164,164,164,163 plus distinct extra to last fold; train is development-ranked complement",
            "source_global_split_sha256": SPLIT_SHA256,
            "excluded_iter022_validation_split_ids": [0, 1, 2, 3, 4],
            "sites": ["ABBY", "JERC", "OSBS", "SOAP"], "rounds": 4,
            "validation_appearance_counts": {"four": 815, "five": 4},
            "extra_member_ids": extras, "splits": splits}


def write_manifest(path: Path) -> str:
    assert not path.exists(), "manifest already exists"
    payload = generate()
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    return sha(path)
