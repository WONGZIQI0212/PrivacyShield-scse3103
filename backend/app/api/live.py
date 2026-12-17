"""One JPEG per request. Share CPU capacity with the video worker."""
import asyncio
import base64
from dataclasses import asdict
from io import BytesIO
from typing import Literal

import numpy as np
from fastapi import WebSocket, WebSocketDisconnect
from PIL import Image
from pydantic import Field, UUID4
from starlette.concurrency import run_in_threadpool

from .models import DTO, Error, Nat
from ..ai import scan_frame
from ..ai.types import FrameMeta
from ..video.analyze import public_detection


class Hello(DTO):
    type: Literal["hello"]
    contract_version: Literal[3]
    client_id: UUID4
    width: int = Field(gt=0, le=1280, strict=True)
    height: int = Field(gt=0, le=720, strict=True)


class Frame(DTO):
    type: Literal["frame"]
    seq: Nat
    captured_monotonic_ms: float = Field(ge=0, strict=True)
    jpeg_base64: str = Field(max_length=1398104)


def infer(worker, hello, item):
    raw = base64.b64decode(item.jpeg_base64, validate=True)
    if not raw or len(raw) > 1024 * 1024:
        raise ValueError()
    with Image.open(BytesIO(raw), formats=["JPEG"]) as image:
        if image.size != (hello.width, hello.height):
            raise ValueError()
        result = dict(type="result", seq=item.seq, frame_width=hello.width,
                      frame_height=hello.height, detections=[])
        if not worker.inference.acquire(blocking=False):
            result["scan"] = dict(status="skipped", coverage="unscanned", requested_method="hybrid",
                                  actual_method=None, ocr_engine=None, model_version=None, rules_version=None,
                                  processing_ms=0, fallback_used=False, warnings=["FRAME_DROPPED"])
            return result
        try:
            frame = np.ascontiguousarray(np.asarray(image.convert("RGB"))[:, :, ::-1])
            ms = round(item.captured_monotonic_ms)
            scan = scan_frame(frame, FrameMeta(ms, hello.width, hello.height, item.seq, True, ms),
                              worker.engine, "hybrid")
            metadata = asdict(scan.metadata)
            metadata["warnings"] = [w if w in ("MODEL_UNAVAILABLE", "OCR_INFERENCE_FAILED")
                                    else "OCR_WARNING" for w in metadata["warnings"]]
            result["scan"] = metadata
            result["detections"] = [public_detection(d, hello).model_dump(mode="json")
                                    for d in scan.detections if d.category != "NON_SENSITIVE"]
            return result
        finally:
            worker.inference.release()


async def live(ws: WebSocket):
    state = ws.app.state
    token = ws.cookies.get("ps_session")
    if (ws.headers.get("origin") not in state.origins or not state.store.owner(token)
            or not state.worker.engine or not state.live_slots.acquire(blocking=False)):
        await ws.close(code=1008)
        return
    try:
        await ws.accept()
        hello = Hello.model_validate_json(await asyncio.wait_for(ws.receive_text(), 10))
        last = -1
        newest_ms = -1.0
        while True:
            item = Frame.model_validate_json(await asyncio.wait_for(ws.receive_text(), 45))
            if item.seq <= last or not state.store.owner(token):
                raise ValueError()
            last = item.seq
            if item.captured_monotonic_ms <= newest_ms:
                response = dict(type="result", seq=item.seq, frame_width=hello.width, frame_height=hello.height,
                                detections=[], scan=dict(status="skipped", coverage="unscanned",
                                requested_method="hybrid", actual_method=None, ocr_engine=None,
                                model_version=None, rules_version=None, processing_ms=0,
                                fallback_used=False, warnings=["FRAME_DROPPED"]))
            else:
                newest_ms = item.captured_monotonic_ms
                response = await run_in_threadpool(infer, state.worker, hello, item)
            del item
            await ws.send_json(response)
    except WebSocketDisconnect:
        pass
    except (ValueError, KeyError, OSError, TimeoutError, Image.DecompressionBombError):
        error = Error(code="CAMERA_FRAME_INVALID", message="Invalid or expired camera request.")
        await ws.send_json({"type": "error", "error": error.model_dump(mode="json")})
        await ws.close(code=1008)
    finally:
        state.live_slots.release()
