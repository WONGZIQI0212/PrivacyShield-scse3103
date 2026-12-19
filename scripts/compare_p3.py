"""Compare two benchmark_p3 runs only when their inputs and models match."""
import json
from pathlib import Path
import sys


def compare(before, after):
    for field in ("fixture_sha256", "model_sha256", "ocr_manifest_sha256"):
        if before[field] != after[field]:
            raise ValueError(f"Different {field}")
    def inputs(run):
        return [(row["clip"], row["sha256"]) for row in run["rows"]]
    reference = inputs(next(iter(before["runs"].values())))
    for condition, result in (("Before", before), ("After", after)):
        for mode, run in result["runs"].items():
            if inputs(run) != reference:
                raise ValueError("Different clips")
            t, m = run["total"], run["metrics"]
            def summed(key):
                return sum(row[key] for row in run["rows"])
            n = t["phone"] + t["address"]
            scores = [format(m[k], ".1%") if m[k] is not None else "N/A"
                      for k in ("precision", "recall", "f1")]
            print(condition, mode, *scores, f"{t['fully_covered']}/{n}", f"{t['covered_events']}/{t['events']}",
                  t["masked_negative_frames"], summed("scans"), summed("verify_scans"),
                  round(summed("seconds"), 2), sep=" | ")


if __name__ == "__main__":
    print("Run | Mode | Precision | Recall | F1 | Covered frames | Complete events | Masked negatives | Analysis scans | Verification scans | Seconds")
    compare(*(json.loads(Path(path).read_text(encoding="utf-8")) for path in sys.argv[1:]))
