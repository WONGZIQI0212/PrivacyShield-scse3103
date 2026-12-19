"""Synthetic boundary checks for P1 offline experiments."""
import numpy as np
import pytest

from evaluation.experiments.p1_shot_hints import shot_midpoints
from evaluation.experiments.p1_mixed_caption import mixed_caption, qualified_phone


def test_brief_transitions():
    frames = [np.full((16, 16, 3), x, np.uint8) for x in (0, 0, 200, 0, 0, 150, 150)]
    assert shot_midpoints(frames) == [2, 3, 5]
    assert shot_midpoints(frames, limit=1) == [4]
    assert shot_midpoints(frames[:2]) == []
    assert shot_midpoints([]) == []
    with pytest.raises(ValueError):
        shot_midpoints(frames, limit=0)


def test_whole_captions_only():
    grammar = (("phone", "电话"), ("personal", "私人"), ("tenant", "住户"),
               {"recipient": ("receiver", "收件人"), "sender": ("sender", "寄件人")})
    assert mixed_caption("私人phone", *grammar) == ("individual", "")
    assert mixed_caption("sender电话", *grammar) == ("role_only", "sender")
    assert mixed_caption("public私人phone", *grammar) is None
    assert qualified_phone(("personalsender", "寄件人私人电话"), *grammar) == ("individual", "sender")
    assert qualified_phone(("personalreceiver", "寄件人私人电话"), *grammar) is None
    assert qualified_phone(("personalreceiver", "电话"), *grammar) is None


def test_civic_syntax_is_whole_line():
    from evaluation.experiments.p1_civic_line import civic_line
    assert civic_line("星云街 １２號")
    assert civic_line("Lot 25, Lorong Awan，星云巷")
    for invalid in ("星云街", "星云12号", "星云街12号 运单", "12 Jalan Awan, 星云街 12345",
                    "Tracking 12 Jalan Awan, 星云街", "星云街123456号"):
        assert not civic_line(invalid)
