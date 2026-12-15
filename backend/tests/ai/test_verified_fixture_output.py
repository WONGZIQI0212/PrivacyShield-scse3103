import hashlib
from fractions import Fraction

import numpy as np
import pytest

av = pytest.importorskip('av', reason='Install the Design runtime for actual MP4 verification tests.')
pytest.importorskip('pydantic', reason='Install the Design runtime for the local media boundary.')

from evaluation.experiments.verified_fixture_output import KIND, verify_fixture_output


def _encode(path, frames, timestamps=None):
    rate = 30
    with av.open(str(path), "w") as output:
        stream = output.add_stream("libx264", rate=rate)
        stream.width = frames[0].shape[1]
        stream.height = frames[0].shape[0]
        stream.pix_fmt = "yuv420p"
        stream.options = {"crf": "15", "preset": "ultrafast"}
        for index, values in enumerate(frames):
            frame = av.VideoFrame.from_ndarray(values, format="rgb24")
            frame.pts = index if timestamps is None else timestamps[index]
            frame.time_base = Fraction(1, rate)
            for packet in stream.encode(frame):
                output.mux(packet)
        for packet in stream.encode():
            output.mux(packet)


@pytest.fixture
def media(tmp_path):
    source, output = tmp_path / "source.mp4", tmp_path / "output.mp4"
    rgb = np.zeros((64, 64, 3), dtype=np.uint8)
    rgb[10:51, 10:51] = [225, 213, 210]
    rgb[22:25, 22:42] = [20, 21, 25]
    _encode(source, [rgb, rgb, rgb])
    solid = rgb.copy()
    solid[12:52, 12:52] = 0
    ground = {
        "kind": KIND,
        "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "frames": [
            {"frame": 0, "state": "sensitive", "regions": [{"box_xyxy": [19, 19, 46, 45]}]},
            {"frame": 1, "state": "sensitive", "regions": [
                {"polygon_xy": [[20, 20], [42, 18], [46, 43], [19, 45]]},
            ]},
            {"frame": 2, "state": "clear", "regions": []},
        ],
    }
    return source, output, rgb, solid, ground


def test_verified_actual_video(media):
    source, output, rgb, solid, truth = media
    _encode(output, [solid, solid, rgb])
    report = verify_fixture_output(source, output, truth)
    assert report["passed"]
    assert report["source_frames"] == report["output_frames"] == 3
    assert report["checked_sensitive_frames"] == 2
    assert report["checked_sensitive_pixels"] > 1000
    assert report["max_reviewed_rgb_channel"] <= 12


def test_hole_fails_actual_video(media):
    source, output, rgb, solid, truth = media
    hole = solid.copy()
    hole[26:31, 26:31] = rgb[26:31, 26:31]
    _encode(output, [hole, solid, rgb])
    report = verify_fixture_output(source, output, truth)
    assert not report["passed"]
    assert report["failures_first_20"] == [{"frame": 0, "code": "REVIEWED_REGION_NOT_SOLID_BLACK"}]


def test_missing_middle_frame_and_shifted_pts_fail(media):
    source, output, _, solid, truth = media
    _encode(output, [solid, solid], timestamps=[0, 2])
    report = verify_fixture_output(source, output, truth)
    assert not report["passed"]
    assert (report["source_frames"], report["output_frames"]) == (3, 2)
    assert {item["code"] for item in report["failures_first_20"]} == {
        "DISPLAY_PTS_MISMATCH", "MISSING_OUTPUT_FRAME",
    }


def test_extra_frame_and_incomplete_review_fail(media):
    source, output, rgb, solid, truth = media
    _encode(output, [solid, solid, rgb, rgb])
    truth["frames"].pop()
    report = verify_fixture_output(source, output, truth)
    assert not report["passed"]
    assert {item["code"] for item in report["failures_first_20"]} == {
        "MISSING_FRAME_REVIEW", "UNEXPECTED_OUTPUT_FRAME",
    }


def test_scope_hash_and_unreviewed_rejected(media):
    source, output, rgb, solid, truth = media
    _encode(output, [solid, solid, rgb])
    with pytest.raises(ValueError, match="SYNTHETIC_REVIEW_REQUIRED"):
        verify_fixture_output(source, output, {**truth, "kind": "real_recorded"})
    with pytest.raises(ValueError, match="SOURCE_HASH_MISMATCH"):
        verify_fixture_output(source, output, {**truth, "source_sha256": "0" * 64})
    truth["frames"][2]["state"] = "unknown"
    with pytest.raises(ValueError, match="UNKNOWN_OR_REJECTED_COVERAGE"):
        verify_fixture_output(source, output, truth)


def test_checker_cannot_treat_original_as_the_output(media):
    source, _, _, _, truth = media
    with pytest.raises(ValueError, match="DISTINCT_OUTPUT_REQUIRED"):
        verify_fixture_output(source, source, truth)
