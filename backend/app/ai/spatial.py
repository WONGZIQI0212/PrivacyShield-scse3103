"""Group source-coordinate OCR tokens without persisting their text."""
from __future__ import annotations

import re
from dataclasses import dataclass
import re
from statistics import median

from .types import BoundingBox, OCRToken
from .rules import (address_structure, chinese_label_prefix, cjk_address_component,
                    has_chinese_address_label, has_chinese_phone_label, normalize, phone_field_shape)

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
    field_label: str | None = None


_ADDRESS_LABEL = (
    r"(?:(?:(?:delivery|shipping|recipient)\s+location)|"
    r"(?:(?:sender|recipient|delivery|billing|shipping|return|residential|office|ship(?:[- ]to)?)\s+)?"
    r"(?:(?:street|mailing|postal)\s+)?address"
    r"|(?:ship[- ]to\s*/\s*)?alamat(?:(?:\s*(?:penerima|pengirim|penghantaran|rumah|pejabat|bil|pemulangan)){0,2}|(?:\s+(?:untuk|bagi)\s+(?:penerima|penghantaran))))"
)
_ADDRESS_LABEL_START = re.compile(r"^" + _ADDRESS_LABEL + r"\b")
_COLLAPSED_ADDRESS_LABELS = {
    "address", "deliveryaddress", "billingaddress", "shippingaddress",
    "returnaddress", "residentialaddress", "mailingaddress", "postaladdress", "recipientaddress",
    "streetaddress", "shiptoaddress", "shipto", "deliverylocation", "shippinglocation",
    "recipientlocation", "alamatsuratmenyurat",
    "alamatuntukpenerima", "alamatuntukpenghantaran", "alamatbagipenerima", "alamatbagipenghantaran",
}


def has_explicit_address_label(text: str) -> bool:
    """Whether spatial context starts with an actual address field, not a name or generic recipient."""
    label = normalize(text).strip(" :;：；")
    words = label.split()
    compact_prefixes = {re.sub(r"[\W_]+", "", " ".join(words[:count]))
                        for count in range(1, min(4, len(words)) + 1)}
    return bool(compact_prefixes & _COLLAPSED_ADDRESS_LABELS or _ADDRESS_LABEL_START.match(label)
                or _ADDRESS_LABEL_PREFIX_TYPO.fullmatch(label)
                or has_chinese_address_label(text))


_PHONE_LABEL = (
    r"(?:(?:sender|recipient|emergency|office|delivery)\s+|notif(?:y|ication)\s+(?:by|via)\s+)?"
    r"(?:(?:no\.?|nombor)\s+telefon|tel(?:ephone)?|phone|mobile(?:\s+(?:no\.?|number))?|"
    r"contact(?:\s+(?:no\.?|number))?|telefon(?:\s+bimbit)?|hubungi|whatsapp)"
    r"(?:\s+(?:penerima|pengirim))?"
)
_COLLAPSED_PHONE_LABELS = {
    "senderphone", "sendermobile", "sendertelephone", "sendertelefon",
    "recipientphone", "recipientmobile", "recipienttelephone", "recipienttelefon",
    "emergencyphone", "emergencymobile", "officephone", "officemobile",
    "contactnumber", "contactno", "mobileno", "mobilenumber", "recipientmobilenumber",
    "sendermobilenumber", "notifiedbyphone", "notifiedbymobile",
    "telefonpenerima", "telefonpengirim", "telefonbimbitpenerima",
    "telefonbimbitpengirim", "telefonbimbit", "nombortelefon",
    "nombortelefonpenerima", "nombortelefonpengirim", "recipienttel", "sendertel",
    "phoneno", "telefonnombor", "notel", "notelefon",
    "deliverycontactnumber", "deliverycontactno", "deliveryphone", "deliverymobile",
    "telephonefor", "telephonefordelivery", "mobilecontact", "phonecontact",
    "contactfordelivery", "telefonuntukpenghantaran", "telefonuntukpenerima",
    "telefonbagipenghantaran", "hubungipenerima",
}

def has_explicit_phone_label(text: str) -> bool:
    label = normalize(text).strip(" :;")
    words = label.split()
    compact_prefixes = {re.sub(r"[\W_]+", "", " ".join(words[:count]))
                        for count in range(1, min(4, len(words)) + 1)}
    return bool(re.fullmatch(_PHONE_LABEL, label) or compact_prefixes & _COLLAPSED_PHONE_LABELS
                or has_chinese_phone_label(label))


_FIELD = re.compile(
    r"^(?:" + _ADDRESS_LABEL + r"|" + _PHONE_LABEL + r"|(?:sender|recipient)\s+name|"
    r"penerima|recipient|order|invoice|invois|reference|rujukan|ref)\b"
)
_SHIPPING_FIELD = re.compile(
    r"^(?:service\s+type|routing\s+code|hub\s+code|payment|"
    r"cod|parcel\s+weight|dimensions|quantity|shipping\s+date|"
    r"tracking(?:\s*(?:id|no\.?|number|code))?|"
    r"id\s*jejak|jejak\s*(?:id|no\.?|nombor)|"
    r"waybill(?:\s*(?:id|no\.?|number))?|awb|barcode|serial|sku|"
    r"shipment\s+(?:ref(?:erence)?|id|no))\b"
)
_EXPLICIT_ADDRESS = re.compile(
    r"^" + _ADDRESS_LABEL +
    r"(?:\s*[:;\uff1a\uff1b]\s*|\s+(?=(?:no\.?|unit|lot|blok|block|jalan|lorong|persiaran|taman|kampung|\d+)\b))",
    re.I,
)
_ADDRESS_LABEL_PREFIX_TYPO = re.compile(
    r"^(?:(?:delivery|billing|shipping|mailing|recipient|residential|return)\s+)?(?:adress|addres)$", re.I,
)
_OCR_ADDRESS_LABEL = re.compile(
    r"^(?:(?:delivery|billing|shipping|mailing|recipient|residential|return)\s+)?"
    r"(?:adress|addres)\s*[:：]\s*(?=(?:no\.?|unit|lot|blok|block)\s*\d)", re.I,
)
_ADDRESS_LINE = re.compile(
    r"\b(?:jalan|lorong|persiaran|taman|kampung|blok|block|tingkat|level|lot|unit|"
    r"bandar|kuala|johor|selangor|penang|pulau pinang|perak|kedah|perlis|"
    r"melaka|pahang|terengganu|kelantan|sabah|sarawak|putrajaya|labuan|"
    r"negeri sembilan|malaysia|\d{5})\b|^no\.?\s*\d"
)
_STATE_POSTAL_LINE = re.compile(
    r"(?:johor|selangor|penang|pulau pinang|perak|kedah|perlis|melaka|pahang|"
    r"terengganu|kelantan|sabah|sarawak|putrajaya|labuan|negeri sembilan)\s*[0-9]{5}", re.I
)


def _field_boundary(token: OCRToken) -> bool:
    word = normalize(token.text)
    return bool(_FIELD.match(word) or _SHIPPING_FIELD.match(word) or _OCR_ADDRESS_LABEL.match(word)
                or chinese_label_prefix(token.text) or has_explicit_phone_label(token.text)
                or has_explicit_address_label(token.text))


def _inline_sensitive_parts(text: str) -> tuple[str, str] | None:
    """Split one OCR box only when an explicit field label leads a valid value."""
    match = re.match(r"^\s*([^:：]{2,48})\s*[:：]\s*(\S.*)$", text)
    options = [(match.group(1).strip(), match.group(2).strip())] if match else []
    if not match:
        # OCR often drops a colon after short labels. Try only whitespace
        # boundaries and require both a known label and a complete value shape.
        for boundary in re.finditer(r"\s+", text):
            label = text[:boundary.start()].strip(" .:;：；")
            value = text[boundary.end():].strip()
            if label and value:
                options.append((label, value))
    for label, value in options:
        if has_explicit_phone_label(label):
            digits = re.sub(r"[^0-9]", "", normalize(value))
            if (phone_field_shape(value) is not None
                    or (re.fullmatch(r"[0-9+() .-]+", value) and 9 <= len(digits) <= 13)):
                return label, value
        if has_explicit_address_label(label) and address_structure(value).potential:
            return label, value
    return None


def _address_line(text: str) -> bool:
    return bool(_ADDRESS_LINE.search(normalize(text)) or cjk_address_component(text)
                or address_structure(text).credible
                or _STATE_POSTAL_LINE.search(normalize(text))
                or
                (re.search(r"[\u3400-\u9fff]", text) and address_structure(text).potential))


def _extended_field_values(label: OCRToken, remaining: list[OCRToken], h: float) -> list[OCRToken]:
    """Allow a distant same-row value only when its complete structure is explicit."""
    phone = has_explicit_phone_label(label.text)
    address = has_explicit_address_label(label.text)
    if not phone and not address:
        return []
    values: list[OCRToken] = []
    previous = label
    for token in remaining:
        if _field_boundary(token):
            break
        gap = token.box.x - (previous.box.x + previous.box.width)
        # Large label/value gutters occur in two-column carrier layouts.
        # Keep the search bounded, and accept a distant token only after the
        # complete phone shape or credible address structure is present.
        if gap > (14.0 if not values else 4.0) * h:
            break
        values.append(token)
        text = " ".join(item.text for item in values)
        if ((phone and phone_field_shape(text) is not None)
                or (address and address_structure(text).credible)):
            return values
        if len(values) >= 4:
            break
        previous = token
    return []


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
            inline = None if recovered_address else _inline_sensitive_parts(token.text)
            if inline is not None:
                label_text, value_text = inline
                candidates.append(Candidate([token], value_text, label_text, token.box,
                                            token.confidence, 0, True,
                                            field_label=label_text))
                continue
            chinese_field = chinese_label_prefix(token.text)
            if (_FIELD.match(word) or recovered_address or chinese_field
                    or has_explicit_phone_label(token.text)
                    or has_explicit_address_label(token.text)):
                # A label box can also contain the beginning of a value. Keep
                # that whole box for review even when OCR splits the rest.
                fields = re.split(r"[:\uff1a]", token.text, maxsplit=1)
                tail = fields[1] if len(fields) > 1 else ""
                explicit_address = recovered_address or _EXPLICIT_ADDRESS.match(token.text.lstrip())
                context_label = token
                if chinese_field:
                    label_text, tail = chinese_field
                    context_label = OCRToken(token.token_id, label_text, token.confidence, token.box,
                                             token.frame, token.engine)
                elif explicit_address:
                    label_end = explicit_address.end()
                    stripped = token.text.lstrip()
                    tail = stripped[label_end:]
                    label_text = "Address" if recovered_address else stripped[:label_end].strip(" :;：；")
                    context_label = OCRToken(token.token_id, label_text,
                                             token.confidence, token.box, token.frame, token.engine)
                values = []
                previous = token
                if not tail.strip():
                    values = _extended_field_values(context_label, line[ti + 1:], h)
                if not values:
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
                                                base.box, base.confidence, 0, True,
                                                field_label=base.field_label))
                    continue
                if values:
                    gap = values[0].box.x - (token.box.x + token.box.width)
                    candidates.append(_candidate(values, context_label, max(0, gap) / h, lines, li, h))
                    continue
                # A label with no value to its right can still own an
                # aligned value below it, even when another labelled field
                # occupies the right column on the label's line.
                if ti + 1 < len(line) and not has_explicit_address_label(token.text):
                    continue
                if li + 1 < len(lines):
                    nxt = _line_run(lines[li + 1], h)
                    if not nxt:
                        continue
                    vertical = min(t.box.y for t in nxt) - (token.box.y + token.box.height)
                    aligned = abs(nxt[0].box.x - token.box.x) <= 4 * h
                    address_label = has_explicit_address_label(token.text)
                    if address_label:
                        aligned = abs(nxt[0].box.x - token.box.x) <= 2 * h
                        # Do not inherit a neighboring column's address just
                        # because the explicit label has no inline value.
                        right_boundary = next(
                            (other.box.x for other in line[ti + 1:] if _field_boundary(other)), None
                        )
                        if right_boundary is not None:
                            nxt = [other for other in nxt if other.box.x < right_boundary]
                        aligned = aligned and bool(nxt)
                        if nxt:
                            # A compact first address row can contain only a unit
                            # locator (for example, "UnitC-18"). Attach adjacent
                            # aligned continuation rows only when their combined
                            # structure becomes a credible address. Keep the
                            # search bounded and stop at another field label.
                            address_values = list(nxt)
                            combined = " ".join(other.text for other in address_values)
                            for later in lines[li + 2:li + 4]:
                                continuation = _line_run(later, h)
                                if (not continuation or _field_boundary(continuation[0])
                                        or abs(continuation[0].box.x - nxt[0].box.x) > 2 * h
                                        or not _address_line(" ".join(t.text for t in continuation))):
                                    break
                                row_gap = min(t.box.y for t in continuation) - max(
                                    t.box.y + t.box.height for t in address_values
                                )
                                if row_gap > 1.8 * h:
                                    break
                                address_values.extend(continuation)
                                combined = " ".join(other.text for other in address_values)
                            if address_values and (_address_line(combined) or address_structure(combined).credible):
                                nxt = address_values
                            else:
                                aligned = False
                    if vertical <= 1.8 * h and aligned:
                        candidates.append(_candidate(nxt, context_label, max(0, vertical) / h, lines, li + 1, h))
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
        if _address_line(c.candidate_text) and not phone_field_shape(c.candidate_text):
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
                overlap = min(c.box.x + c.box.width, nxt.box.x + nxt.box.width) - max(c.box.x, nxt.box.x)
                # Inline first rows can include the label in the original
                # OCR line box, while the next row correctly starts at its
                # indented value column. Require real horizontal overlap
                # and a start on the same side of the first row, not just a
                # loose distance or an arbitrary global column index.
                indented_value = (
                    c.label_relation and c.box.x < nxt.box.x <= c.box.x + .65 * c.box.width
                    and overlap >= .60 * min(c.box.width, nxt.box.width)
                )
                if abs(nxt.box.x - c.box.x) > 2 * h and not indented_value:
                    continue
                if nxt.label_relation and next_line:
                    break
                if (j not in used and not nxt.label_relation and next_line
                        and _address_line(nxt.candidate_text)):
                    if c.label_relation:
                        # A same-row OCR run may include a distant second
                        # column even though it starts at the correct x.
                        right = max(part.box.x + part.box.width for part in related)
                        aligned_tokens = [token for token in nxt.tokens if token.box.x <= right + h]
                        if not aligned_tokens:
                            continue
                        if len(aligned_tokens) != len(nxt.tokens):
                            nxt = _candidate(aligned_tokens, None, None, [], 0, h)
                            if not _address_line(nxt.candidate_text):
                                continue
                    related.append(nxt)
                    used.add(j)
            if len(related) > 1:
                value_tokens = [t for part in related for t in part.tokens]
                box = value_tokens[0].box
                for t in value_tokens[1:]:
                    box = box.union(t.box)
                merged.append(Candidate(value_tokens, " ".join(x.candidate_text for x in related), c.context_text,
                                        box, min(t.confidence for t in value_tokens), c.distance_normalized,
                                        c.label_relation, True, c.field_label))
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
            vertical_gap = max(other.box.y - box.y - box.height, box.y - other.box.y - other.box.height, 0)
            related = abs(other.box.x - box.x) <= h and vertical_gap <= 1.8 * h
            if related and _address_line(other.text):
                neighbors.append(other.text)
    field_label = re.split(r"[:：]", label.text, maxsplit=1)[0] if label else None
    context = " ".join(([field_label] if field_label else []) + neighbors)
    centers = [t.box.y + t.box.height / 2 for t in values]
    multiline = bool(centers and max(centers) - min(centers) > .6 * h)
    return Candidate(values, " ".join(t.text for t in values), context, box,
                     min(t.confidence for t in values), distance, label is not None,
                     multiline=multiline, field_label=field_label)
