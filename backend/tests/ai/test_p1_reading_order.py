"""Open development regression tests. No OCR weights or fixture labels needed."""
from types import SimpleNamespace

import numpy as np
import pytest

from backend.app.ai.types import BoundingBox
from evaluation.experiments.p1_reading_order import (
    Columns, envelope, intersect, printed_home, printed_split, scope,
)


def line(x, y, width=110):
    q = np.array([[x, y], [x+width, y], [x+width, y+18], [x, y+18]], np.float32)
    return SimpleNamespace(quad=q, box=BoundingBox(x, y, width, 18))


@pytest.mark.parametrize("caption", [
    "Tracking telephone", "Private recipient hotline service", "Public contact",
    "Alamat gudang", "公司私人电话", "Sender mobile / 收件人手机", "邮编",
    "Reference number", "Office phone", "Vendor home address", "Postcode",
])
def test_adverse_cues_override_private_words(caption):
    assert scope(caption) == "opposed"


def test_authority_separated_from_generic_contact():
    assert scope("Phone") == "generic"
    assert scope("寄件人电话") == "role"
    assert scope("Telefon persendirian") == "personal"
    assert scope("Resident mobile / 住户手机") == "personal"
    assert scope("仓库地址") == "opposed"
    assert scope("Home address") == "residence"
    assert printed_home("18 Lorong Awan, 81000 Kulai")
    assert not printed_home("Tracking 18 Lorong Awan, 81000 Kulai")
    assert not printed_home("81000")


def test_reciprocal_lines_stop_at_gap_and_never_cross_columns():
    rows = [line(8, 8), line(180, 8), line(9, 37), line(181, 35), line(8, 116)]
    graph = Columns(rows)
    assert list(graph.chain(0, 1, 4)) == [2]
    assert list(graph.chain(3, -1, 4)) == [1]
    value = envelope([rows[0], rows[2]])
    assert intersect(value, rows[1].box) == 0
    assert intersect(value, rows[2].box) == 18*110
    assert list(Columns([line(8, 8), line(8, 39), line(10, 40)]).chain(0, 1, 1)) == []


def test_split_uses_visible_gutter():
    frame = np.full((50, 200, 3), 255, np.uint8)
    frame[13:25, 10:70] = 0
    frame[13:25, 90:165] = 0
    row = line(10, 10, 155)
    cuts = printed_split(frame, row.quad)
    assert len(cuts) == 1 and 70 < 10 + cuts[0]*155 < 90
    frame[13:25, 70:90] = 0
    assert printed_split(frame, row.quad) == []
