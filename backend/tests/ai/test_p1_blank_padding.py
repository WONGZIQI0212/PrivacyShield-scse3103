"""Padding contacts may relax white space only, never original review."""
import pytest
import numpy as np

from evaluation.experiments.p1_blank_padding import partition_blank_padding


def fixture():
    frame = np.full((60, 110, 3), 240, np.uint8)
    frame[24:34, 31:70] = 45
    need = np.zeros((60, 110), bool)
    need[14:40, 20:90] = True
    guard = np.zeros_like(need)
    guard[10:15, 20:29] = True
    return frame, need, guard


def test_complete_nonblank_and_unchanged_original():
    frame, need, guard = fixture()
    required = need.copy()
    frame[15, 21, 2] -= 1
    part = partition_blank_padding(frame, need, guard)
    cover = np.zeros_like(need)
    for r in part.rectangles:
        cover[r.y:r.y + r.height, r.x:r.x + r.width] = True
    assert np.array_equal(need, required)
    assert not (guard & cover).any()
    assert not (need & ~guard & ~cover).any()
    assert cover[15, 21]


@pytest.mark.parametrize('case', ['faint', 'interior', 'wide', 'dark', 'flat', 'noise', 'dtype', 'shape'])
def test_ambiguous_edge_or_bad_input(case):
    frame, need, guard = fixture()
    if case == 'faint':
        frame[14, 23, 1] -= 1
    elif case == 'interior':
        guard[17, 39] = True
    elif case == 'wide':
        guard[14, :] = True
    elif case == 'dark':
        frame //= 2
    elif case == 'flat':
        frame[:] = 240
    elif case == 'noise':
        frame[::2] = 224
    elif case == 'dtype':
        need = need.astype(np.uint8)
    elif case == 'shape':
        guard = guard[:, :-2]
    with pytest.raises(ValueError):
        partition_blank_padding(frame, need, guard)
