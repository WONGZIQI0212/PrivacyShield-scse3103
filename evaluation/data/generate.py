"""Deterministic staged text; all names and places are deliberately generic."""
from __future__ import annotations

import argparse
import hashlib
import json
import random
from pathlib import Path

from .split import assert_disjoint, synthetic_split
from backend.app.ai.ml.features import make_observation, BOOL_COLUMNS

VERSION = "synthetic_my_v2"
SEED = 3103


def generate(count_per_family: int = 200, seed: int = SEED) -> list[dict]:
    templates = json.loads((Path(__file__).parent / "templates" / "my_v1.json").read_text(encoding="utf-8"))
    rng = random.Random(seed)
    rows = []
    for family in templates["families"]:
        for index in range(count_per_family):
            mobile_template = family["label"] == "PHONE" and "{digit}" in family["candidate"]
            # Malaysian 01x mobile prefixes permit 011 and 012–014/016–019.
            # Zero is not a valid carrier digit after the 01 prefix.
            digit = rng.choice((1, 2, 3, 4, 6, 7, 8, 9)) if mobile_template else rng.randint(1, 9)
            long_011 = (family["label"] == "PHONE" and "{digit}" in family["candidate"]
                        and digit == 1)
            triplet = rng.randrange(1000, 10000) if long_011 else rng.randrange(100, 1000)
            values = {"digit": digit, "triplet": f"{triplet:04d}" if long_011 else f"{triplet:03d}",
                      "quad": f"{rng.randrange(1000, 10000):04d}", "house": rng.randint(1, 199),
                      "postcode": rng.choice(["80000", "43000", "50000", "11900"])}
            candidate = family["candidate"].format(**values)
            noise = rng.choice(["none", "none", "none", "drop_space", "ocr_o_zero", "ocr_i_one", "punctuation", "multiline"])
            if noise == "drop_space":
                candidate = candidate.replace(" ", "")
            elif noise == "ocr_o_zero":
                candidate = candidate.replace("0", "O", 1)
            elif noise == "ocr_i_one":
                candidate = candidate.replace("1", "I", 1)
            elif noise == "punctuation":
                candidate = candidate.replace(",", ";")
            elif noise == "multiline":
                candidate = candidate.replace(", ", "\n", 1)
            rows.append({"sample_id": f"{family['id']}-{index:04d}", "template_family_id": family["id"],
                         "label": family["label"], "candidate_text": candidate, "context_text": family["context"],
                         "language": family["language"], "noise_type": noise, "seed": seed,
                         "dataset_version": VERSION, "split": synthetic_split(family["id"], seed),
                         **{key: getattr(make_observation(candidate, family["context"]), key) for key in BOOL_COLUMNS}})
    assert_disjoint(rows, "template_family_id")
    return rows


def write_dataset(output: Path, count_per_family: int = 200, seed: int = SEED) -> dict:
    rows = generate(count_per_family, seed)
    output.parent.mkdir(parents=True, exist_ok=True)
    payload = "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows)
    output.write_text(payload, encoding="utf-8")
    counts = {split: sum(row["split"] == split for row in rows) for split in
              ("synthetic_train", "synthetic_validation", "synthetic_test")}
    manifest = {"version": VERSION, "template_version": "my_templates_v1", "seed": seed,
                "sha256": hashlib.sha256(payload.encode("utf-8")).hexdigest(), "counts": counts,
                "recorded_validation": 0, "recorded_final_test": 0,
                "limitations": ["Synthetic text only; no measured OCR or video performance."]}
    output.with_name("manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--per-family", type=int, default=200)
    args = parser.parse_args()
    print(json.dumps(write_dataset(args.output, args.per_family), indent=2))
