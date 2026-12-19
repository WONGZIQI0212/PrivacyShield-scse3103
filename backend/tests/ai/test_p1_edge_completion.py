import numpy as np
from backend.app.ai.types import BoundingBox
from evaluation.experiments.p1_edge_completion import complete_edges


def make():
    image = np.full((70, 140, 3), 230, np.uint8)
    image[25:42, 43:75] = 20
    image[42:44, 56:58] = 100
    return image, BoundingBox(35, 22, 50, 20)


def test_recover_connected_tail_without_weakening_value():
    frame, box = make()
    assert complete_edges(frame, box) == BoundingBox(35, 22, 50, 22)
    assert complete_edges(255-frame, box) == box


def test_do_not_expand_over_separate_punctuation():
    frame, box = make()
    frame[42,82] = 28
    assert complete_edges(frame, box) == box


def test_do_not_follow_unbounded_or_clipped_stroke():
    frame, box = make()
    frame[44:,56:58] = 25
    assert complete_edges(frame, box) == box
    edge = BoundingBox(0, 22, 75, 20)
    assert complete_edges(frame, edge) == edge

def test_interpolation_preserves_flat_rim_and_vetoes_neighbour():
    from evaluation.experiments.p1_edge_completion import interpolation_review
    frame = np.full((80, 120, 3), 235, np.uint8)
    box = BoundingBox(30, 20, 60, 24)
    frame[24:44,45:51] = 17
    assert interpolation_review(frame, box) == BoundingBox(30, 20, 60, 26)
    frame[45,75] = 10
    assert interpolation_review(frame, box) == box
