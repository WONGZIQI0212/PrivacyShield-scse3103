"""Report Git evidence since a reviewed checkpoint without modifying the checkout."""
import argparse
import json
import subprocess
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "8987a9dbd863268aa1ad94af532a8945d9078b57"


def git(*args):
    return subprocess.check_output(
        ["git", *args], cwd=ROOT, encoding="utf-8", errors="replace"
    ).strip()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--since", default=BASE, help="last reviewed commit")
    parser.add_argument("--ref", default="origin/main", help="local Git ref to inspect")
    args = parser.parse_args()
    start, end = [
        git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}")
        for ref in (args.since, args.ref)
    ]
    paths = git("ls-tree", "-r", "--name-only", end).splitlines()
    print(f"{args.ref} at {end[:10]} · {len(paths)} tracked files")
    print("Local Git refs only. Fetch before reviewing remote progress.")
    print("\nCommits since", start[:10])
    print(git("log", "--first-parent", "--format=%as %h %s", f"{start}..{end}") or "None")
    print("\nFile changes")
    print(git("diff", "--stat", start, end) or "None")
    print("\nSource inventory (file counts do not indicate acceptance)")
    for folder in ("backend/app/ai", "backend/app/api", "backend/app/storage",
                   "backend/app/video", "shared/contracts", "shared/fixtures",
                   "frontend/src", "evaluation/experiments", "docs"):
        print(f"{sum(p.startswith(folder + '/') for p in paths):3}  {folder}")
    path = "evaluation/artifacts/manifest.json"
    if path in paths:
        manifest = json.loads(git("show", f"{end}:{path}"))
        rows = manifest.get("experiments", manifest.get("artifacts"))
        if not isinstance(rows, list) or not rows:
            raise SystemExit("No experiment entries found. Review the manifest manually.")
        print("\nDeclared experiments", dict(Counter(row["status"] for row in rows)))
        for row in rows:
            print(row["experiment_id"], row["status"], row.get("artifact_id") or "-")
    else:
        print("\nNo tracked evaluation manifest")
    print("\nTags at this revision", git("tag", "--points-at", end) or "None")
    print("Review tests, device evidence and submission receipts before updating docs/PROGRESS.md.")


if __name__ == "__main__":
    main()
