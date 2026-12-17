"""Group source-coordinate OCR tokens without persisting their text."""
from __future__ import annotations

from dataclasses import dataclass
import re
from statistics import median

from .types import BoundingBox, OCRToken
from .rules import normalize

LABEL_PREFIX_RE = re.compile(
    r"^\s*((?:no\.?\s*)?(?:tel(?:ephone|efon)?|phone|contact|mobile|hubungi|hp|h/p|whatsapp|"
    r"delivery(?:\s+address)?|address|alamat|penerima|recipient|kediaman|residence|"
    r"order(?:\s*(?:id|no))?|pesanan|invois|invoice|reference|rujukan|ref))\b"
    r"(?:\s*[:;.]\s*(.*)|\s+(.+))?$",
    re.IGNORECASE,
)
ADDRESS_HINT_RE = re.compile(
    r"\b(?:no\.?\s*\d|unit\s*[a-z0-9-]|jalan|lorong|taman|kampung|bandar|blok|block|tingkat|lot\s*\d)"
)


def _split_label(text: str) -> tuple[str, str] | None:
    match = LABEL_PREFIX_RE.match(text)
    if not match:
        return None
    prefix = match.group(1).strip()
    tail = (match.group(2) if match.group(2) is not None else match.group(3) or "").strip()
    return prefix, tail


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


def group_tokens(tokens: list[OCRToken]) -> list[Candidate]:
    if not tokens:
        return []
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
            split = _split_label(token.text)
            if split is not None:
                # A label box can also contain the beginning of a value. Keep
                # that whole box for review even when OCR splits the rest.
                prefix, tail = split
                values = []
                previous = token
                for other in line[ti + 1:]:
                    gap = other.box.x - (previous.box.x + previous.box.width)
                    if gap > 4 * h or _split_label(other.text) is not None:
                        break
                    values.append(other)
                    previous = other
                if tail:
                    base = _candidate([token, *values], lines, li, token, 0)
                    value = " ".join([tail, *(v.text for v in values)])
                    candidates.append(Candidate(base.tokens, value, prefix + " " + base.context_text,
                                                base.box, base.confidence, 0, True))
                    continue
                if ti + 1 < len(line):
                    if values:
                        gap = values[0].box.x - (token.box.x + token.box.width)
                        candidates.append(_candidate(values, lines, li, token, max(0, gap) / h))
                    continue
                if li + 1 < len(lines):
                    nxt = lines[li + 1]
                    vertical = min(t.box.y for t in nxt) - (token.box.y + token.box.height)
                    aligned = abs(nxt[0].box.x - token.box.x) <= 4 * h
                    if vertical <= 1.8 * h and aligned:
                        candidates.append(_candidate(nxt, lines, li + 1, token, max(0, vertical) / h))
                continue
            if ti == 0 and not any(_split_label(t.text) is not None for t in line):
                candidates.append(_candidate(line, lines, li, None, None))
    # Joining nearby address lines retains all value-token boxes for the private hint.
    merged: list[Candidate] = []
    used: set[int] = set()
    for i, c in enumerate(candidates):
        if i in used:
            continue
        if ADDRESS_HINT_RE.search(normalize(c.candidate_text)):
            related = [c]
            for j in range(i + 1, min(i + 3, len(candidates))):
                nxt = candidates[j]
                if 0 <= nxt.box.y - (related[-1].box.y + related[-1].box.height) <= 1.8 * h and abs(nxt.box.x - c.box.x) <= 4 * h:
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
        if not any(candidate.box.iou(old.box) > .8 and normalize(candidate.candidate_text) == normalize(old.candidate_text)
                   for old in unique):
            unique.append(candidate)
    return unique


def _candidate(values: list[OCRToken], lines: list[list[OCRToken]], li: int, label: OCRToken | None, distance: float | None) -> Candidate:
    box = values[0].box
    for t in values[1:]:
        box = box.union(t.box)
    nearby = lines[max(0, li - 2):min(len(lines), li + 3)]
    context = " ".join(t.text for line in nearby for t in line if t not in values)
    return Candidate(values, " ".join(t.text for t in values), context, box,
                     min(t.confidence for t in values), distance, label is not None)
