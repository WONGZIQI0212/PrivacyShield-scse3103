from __future__ import annotations

from functools import lru_cache
from pathlib import Path
import hashlib
import json

from .features import CandidateObservation, ml_row


class ModelUnavailable(RuntimeError):
    pass


@lru_cache(maxsize=2)
def load_model(model_dir: Path):
    manifest_path = model_dir / "manifest.json"
    model_path = model_dir / "classifier.joblib"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        import sklearn
        from .features import FEATURE_VERSION
        if manifest.get("sklearn_version") != sklearn.__version__ or manifest.get("feature_version") != FEATURE_VERSION:
            raise ModelUnavailable("MODEL_VERSION_MISMATCH")
        if not manifest.get("trusted_team_artifact") or hashlib.sha256(model_path.read_bytes()).hexdigest() != manifest["sha256"]:
            raise ModelUnavailable("MODEL_UNAVAILABLE")
        import joblib
        pipeline = joblib.load(model_path)
        if set(pipeline.classes_) != {"PHONE", "ADDRESS", "NON_SENSITIVE"}:
            raise ModelUnavailable("MODEL_CLASS_MISMATCH")
        return pipeline, manifest["version"]
    except ModelUnavailable:
        raise
    except Exception as exc:
        raise ModelUnavailable("MODEL_UNAVAILABLE") from exc


def predict(observation: CandidateObservation, model_dir: Path) -> tuple[dict[str, float], str]:
    pipeline, version = load_model(model_dir)
    scores = pipeline.predict_proba([ml_row(observation)])[0]
    return {str(c): float(p) for c, p in zip(pipeline.classes_, scores)}, version
