"""Test bilingual field semantics and local tangent geometry without any OCR weights."""
import numpy as np
import pytest

from evaluation.experiments.p1_endpoint_graph import delivery_contact, linked_form


@pytest.mark.parametrize("text", [
    "Shipping phone number:", "Pickup telephone", "No. telefon penghantaran",
    "派送手机号码：", "收件聯絡電話", "Nombor serahan / 送货电话", "派送电话|Courier contact",
])
def test_contact_role(text):
    assert delivery_contact(text)


@pytest.mark.parametrize("text", [
    "Tracking number", "Delivery order number", "Delivery reference",
    "No. serahan", "No. serahan / 运单号码", "派送电话 / 收件电话", "No telefon",
    "Delivery phone 123", "退件电话", "Delivery contact / Seller", "Contact",
])
def test_conflict_and_incomplete_role(text):
    assert not delivery_contact(text)


def _line(x,y,w):
    return np.float32([[x,y],[x+w,y],[x+w,y+18],[x,y+18]])


@pytest.mark.parametrize("angle", [-18, 0, 14, 84])
def test_heading_basis_matches_tilted_side_columns(angle):
    pts = [_line(20,20,120),_line(20,45,100),_line(145,45,135),
           _line(145,68,75),_line(20,94,95),_line(145,94,85)]
    a = np.radians(angle)
    matrix = np.array([[np.cos(a),np.sin(a)],[-np.sin(a),np.cos(a)]])
    shifted = [(q @ matrix)*1.2 + [100,125] for q in pts]
    assert linked_form(*shifted) == "side_by_side"


def test_one_coherent_stack_with_phone_before_address():
    q = [_line(20,20,140),_line(20,90,110),_line(20,113,170),
         _line(20,136,75),_line(20,43,140),_line(20,66,85)]
    assert linked_form(*q) == "stacked"
    q[5] += [141,0]
    assert linked_form(*q) is None
    q[5] -= [141,0]
    q[5] = q[5][::-1]
    assert linked_form(*q) is None


def test_fail_closed_for_ambiguous_geometry():
    q = [_line(20,20,140),_line(20,90,110),_line(20,113,170),
         _line(20,136,75),_line(20,43,140),_line(20,66,85)]
    q[0] += [0,85]
    assert linked_form(*q) is None
    q[0][0] = np.nan
    assert linked_form(*q) is None