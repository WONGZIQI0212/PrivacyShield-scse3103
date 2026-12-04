"""CLI to freeze recording-session partitions before any tuning."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .recorded import write_frozen_manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("recordings", type=Path)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    result = write_frozen_manifest(args.recordings, args.manifest)
    print(json.dumps({"sha256": result["sha256"], "counts": result["counts"]}, indent=2))
