import importlib.util
from pathlib import Path


def test_cache_helper_requires_unambiguous_models(tmp_path):
    spec = importlib.util.spec_from_file_location("cache_ai_models", Path("scripts/cache-ai-models.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    (tmp_path / "x_det.onnx").write_bytes(b"test")
    assert module.unique_model(tmp_path, "det").name == "x_det.onnx"
