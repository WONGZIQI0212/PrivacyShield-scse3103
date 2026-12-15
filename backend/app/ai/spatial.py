"""Group source-coordinate OCR tokens without persisting their text."""
from __future__ import annotations

import re
from dataclasses import dataclass
from statistics import median

from .types import BoundingBox, OCRToken
from .rules import normalize


@dataclass(frozen=True)
class Candidate:
    tokens: list[OCRToken]
    candidate_text: str
    context_text: str
    box: BoundingBox
    confidence: float
    distance_normalized: float | None
    label_relation: bool
    multiline: bool = False


_FIELD = re.compile(
    r"^(?:(?:sender|recipient)\s+(?:name|address|phone|contact)|delivery\s+address|"
    r"tel|phone|contact|telefon|hubungi|address|alamat|penerima|recipient|"
    r"order|invoice|invois|reference|rujukan|ref)\b"
)
_SHIPPING_FIELD = re.compile(
    r"^(?:service\s+type|routing\s+code|hub\s+code|payment|"
    r"cod|parcel\s+weight|dimensions|quantity|shipping\s+date|tracking\s+no)\b"
)
_EXPLICIT_ADDRESS = re.compile(
    r"^(?:(?:sender|recipient|delivery)\s+address|address|alamat(?:\s+penerima)?)"
    r"(?:\s*[:;：；]\s*|\s+(?=(?:no\.?|unit|lot|blok|block|jalan|lorong|taman|kampung|\d+)\b))",
    re.I,
)
_OCR_ADDRESS_LABEL = re.compile(
    r"^adress\s*[:：]\s*(?=(?:no\.?|unit|lot|blok|block)\s*\d)", re.I,
)
_ADDRESS_LINE = re.compile(
    r"\b(?:jalan|lorong|taman|kampung|blok|block|tingkat|level|lot|unit|"
    r"bandar|kuala|johor|selangor|penang|pulau pinang|perak|kedah|perlis|"
    r"melaka|pahang|terengganu|kelantan|sabah|sarawak|putrajaya|labuan|"
    r"negeri sembilan|malaysia|\d{5})\b|^no\.?\s*\d"
)


def _field_boundary(token: OCRToken) -> bool:
    word = normalize(token.text)
    return bool(_FIELD.match(word) or _SHIPPING_FIELD.match(word) or _OCR_ADDRESS_LABEL.match(word))


def _line_run(line: list[OCRToken], h: float) -> list[OCRToken]:
    result: list[OCRToken] = []
    for token in line:
        if _field_boundary(token) or (result and token.box.x - result[-1].box.x - result[-1].box.width > 4 * h):
            break
        result.append(token)
    return result


def group_tokens(tokens: list[OCRToken]) -> list[Candidate]:
    if not tokens:
        return []
    # Alternate preprocess/line reads can overlap. Keep the highest-confidence
    # copy only when both the OCR text and the source region agree.
    distinct: list[OCRToken] = []
    for token in sorted(tokens, key=lambda item: -item.confidence):
        if not any(normalize(token.text) == normalize(old.text) and token.box.iou(old.box) > .8
                   for old in distinct):
            distinct.append(token)
    tokens = distinct
    heights = [t.box.height for t in tokens]
    h = median(heights)
    lines: list[list[OCRToken]] = []
    for token in sorted(tokens, key=lambda t: (t.box.y + t.box.height / 2, t.box.x)):
        center = token.box.y + token.box.height / 2
        placed = False
        for line in lines:
            ref = median([t.box.y + t.box.height / 2 for t in line])
            overlap = max(0, min(token.box.y + token.box.height, max(t.box.y + t.box.height for t in line)) - max(token.box.y, min(t.box.y for t in line)))
            if abs(center - ref) <= .6 * h and overlap >= .3 * min(token.box.height, h):
                line.append(token)
                placed = True
                break
        if not placed:
            lines.append([token])
    lines = [sorted(line, key=lambda t: t.box.x) for line in lines]
    lines.sort(key=lambda line: min(t.box.y for t in line))
    candidates: list[Candidate] = []
    for li, line in enumerate(lines):
        for ti, token in enumerate(line):
            word = normalize(token.text)
            shipping = _SHIPPING_FIELD.match(word)
            if shipping:
                # A line-oriented engine may join two different fields in one
                # box. Keep such a token for conservative review rather than
                # silently dropping a visibly labelled sensitive field.
                if re.search(r"\b(?:phone|tel|telefon|address|alamat|contact)\s*:", word[shipping.end():]):
                    candidates.append(_candidate([token], None, None, lines, li, h))
                continue
            recovered_address = _OCR_ADDRESS_LABEL.match(token.text.lstrip())
            if _FIELD.match(word) or recovered_address:
                # A label box can also contain the beginning of a value. Keep
                # that whole box for review even when OCR splits the rest.
                _, _, tail = token.text.partition(":")
                explicit_address = recovered_address or _EXPLICIT_ADDRESS.match(token.text.lstrip())
                context_label = token
                if explicit_address:
                    label_end = explicit_address.end()
                    stripped = token.text.lstrip()
                    tail = stripped[label_end:]
                    label_text = "Address" if recovered_address else stripped[:label_end].strip(" :;：；")
                    context_label = OCRToken(token.token_id, label_text,
                                             token.confidence, token.box, token.frame, token.engine)
                values = []
                previous = token
                for other in line[ti + 1:]:
                    gap = other.box.x - (previous.box.x + previous.box.width)
                    if gap > 4 * h or _field_boundary(other):
                        break
                    values.append(other)
                    previous = other
                if tail.strip():
                    base = _candidate([token, *values], context_label, 0, lines, li, h)
                    value = " ".join([tail.strip(), *(v.text for v in values)])
                    candidates.append(Candidate(base.tokens, value, base.context_text,
                                                base.box, base.confidence, 0, True))
                    continue
                if ti + 1 < len(line):
                    if values:
                        gap = values[0].box.x - (token.box.x + token.box.width)
                        candidates.append(_candidate(values, token, max(0, gap) / h, lines, li, h))
                    continue
                if li + 1 < len(lines):
                    nxt = _line_run(lines[li + 1], h)
                    if not nxt:
                        continue
                    vertical = min(t.box.y for t in nxt) - (token.box.y + token.box.height)
                    aligned = abs(nxt[0].box.x - token.box.x) <= 4 * h
                    if vertical <= 1.8 * h and aligned:
                        candidates.append(_candidate(nxt, token, max(0, vertical) / h, lines, li + 1, h))
                continue
            if ti == 0:
                run = _line_run(line, h)
                if run:
                    candidates.append(_candidate(run, None, None, lines, li, h))
    # Joining nearby address lines retains all value-token boxes for the private hint.
    merged: list[Candidate] = []
    used: set[int] = set()
    for i, c in enumerate(candidates):
        if i in used:
            continue
        if _ADDRESS_LINE.search(normalize(c.candidate_text)):
            related = [c]
            for j in range(i + 1, len(candidates)):
                nxt = candidates[j]
                prior = related[-1].box
                gap = nxt.box.y - (prior.y + prior.height)
                center_delta = nxt.box.y + nxt.box.height / 2 - (prior.y + prior.height / 2)
                # Slanted labels may have overlapping AABBs although their
                # OCR lines are distinct. Require downward center progress
                # plus limited overlap, rather than insisting on a blank gap.
                next_line = center_delta > .6 * h and gap >= -.5 * h
                if gap > 1.8 * h or len(related) >= 4:
                    break
                if abs(nxt.box.x - c.box.x) > 2 * h:
                    continue
                if nxt.label_relation and next_line:
                    break
                if (j not in used and not nxt.label_relation and next_line
                        and _ADDRESS_LINE.search(normalize(nxt.candidate_text))):
                    if c.label_relation:
                        # A same-row OCR run may include a distant second
                        # column even though it starts at the correct x.
                        right = max(part.box.x + part.box.width for part in related)
                        aligned_tokens = [token for token in nxt.tokens if token.box.x <= right + h]
                        if not aligned_tokens:
                            continue
                        if len(aligned_tokens) != len(nxt.tokens):
                            nxt = _candidate(aligned_tokens, None, None, [], 0, h)
                            if not _ADDRESS_LINE.search(normalize(nxt.candidate_text)):
                                continue
                    related.append(nxt)
                    used.add(j)
            if len(related) > 1:
                value_tokens = [t for part in related for t in part.tokens]
                box = value_tokens[0].box
                for t in value_tokens[1:]:
                    box = box.union(t.box)
                merged.append(Candidate(value_tokens, " ".join(x.candidate_text for x in related), c.context_text,
                                        box, min(t.confidence for t in value_tokens), c.distance_normalized, c.label_relation, True))
                continue
        merged.append(c)
    unique: list[Candidate] = []
    for candidate in merged:
        if not candidate.label_relation and any(
            parent.label_relation and set(candidate.tokens) <= set(parent.tokens)
            for parent in merged
        ):
            continue
        if not any(candidate.box.iou(old.box) > .8 and normalize(candidate.candidate_text) == normalize(old.candidate_text)
                   for old in unique):
            unique.append(candidate)
    return unique


def _candidate(values: list[OCRToken], label: OCRToken | None, distance: float | None,
               lines: list[list[OCRToken]], li: int, h: float) -> Candidate:
    box = values[0].box
    for t in values[1:]:
        box = box.union(t.box)
    # Retain nearby aligned OCR as context, but never borrow another
    # explicit field's label. Stop at unrelated document fields or footers.
    neighbors = []
    for line in lines[max(0, li - 2):li + 3]:
        for other in line:
            if other in values or other == label or _field_boundary(other):
                continue
            related = abs(other.box.x - box.x) <= h
            if related and _ADDRESS_LINE.search(normalize(other.text)):
                neighbors.append(other.text)
    context = " ".join(([label.text.partition(":")[0]] if label else []) + neighbors)
    return Candidate(values, " ".join(t.text for t in values), context, box,
                     min(t.confidence for t in values), distance, label is not None)
