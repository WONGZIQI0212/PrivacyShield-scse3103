"""One-time, network-allowed OCR cache preparation. Runtime stays offline."""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
import shutil
from pathlib import Path


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def unique_model(root: Path, marker: str) -> Path:
    matches = [p for p in root.rglob("*.onnx") if marker in p.name.lower()]
    if len(matches) != 1:
        raise RuntimeError(f"Expected exactly one {marker} ONNX model; found {len(matches)}")
    return matches[0]


def cache(model_dir: Path) -> dict:
    import easyocr

    model_dir.mkdir(parents=True, exist_ok=True)
    easyocr.Reader(["en"], gpu=False, model_storage_directory=str(model_dir),
                   download_enabled=True, verbose=False)
    easy_files = sorted(model_dir.glob("*.pth"))
    if not easy_files:
        raise RuntimeError("EasyOCR cache is empty")
    spec = importlib.util.find_spec("rapidocr_onnxruntime")
    if spec is None or spec.origin is None:
        raise RuntimeError("RapidOCR package is missing")
    package_root = Path(spec.origin).parent
    names = {}
    for key in ("det", "cls", "rec"):
        source = unique_model(package_root, key)
        target = model_dir / f"rapid_{key}.onnx"
        shutil.copy2(source, target)
        names[key] = target.name
    manifest = {
        "easyocr": {"version": importlib.metadata.version("easyocr"),
                    "files": {p.name: digest(p) for p in easy_files}},
        "rapidocr": {"version": importlib.metadata.version("rapidocr-onnxruntime"),
                     **names, "files": {name: digest(model_dir / name) for name in names.values()}},
    }
    (model_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("model_dir", type=Path)
    args = parser.parse_args()
    print(json.dumps(cache(args.model_dir), indent=2))
