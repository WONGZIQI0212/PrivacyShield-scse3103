"""Cache packaged RapidOCR weights and train locally without changing the evaluation registry."""
import argparse
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import runpy
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.app.ai.ml.train import train
from evaluation.data.generate import write_dataset


def prepare(directory: Path):
    helpers = runpy.run_path(str(ROOT / "scripts/cache-ai-models.py"))
    package = Path(importlib.util.find_spec("rapidocr_onnxruntime").origin).parent
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    record = {"version": importlib.metadata.version("rapidocr-onnxruntime"), "files": {}}
    for key in ("det", "cls", "rec"):
        source = helpers["unique_model"](package, key)
        name = f"rapid_{key}.onnx"
        shutil.copyfile(source, directory / name)
        record[key] = name
        record["files"][name] = helpers["digest"](directory / name)
    manifest["rapidocr"] = record
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    os.replace(temp, path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--ocr-only", action="store_true")
    args = parser.parse_args()
    prepare(ROOT / "models")
    print("RapidOCR weights cached from the installed package.")
    if not args.ocr_only:
        data = ROOT / "evaluation/private/design/synthetic.jsonl"
        write_dataset(data)
        results = train(data, ROOT / "models/ml")
        print("Synthetic training only:", results["version"], results["selected"])
