"""Streamed, local-only FFmpeg probe and decode using PyAV."""
from dataclasses import dataclass
from pathlib import Path
from statistics import median

import av
import numpy as np

from ..api.models import Video

MAX_BYTES = 200 * 1024 * 1024
MAX_MS = 60_000
MAX_FRAMES = 3600
CODECS = {"mp4": {"h264", "mpeg4"}, "webm": {"vp8", "vp9"}}


class InvalidMedia(Exception):
    def __init__(self, code="INVALID_VIDEO", status=422):
        self.code, self.status = code, status


@dataclass
class Probe:
    video: Video
    times: list[int]
    angle: int


def open_video(path):
    # Do not let the demuxer follow playlists or external resources.
    return av.open(str(path), options={"protocol_whitelist": "file",
                                      "format_whitelist": "mov,matroska,webm"})


def dimensions(width, height):
    if not (0 < max(width, height) <= 1920 and 0 < min(width, height) <= 1080):
        raise InvalidMedia()


def inspect_video(path: Path, suffix: str, cancelled=None) -> Probe:
    if path.stat().st_size > MAX_BYTES:
        raise InvalidMedia("FILE_TOO_LARGE", 413)
    with path.open("rb") as source:
        header = source.read(4096)
    is_mp4 = header[4:8] == b"ftyp"
    is_webm = header.startswith(b"\x1aE\xdf\xa3") and b"webm" in header
    if not ((suffix == "mp4" and is_mp4) or (suffix == "webm" and is_webm)):
        raise InvalidMedia("UNSUPPORTED_FORMAT", 415)
    times = []
    try:
        with open_video(path) as container:
            if len(container.streams.video) != 1 or len(container.streams.audio) > 1:
                raise InvalidMedia()
            stream = container.streams.video[0]
            codec = stream.codec_context.name
            if codec not in CODECS[suffix]:
                raise InvalidMedia("UNSUPPORTED_FORMAT", 415)
            dimensions(stream.width, stream.height)
            declared = round((container.duration or 0) / 1000)
            if declared > MAX_MS:
                raise InvalidMedia("DURATION_TOO_LONG")
            stream.thread_count = 1
            for frame in container.decode(stream):
                if cancelled and cancelled():
                    raise InvalidMedia()
                if frame.is_corrupt or frame.pts is None or len(times) >= MAX_FRAMES:
                    raise InvalidMedia()
                if not times:
                    first = frame.pts
                    angle = frame.rotation
                    width, height = frame.width, frame.height
                    dimensions(width, height)
                if (angle % 90 or frame.rotation != angle or
                        (frame.width, frame.height) != (width, height)):
                    raise InvalidMedia()
                ts = round((frame.pts - first) * frame.time_base * 1000)
                if times and ts <= times[-1]:
                    raise InvalidMedia()
                if ts >= MAX_MS:
                    raise InvalidMedia("DURATION_TOO_LONG")
                times.append(ts)
                tail = round((frame.duration or 0) * frame.time_base * 1000)
            if not times or (stream.frames and stream.frames != len(times)):
                raise InvalidMedia()
            steps = [b-a for a, b in zip(times, times[1:])]
            step = median(steps) if steps else (tail or declared)
            if step <= 0 or step < 16:
                raise InvalidMedia()
            end = times[-1] + (tail or round(step))
            if declared and abs(declared - end) > max(250, 2 * step):
                raise InvalidMedia()
            duration = max(end, declared)
            if duration > MAX_MS:
                raise InvalidMedia("DURATION_TOO_LONG")
            if angle % 180:
                width, height = height, width
            audio = bool(container.streams.audio)
            video = Video(width=width, height=height, duration_ms=duration,
                          fps_nominal=round(1000 / step, 3), variable_frame_rate=any(
                              abs(x - step) > 1 for x in steps), has_audio=audio,
                          audio_preservation="pending" if audio else "not_present",
                          container=suffix, video_codec=codec, rotation_applied=True)
            return Probe(video, times, angle)
    except (av.FFmpegError, ValueError, OverflowError, ZeroDivisionError) as exc:
        raise InvalidMedia() from exc


def decoded(path, probe, cancelled):
    with open_video(path) as container:
        stream = container.streams.video[0]
        stream.thread_count = 1
        count = 0
        for index, frame in enumerate(container.decode(stream)):
            if cancelled():
                return
            if index >= len(probe.times) or frame.is_corrupt:
                raise InvalidMedia()
            count += 1
            yield index, frame
        if count != len(probe.times):
            raise InvalidMedia()


def oriented(frame, angle):
    return np.ascontiguousarray(np.rot90(frame.to_ndarray(format="bgr24"), angle // 90))
