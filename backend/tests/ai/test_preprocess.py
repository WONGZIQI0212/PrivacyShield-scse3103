import numpy as np
from backend.app.ai.preprocess import prepare_frame
from backend.app.ai.types import BoundingBox, FrameMeta


def test_source_transform_roundtrip():
    frame = np.zeros((600, 1600, 3), dtype=np.uint8)
    meta = FrameMeta(0, 1600, 600, 0, True, 0)
    _, transform, _ = prepare_frame(frame, meta, "capped")
    box = BoundingBox(100, 80, 150, 40)
    mapped = transform.to_source(transform.from_source(box), 1600, 600)
    assert max(abs(mapped.x - box.x), abs(mapped.y - box.y), abs(mapped.width - box.width), abs(mapped.height - box.height)) <= 2
