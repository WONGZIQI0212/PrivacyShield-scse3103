"""Low-level P1 experiments. Do not require OCR weights or private fixtures."""
import itertools

import cv2
import numpy as np
import pytest

from backend.app.ai.types import BoundingBox
from evaluation.experiments.p1_grouped_regions import partition
from evaluation.experiments.p1_paper_support import source_support
from evaluation.experiments.p1_transition_samples import transition_samples


def paper(light=244, dark=30):
    im = np.full((50, 100, 3), light, np.uint8)
    im[20:33, 23:48] = dark
    im[20:30, 57:76] = dark
    im[31:33, 82:84] = dark
    q = np.float32([(15,14), (90,14), (90,40), (15,40)])
    return im, q


@pytest.mark.parametrize("fg,bg", [(230, 16), (0, 255), (45, 162), (15, 244)])
def test_support_punctuation_and_polarity(fg, bg):
    im, q = paper(bg, fg)
    assert source_support(im, q) == BoundingBox(23, 20, 61, 13)


def test_support_in_original_grid():
    im, q = paper()
    a = cv2.getRotationMatrix2D((50,25), 5, 1)
    tilted = cv2.warpAffine(im, a, (100,50), borderMode=cv2.BORDER_REPLICATE)
    p = source_support(tilted, cv2.transform(q[None], a)[0])
    assert p is not None
    ys, xs = np.where(tilted[:,:,0] < 244)
    assert (p.x, p.y, p.x+p.width, p.y+p.height) == (xs.min(), ys.min(), xs.max()+1, ys.max()+1)


def test_support_retains_isolated_low_contrast_pixel():
    im, q = paper()
    im[34,86] = 243
    assert source_support(im, q) == BoundingBox(23,20,64,15)


def test_support_keeps_uncertainty_for_competing_stroke():
    im, q = paper(170,60)
    im[20:24, 52:55] = 250
    assert source_support(im, q) is None


def test_support_rejects_clipping_and_malformed_geometry():
    im, q = paper()
    assert source_support(im, q-20) is None
    assert source_support(im, q[[0,1,3,2]]) is None
    assert source_support(im[:, :, 0], q) is None
    assert source_support(im, q[:3]) is None
    q[0,0] = np.nan
    assert source_support(im, q) is None


def test_support_rejects_marginal_quality():
    im, q = paper(210,193)
    assert source_support(im, q) is None
    im, q = paper()
    im[14, 41] = 110
    assert source_support(im, q) is None
    im, q = paper()
    im[26, 18] = 240
    assert source_support(im, q) is None


def test_disjoint_tilted_lines_preserve_protected_ink():
    need = np.zeros((65,135), bool)
    for i in range(20,110):
        y = 40 - i//5
        need[y:y+10, i] = True
    avoid = np.roll(need, -15, axis=0)
    p = partition(need, avoid)
    assert 1 < len(p.rectangles) <= 24
    assert p.required_pixels == need.sum()
    total = np.zeros_like(need, int)
    for b in p.rectangles:
        b.validate(135,65)
        total[b.y:b.y+b.height, b.x:b.x+b.width] += 1
    assert total.max() == 1 and total.sum() == p.covered_pixels
    assert total[need].all() and not total[avoid].any()
    with pytest.raises(ValueError):
        partition(need, avoid, budget=1)


def exhaustive(need, avoid):
    choices = []
    for x, y in ((need,avoid),(need.T,avoid.T)):
        rows = np.flatnonzero(x.any(axis=1))
        for bits in itertools.product((0,1), repeat=len(rows)-1):
            parts = np.split(rows,np.flatnonzero(bits)+1)
            total = 0
            for seg in parts:
                start, end = seg[0], seg[-1]+1
                cols = np.flatnonzero(x[start:end].any(axis=0))
                region = y[start:end,cols[0]:cols[-1]+1]
                if region.any():
                    break
                total += region.size
            else:
                choices.append((len(parts), total))
    return min(choices, default=None)


def test_minimal_partition_against_exhaustive_small_grids():
    random = np.random.default_rng(48117)
    for _ in range(60):
        source = random.integers(0,5,size=(5,6))
        source[2,3] = 1
        need, avoid = source == 1, source == 2
        want = exhaustive(need, avoid)
        if want is None:
            with pytest.raises(ValueError):
                partition(need, avoid)
        else:
            found = partition(need, avoid)
            assert (len(found.rectangles), found.covered_pixels) == want


def test_partition_fails_on_invalid_inputs():
    pixels = np.zeros((20,40), bool)
    for avoid in [pixels, pixels.T, pixels.astype(float)]:
        with pytest.raises(ValueError):
            partition(pixels, avoid)
    pixels[2,3] = True
    with pytest.raises(ValueError):
        partition(pixels, pixels)
    with pytest.raises(ValueError):
        partition(pixels, ~pixels, budget=0)


def _frames(brightness):
    return (np.full((64,72,3), v, np.uint8) for v in brightness)


@pytest.mark.parametrize("length", [1,2,3])
def test_short_interval_guard_includes_appearance_and_reentry(length):
    vals = [30]*12+[180]*length+[20]*16+[210]*length+[15]*10
    hits = transition_samples(_frames(vals))
    assert all(i in hits for i,v in enumerate(vals) if v>100)
    assert all(0<=i<len(vals) for i in hits)


def test_guard_clip_boundaries_and_retention_budget():
    values = [230]*2+[0]*20+[230]*3
    assert {0,1,22,23,24} <= set(transition_samples(_frames(values)))
    assert transition_samples(_frames([12]*30)) == ()
    assert transition_samples([]) == ()
    test = [0,255]*70
    hit = transition_samples(_frames(test),budget=4)
    assert tuple(sorted(set(hit))) == hit and len(hit)==4
    assert hit == transition_samples(_frames(test),budget=4)
    with pytest.raises(ValueError):
        transition_samples([None])
    with pytest.raises(ValueError):
        transition_samples([],budget=0)