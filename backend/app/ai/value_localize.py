"""Bounded verification of the value geometry in a line OCR merged with its label."""
from __future__ import annotations

import re

import cv2
import numpy as np

from .ocr.base import OCRModelError, OCREngine
from .preprocess import CoordinateTransform
from .rules import address_structure, normalize, phone_field_shape
from .spatial import Candidate, has_explicit_address_label, has_explicit_phone_label
from .types import BoundingBox, FrameMeta, OCRToken


def _prefix(first: OCRToken, candidate: Candidate) -> tuple[str, str] | None:
    source = normalize(first.text)
    value = normalize(candidate.candidate_text)
    suffix = normalize(" ".join(token.text for token in candidate.tokens[1:]))
    if suffix:
        if not value.endswith(" " + suffix):
            return None
        value = value[:-(len(suffix) + 1)]
    if not value or source == value or not source.endswith(value):
        return None
    prefix = source[:-len(value)].rstrip(" :;")
    if has_explicit_address_label(prefix) or has_explicit_phone_label(prefix):
        return prefix, value
    return None


def has_inline_label(candidate: Candidate) -> bool:
    """Whether the first box visibly conjoins a known field label and its value."""
    return (candidate.label_relation and bool(candidate.tokens)
            and _prefix(candidate.tokens[0], candidate) is not None)


def _ink_column_cut(frame: np.ndarray, first: BoundingBox, prefix: str, text: str) -> int:
    crop = frame[first.y:first.y + first.height, first.x:first.x + first.width]
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    threshold, _ = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    border = np.concatenate((gray[0], gray[-1], gray[:, 0], gray[:, -1]))
    contrast = gray <= threshold if np.median(border) > threshold else gray > threshold
    occupancy = contrast.mean(axis=0)

    def weights(value: str) -> float:
        return sum(.45 if c in " iIl1.,:;!" else 1.22 if c in "mwMW" or ord(c) > 0x2E80
                   else 1 for c in value)

    fraction = weights(prefix + ": ") / max(1., weights(prefix + ": " + text))
    estimate = int(round(first.width * fraction))
    # OCR boxes can differ by a single vertical pixel across preprocessing
    # variants. A wider label-boundary search keeps the measured colon usable
    # when the shorter box clips one colon dot from component analysis.
    radius = max(1, min(round(first.height * 1.2), round(first.width * .14)))
    start = max(1, estimate - radius)
    stop = min(first.width - 1, estimate + radius)
    # A gutter is only a search anchor. It is never used as output geometry.
    # A printed colon often leaves two vertically aligned compact components.
    # Use that real separator to center the search away from blank spaces
    # inside either field; the independent reread still decides acceptance.
    _, _, bounds, centers = cv2.connectedComponentsWithStats(contrast.astype(np.uint8), connectivity=8)
    dots = [(int(x), int(w), float(cx), float(cy)) for (x, y, w, h, area), (cx, cy)
            in zip(bounds[1:], centers[1:]) if area >= 2 and 1 <= w <= .26 * first.height
            and 1 <= h <= .27 * first.height and start - first.height * .4 <= cx <= stop]
    pairs = []
    for x, w, cx, cy in dots:
        for other_x, other_w, other_cx, other_cy in dots:
            if abs(cx - other_cx) <= .12 * first.height and .12 * first.height <= other_cy - cy <= .72 * first.height:
                right = max(x + w, other_x + other_w)
                pairs.append((abs(right - estimate), right))
    if pairs:
        right = min(pairs)[1]
        start = min(first.width - 1, right + 1)
        stop = min(first.width - 1, right + max(2, round(.42 * first.height)))
        # Prefer the label side of the measured separator. Moving into the
        # next glyph would cut off a value prefix before OCR can verify it.
        estimate = start
    candidates = [(float(occupancy[x]) + .16 * abs(x - estimate) / radius, x)
                  for x in range(start, stop + 1) if occupancy[x] <= .28]
    cut = min(candidates)[1] if candidates else max(1, min(first.width - 1, estimate))
    return first.x + cut


def _canonical(text: str, phone: bool) -> str:
    value = normalize(text)
    if phone:
        return value.replace(" ", "")
    # Different OCR engines may tokenize adjacent Han glyphs with a space.
    # Leave all punctuation, digits, and non-Han word boundaries untouched.
    value = re.sub(r"(?<=[\u3400-\u4dbf\u4e00-\u9fff]) +(?=[\u3400-\u4dbf\u4e00-\u9fff])", "", value)
    # OCR engines commonly disagree only about whitespace adjacent to a
    # period or comma. Preserve every character and all actual word spaces.
    # Keep the semantic word boundary in the common house-number abbreviation
    # "No. 31". A crop may return "No." and "31" as separate tokens.
    value = re.sub(r"\bno\.\s*(?=\d)", "no. ", value, flags=re.I)
    return re.sub(r"\s*([,:])\s*", r"\1", value)


def _address_geometry_key(text: str) -> str:
    """Ignore OCR punctuation differences while preserving address word boundaries."""
    compact_punctuation = "".join(
        char if char.isalnum() or char.isspace() else " " for char in normalize(text)
    )
    return re.sub(r"\s+", " ", compact_punctuation).strip()


def _compact_address_ocr_equivalent(primary: str, reread: str) -> bool:
    """Allow one localized OCR glyph error only for compact address rows."""
    left = re.sub(r"\s+", "", normalize(primary))
    right = re.sub(r"\s+", "", normalize(reread))
    if left == right or re.findall(r"\d+", left) != re.findall(r"\d+", right):
        return left == right
    if len(left) == len(right):
        differences = [(a, b) for a, b in zip(left, right) if a != b]
        return len(differences) == 1 and set(differences[0]) == {"i", "l"}
    if abs(len(left) - len(right)) != 1:
        return False
    longer, shorter = (left, right) if len(left) > len(right) else (right, left)
    for index, char in enumerate(longer):
        if longer[:index] + longer[index + 1:] == shorter:
            return char in ".,;:()[]{}'\"-"
    return False


def _contains(outer: BoundingBox, inner: BoundingBox, tolerance: int = 0) -> bool:
    return (outer.x - tolerance <= inner.x and outer.y - tolerance <= inner.y
            and outer.x + outer.width + tolerance >= inner.x + inner.width
            and outer.y + outer.height + tolerance >= inner.y + inner.height)


def _quiet_cut(frame: np.ndarray, line: BoundingBox, cut: int) -> bool:
    """A padded left-edge OCR box is safe only in an actual blank source gap."""
    half = max(1, round(.055 * line.height))
    if not line.x + half <= cut <= line.x + line.width - 1 - half:
        return False
    strip = frame[line.y:line.y + line.height, cut-half:cut+half+1]
    gray = cv2.cvtColor(strip, cv2.COLOR_BGR2GRAY).astype(np.int16)
    row = frame[line.y:line.y + line.height, line.x:line.x + line.width]
    # Reject noisy or painted strips; equality to nearby background is
    # corroboration that the crop didn't begin on part of a glyph.
    source_gray = cv2.cvtColor(row, cv2.COLOR_BGR2GRAY)
    reference = np.median(source_gray)
    if np.max(np.abs(gray - reference)) > 5:
        return False
    threshold, _ = cv2.threshold(source_gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    border = np.concatenate((source_gray[0], source_gray[-1], source_gray[:, 0], source_gray[:, -1]))
    ink = source_gray <= threshold if np.median(border) > threshold else source_gray > threshold
    left = max(0, cut - half - line.x)
    right = min(line.width, cut + half + 1 - line.x)
    left_ink = np.count_nonzero(ink[:, :left])
    right_ink = np.count_nonzero(ink[:, right:])
    # A value-only OCR box may have no source text to the left of its first
    # glyph. Permit that measured edge case only at the crop's own left edge.
    left_edge = cut - line.x <= half + max(1, round(.2 * line.height))
    return bool(right_ink >= 2 and (left_ink >= 2 or left_edge))


def _source_has_ink(frame: np.ndarray, box: BoundingBox) -> bool:
    crop = frame[box.y:box.y + box.height, box.x:box.x + box.width]
    if crop.size == 0:
        return False
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    threshold, _ = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    border = np.concatenate((gray[0], gray[-1], gray[:, 0], gray[:, -1]))
    ink = gray <= threshold if np.median(border) > threshold else gray > threshold
    return int(ink.sum()) >= 6 and float(ink.mean()) <= .75


def localize_value(frame: np.ndarray, meta: FrameMeta, engine: OCREngine,
                   candidate: Candidate) -> BoundingBox | None:
    """Return one independently reread, complete narrower value box; otherwise nothing."""
    if not has_inline_label(candidate):
        return None
    first, *known = candidate.tokens
    prefix, piece = _prefix(first, candidate)
    phone = has_explicit_phone_label(prefix)
    if first.box.width < 12 or first.box.height < 5:
        return None
    # Only the first token has uncertain geometry. The remaining tokens
    # already describe the value directly in source pixels (including any
    # continuation rows). Do not require them all to OCR again in this crop.
    line = first.box
    padding = max(2, round(first.box.height * .28))
    # Include enough trailing blank space for OCR to see the final glyph in
    # a long one-box row. The output geometry still comes from matched value
    # tokens and must stop before this padded crop boundary.
    right_padding = max(4, round(first.box.height * .75))
    cut = _ink_column_cut(frame, first.box, prefix, piece)
    x0 = max(first.box.x + 1, cut - max(1, round(first.box.height * .10)))
    y0 = max(0, line.y - padding)
    x1 = min(meta.width, line.x + line.width + right_padding)
    y1 = min(meta.height, line.y + line.height + padding)
    result = _read_at(frame, meta, engine, candidate, known, prefix, piece, line, padding, x0, y0, x1, y1)
    if result is not None:
        return result
    # A skewed or long label can leave its final glyph inside the first crop.
    # Retry just beyond the estimated separator. The crop must still produce
    # a complete, exact ordered address/phone read before geometry is used.
    after_cut = min(line.x + line.width - 1,
                    max(line.x + 1, cut + max(1, round(first.box.height * .08))))
    retry_after_cut = (not phone and candidate.multiline) or (
        phone and candidate.confidence >= .90 and phone_field_shape(piece) is not None
    )
    if retry_after_cut and after_cut != x0 and after_cut < x1:
        result = _read_at(frame, meta, engine, candidate, known, prefix, piece, line,
                          padding, after_cut, y0, x1, y1)
        if result is not None:
            return result
    quiet_alternate = cut if _quiet_cut(frame, line, cut) else _earlier_quiet_cut(frame, line, cut)
    alternate = quiet_alternate
    if alternate is None:
        # With no corroborated separator, only retry the whole padded
        # original line. The match below still requires separate value OCR.
        alternate = max(0, line.x - padding)
    if alternate == x0:
        retry = None
    else:
        retry = _read_at(frame, meta, engine, candidate, known, prefix, piece, line, padding,
                         alternate, y0, x1, y1)
    if retry is not None:
        return retry
    # A source gutter can also occur inside a compact house-number field
    # ("No.31"), so a geometry-plausible but incomplete crop may still omit
    # the first value token. Make one final bounded reread from the original
    # line edge. Promotion still requires exact complete-value OCR and a
    # strictly smaller value-only source box.
    full_line_start = max(0, line.x - padding)
    if alternate != full_line_start and full_line_start != x0:
        full_read = _read_at(frame, meta, engine, candidate, known, prefix, piece,
                             line, padding, full_line_start, y0, x1, y1)
        if full_read is not None:
            return full_read
    # A high-confidence primary OCR read can retain the exact whole number
    # when a crop reread fragments or changes a digit. Use only a measured
    # source blank between the explicit label and value. The right edge comes
    # from the original token that contains only this complete field.
    if (phone and not known and candidate.confidence >= .90
            and phone_field_shape(piece) is not None and quiet_alternate is not None
            and 0 <= cut - quiet_alternate <= max(3, round(.35 * line.height))):
        right = min(meta.width, line.x + line.width)
        source_box = BoundingBox(quiet_alternate, line.y, right - quiet_alternate, line.height)
        if source_box.width < candidate.box.width and _source_has_ink(frame, source_box):
            return source_box
    return None


def _earlier_quiet_cut(frame: np.ndarray, line: BoundingBox, primary: int) -> int | None:
    """One distinct, earlier blank strip in the same field; not a box estimate."""
    # A long collapsed field label can put the first value glyph farther left
    # than the character-width estimate. Search up to 1.6 text-heights earlier
    # for an actual blank source strip. This only sets the crop. The returned
    # mask box still comes from exact, independently matched OCR tokens.
    lower = max(line.x + max(3, round(.12 * line.height)), primary - max(8, round(1.6 * line.height)))
    upper = primary - max(3, round(.16 * line.height))
    for cut in range(upper, lower - 1, -1):
        if _quiet_cut(frame, line, cut):
            return cut
    return None


def _same_separator_region(left: BoundingBox, right: BoundingBox) -> bool:
    overlap_x = min(left.x + left.width, right.x + right.width) - max(left.x, right.x)
    overlap_y = min(left.y + left.height, right.y + right.height) - max(left.y, right.y)
    return (left.x < right.x and overlap_x >= max(2, .10 * min(left.width, right.width))
            and overlap_y >= .65 * min(left.height, right.height))


def _read_at(frame: np.ndarray, meta: FrameMeta, engine: OCREngine, candidate: Candidate,
             known: list[OCRToken], prefix: str, piece: str, line: BoundingBox, padding: int,
             x0: int, y0: int, x1: int, y1: int) -> BoundingBox | None:
    if not (8 <= x1 - x0 <= .82 * meta.width and 5 <= y1 - y0 <= .35 * meta.height
            and (x1 - x0) <= 48 * (y1 - y0)):
        return None
    region = frame[y0:y1, x0:x1]
    h, w = region.shape[:2]
    scale = min(2., 1280 / max(h, w))
    size = (max(1, round(w * scale)), max(1, round(h * scale)))
    image = cv2.resize(region, size, interpolation=cv2.INTER_LINEAR)
    transform = CoordinateTransform(size[0] / w, size[1] / h, x0, y0)
    crop_meta = FrameMeta(meta.time_ms, image.shape[1], image.shape[0], meta.source_frame_index,
                          meta.rotation_applied, meta.source_pts_ms)
    try:
        reread = engine.read(image, crop_meta)
    except OCRModelError:
        return None
    if not reread or len(reread) > 12:
        return None
    entered: list[tuple[OCRToken, BoundingBox]] = []
    for token in sorted(reread, key=lambda item: item.box.x):
        box = transform.to_source(token.box, meta.width, meta.height)
        if (token.confidence >= .86 and _contains(line, box, padding)
                and abs(box.y + box.height / 2 - (line.y + line.height / 2)) <= .45 * line.height):
            entered.append((token, box))
    # Spaces inside a complete phone field may be split differently on
    # reread. Do not discard punctuation, reorder digits, or permit fuzzy
    # matches. Address word boundaries stay literal, with whitespace around
    # punctuation normalized by _canonical only.
    phone = has_explicit_phone_label(prefix)
    target = _canonical(piece, phone)
    # When the source OCR itself emitted a fully merged address token, allow
    # a bounded reread to restore whitespace while preserving every observed
    # letter, digit and punctuation mark. Values that already had word
    # boundaries continue to require those boundaries exactly.
    target_compact = not phone and not re.search(r"\s", piece)
    # The crop validates source geometry, not replacement wording. For address
    # geometry, require the full ordered letter/digit sequence while allowing
    # OCR to vary spaces and punctuation. Phone comparison stays digit-exact.
    target_key = (re.sub(r"\s+", "", target) if target_compact else target
                  if phone else _address_geometry_key(target))

    # Some crop reads recognize all phone digits but drop printed separators
    # or split digit groups into tokens. The complete high-confidence source
    # read remains authoritative for formatting. Accept geometry only when
    # the crop independently returns the exact ordered digit sequence, with
    # no letters or extra digits. Never repair, insert, or reorder digits.
    if (phone and not known and candidate.confidence >= .90 and phone_field_shape(piece)
            and entered):
        crop_phone = "".join(token.text for token, _ in entered)
        digits_match = (re.fullmatch(r"[0-9+().\-\s]+", crop_phone)
                        and not re.search(r"[+().\-]{2,}", crop_phone)
                        and re.sub(r"\D", "", crop_phone) == re.sub(r"\D", "", piece))
        contiguous = all(
            right.x - (left.x + left.width) <= 1.2 * line.height
            for (_, left), (_, right) in zip(entered, entered[1:])
        )
        if digits_match and contiguous:
            result = entered[0][1]
            for _, box in entered[1:]:
                result = result.union(box)
            if (result.x >= line.x + max(2, round(line.height * .3))
                    and (result.x > x0 or _quiet_cut(frame, line, x0))
                    and result.x + result.width < x1 and result.width < line.width):
                if result.y < line.y or result.y + result.height > line.y + line.height:
                    bounded = BoundingBox(result.x, line.y, result.width, line.height)
                    if not _source_has_ink(frame, bounded):
                        return None
                    result = bounded
                if (result.width * result.height < candidate.box.width * candidate.box.height
                        and result.y >= candidate.box.y - padding):
                    return result

    # A compact primary address can be split into nearby crop tokens or gain
    # one punctuation glyph during reread. Preserve the source text and use
    # only the independently recognized complete crop geometry. All digits,
    # address structure, and visible word content must still agree.
    if (not phone and not known and target_compact and candidate.confidence >= .90 and entered
            and address_structure(piece).credible):
        crop_text = "".join(token.text for token, _ in entered)
        if (_compact_address_ocr_equivalent(piece, crop_text)
                and address_structure(crop_text).credible):
            contiguous = all(
                right.x - (left.x + left.width) <= 1.2 * line.height
                for (_, left), (_, right) in zip(entered, entered[1:])
            )
            if contiguous:
                result = entered[0][1]
                for _, box in entered[1:]:
                    result = result.union(box)
                if (result.x >= line.x + max(2, round(line.height * .3))
                        and (result.x > x0 or _quiet_cut(frame, line, x0))
                        and result.x + result.width < x1 and result.width < line.width):
                    if result.y < line.y or result.y + result.height > line.y + line.height:
                        bounded = BoundingBox(result.x, line.y, result.width, line.height)
                        if not _source_has_ink(frame, bounded):
                            return None
                        result = bounded
                    if (result.width * result.height < candidate.box.width * candidate.box.height
                            and result.y >= candidate.box.y - padding):
                        return result

    for start in range(len(entered)):
        text = []
        union = entered[start][1]
        previous = union
        reconciled_separator = False
        for token, box in entered[start:start + 6]:
            if box.x - previous.x - previous.width > 1.2 * line.height:
                break
            prior_read = _canonical(" ".join(text), phone)
            fragment = _canonical(token.text, phone)
            if (phone and not reconciled_separator and prior_read.endswith("-") and fragment.startswith("-")
                    and len(fragment) > 1 and not target.startswith(prior_read + fragment)
                    and target.startswith(prior_read + fragment[1:])
                    and _same_separator_region(previous, box)):
                # Only a literal, duplicated hyphen can refer to the same
                # glyph in overlapping OCR tokens. Never repair digits.
                fragment = fragment[1:]
                reconciled_separator = True
            if (not phone and text and fragment and previous.x < box.x < previous.x + previous.width
                    and prior_read and prior_read[-1].isalnum() and fragment[0].isalnum()
                    and prior_read[-1].casefold() == fragment[0].casefold()):
                # OCR boxes can overlap on a shared edge glyph. Reconcile one
                # literally duplicated letter only if it remains a prefix of
                # the unchanged source OCR value.
                merged = [*text[:-1], text[-1] + fragment[1:]]
                merged_read = _canonical(" ".join(merged), False)
                if target_key.startswith(_address_geometry_key(merged_read)):
                    text[-1] += fragment[1:]
                    fragment = ""
            previous = box
            union = union.union(box)
            if fragment:
                text.append(fragment)
            read = _canonical(" ".join(text), phone)
            read_key = (re.sub(r"\s+", "", read) if target_compact else read
                        if phone else _address_geometry_key(read))
            if read_key != target_key:
                # A merged, high-confidence primary ADDRESS read can be
                # localized from a clean crop even when the second OCR pass
                # confuses a visually ambiguous letter (for example I/l).
                # The crop still has to independently read one complete,
                # structurally credible address with the exact same digit
                # sequence. This never applies to phones or repairs text.
                primary_compact = not re.search(r"\s", piece)
                primary_key = re.sub(r"\s+", "", normalize(piece))
                reread_key = re.sub(r"\s+", "", normalize(token.text))
                differences = [(left, right) for left, right in zip(primary_key, reread_key)
                               if left != right]
                if (not phone and primary_compact and not known and len(entered) == 1 and start == 0
                        and candidate.confidence >= .90 and token.confidence >= .86
                        and len(primary_key) == len(reread_key)
                        and len(differences) == 1 and set(differences[0]) == {"i", "l"}
                        and address_structure(piece).credible
                        and address_structure(token.text).credible
                        and re.findall(r"\d+", token.text) == re.findall(r"\d+", piece)):
                    result = box
                    if (result.x >= line.x + max(2, round(line.height * .3))
                            and (result.x > x0 or _quiet_cut(frame, line, x0))
                            and result.x + result.width < x1
                            and result.width < line.width):
                        if not known and (result.y < line.y
                                          or result.y + result.height > line.y + line.height):
                            bounded = BoundingBox(result.x, line.y, result.width, line.height)
                            if not _source_has_ink(frame, bounded):
                                return None
                            result = bounded
                        if (result.width * result.height < candidate.box.width * candidate.box.height
                                and result.y >= candidate.box.y - padding):
                            return result
                separator = "" if phone or not target_compact else " "
                if not target_key.startswith(read_key + separator):
                    break
                continue
            # Avoid promotion of merged-label boxes, partial last glyphs
            # touching the crop edge, and shrinking independently known words.
            if (union.x >= line.x + max(2, round(line.height * .3))
                    and (union.x > x0 or _quiet_cut(frame, line, x0))
                    and union.x + union.width < x1
                    and union.width < line.width):
                result = union
                for original in known:
                    result = result.union(original.box)
                if not known and (result.y < line.y
                                   or result.y + result.height > line.y + line.height):
                    # Crop OCR can inflate a row's height after upscaling. The
                    # original source token already covers this complete row,
                    # so retain its source-frame vertical extent while using
                    # the independently reread value's horizontal extent.
                    bounded = BoundingBox(result.x, line.y, result.width, line.height)
                    if not _source_has_ink(frame, bounded):
                        return None
                    result = bounded
                if (result.width < candidate.box.width
                        and result.width * result.height < candidate.box.width * candidate.box.height
                        and result.y >= candidate.box.y - padding):
                    return result
    return None
