"""Family and recording-session leakage guards."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from functools import lru_cache


def synthetic_split(family_id: str, seed: int = 3103) -> str:
    return _assignments(seed)[family_id]


@lru_cache(maxsize=4)
def _assignments(seed: int) -> dict[str, str]:
    families = json.loads((Path(__file__).parent / "templates" / "my_v1.json").read_text(encoding="utf-8"))["families"]
    result = {}
    for label in {family["label"] for family in families}:
        members = sorted((family["id"] for family in families if family["label"] == label),
                         key=lambda fid: hashlib.sha256(f"{seed}:{fid}".encode()).hexdigest())
        n = len(members)
        validation = max(1, round(.2 * n))
        test = max(1, round(.2 * n))
        for i, family in enumerate(members):
            result[family] = "synthetic_test" if i < test else "synthetic_validation" if i < test + validation else "synthetic_train"
    return result


def recorded_split(session_id: str, seed: int = 3103) -> str:
    bucket = int(hashlib.sha256(f"{seed}:recorded:{session_id}".encode()).hexdigest()[:8], 16) % 10
    return "recorded_validation" if bucket < 5 else "recorded_final_test"


def assert_disjoint(rows: list[dict], group_key: str, split_key: str = "split") -> None:
    assignment = {}
    for row in rows:
        group, split = row[group_key], row[split_key]
        if group in assignment and assignment[group] != split:
            raise ValueError("SPLIT_LEAKAGE")
        assignment[group] = split
