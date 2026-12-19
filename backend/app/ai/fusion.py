"""Single Python adapter for P3. Private hints never enter browser DTOs."""
from __future__ import annotations

import os
import re
from dataclasses import replace
from pathlib import Path
from time import perf_counter
import numpy as np

from .ml.features import make_observation
from .ml.infer import ModelUnavailable, load_model, predict
from .preprocess import choose_variants, prepare_frame, validate_frame
from .rules import (address_structure, evidence, has_chinese_address_label,
                    has_chinese_phone_label, has_explicit_foreign_address, is_bare_postcode,
                    is_malaysian_cjk_address, load_rules, normalize, phone_field_shape,
                    localized_chinese_field, rule_decision)
from .spatial import (Candidate, group_tokens, has_explicit_address_label,
                      has_explicit_phone_label)
from .types import AssociationHint, BoundingBox, Detection, Evidence, FrameMeta, OCRToken, ScanMetadata, ScanResult, new_id

METHODS = {"format_only", "rules", "ml_only", "hybrid"}
OCR_CONFIDENCE_FLOOR = .45
MODEL_SUPPORT_FLOOR = .70
MODEL_MARGIN_FLOOR = .15
ANCHORED_OCR_FLOOR = .75
ANCHORED_AGREEMENT = "independent structure and explicit field"
SENSITIVE = {"PHONE", "ADDRESS"}
PHONE_CUES = {"CUE_PHONE_EN", "CUE_TELEFON_MS"}
HARD_NEGATIVE_FIELDS = {"NEGATIVE_ORDER_ID", "NEGATIVE_INVOICE", "NEGATIVE_REFERENCE"}
CONTEXT_NEGATIVES = HARD_NEGATIVE_FIELDS | {"NEGATIVE_PRICE", "NEGATIVE_DATE"}
STRUCTURED_FIELD_CONFIRMATION = "explicit field, validated value structure and geometry"


def _candidate_context(candidate: Candidate) -> str:
    context = candidate.context_text
    if candidate.label_relation and candidate.field_label:
        if normalize(candidate.field_label) not in normalize(context):
            context = f"{candidate.field_label} {context}".strip()
    return context


def ai_versions() -> dict[str, str]:
    return {"rules": load_rules()["version"], "features": "features_v1", "fusion": "fusion_v10", "model": "lr_my_v1"}


def _decide(candidate: Candidate, method: str, model_dir: Path, score_observer=None, *,
            verified_value: bool = False, require_value_geometry: bool = False
            ) -> tuple[str, str | None, float, list[Evidence], str | None]:
    # `field_label` is the result of spatial association. Keep that scoped
    # label in the same inference context as nearby OCR so rules and the
    # trained feature path can actually use the association.
    context_text = _candidate_context(candidate)
    rule, ev = rule_decision(candidate.candidate_text, context_text, method == "format_only")
    if candidate.label_relation:
        ev.append(Evidence("SPATIAL_LABEL_VALUE", "moderate", "positive", "nearby label"))
    if candidate.multiline:
        ev.append(Evidence("MULTILINE_ADDRESS", "moderate", "positive", "adjacent lines"))
    if candidate.confidence < OCR_CONFIDENCE_FLOOR:
        ev.append(Evidence("OCR_LOW_CONFIDENCE", "strong", "uncertainty", "low OCR score"))
    if method in {"format_only", "rules"}:
        category = rule
        if candidate.confidence < OCR_CONFIDENCE_FLOOR and category in {"PHONE", "ADDRESS"}:
            category = "UNCERTAIN"
        return category, rule if category == "UNCERTAIN" and rule in {"PHONE", "ADDRESS"} else category if category in {"PHONE", "ADDRESS"} else None, candidate.confidence, ev, None
    observation = make_observation(candidate.candidate_text, context_text, candidate.confidence, candidate.distance_normalized)
    scores, version = predict(observation, model_dir)
    if score_observer is not None:
        score_observer(candidate.box, scores.copy())
    ordered = sorted(scores, key=scores.get, reverse=True)
    top, margin = ordered[0], scores[ordered[0]] - scores[ordered[1]]
    if method == "ml_only":
        supported = (scores[top] >= MODEL_SUPPORT_FLOOR and margin >= MODEL_MARGIN_FLOOR
                     and candidate.confidence >= OCR_CONFIDENCE_FLOOR)
        category = top if supported else "UNCERTAIN"
        return category, top if top in {"PHONE", "ADDRESS"} else None, scores[top], ev, version
    codes = {item.code for item in ev}
    zh_phone = candidate.label_relation and has_chinese_phone_label(context_text)
    zh_address = candidate.label_relation and has_chinese_address_label(context_text)
    phone_cue = bool(codes & PHONE_CUES) or zh_phone
    address_cue = bool(codes & ADDRESS_CUES) or zh_address
    hard_negative = bool(codes & HARD_NEGATIVE_FIELDS)
    public = "PUBLIC_LOCATION" in codes
    proposed = rule if rule in SENSITIVE else top if top in SENSITIVE else None
    shape = phone_field_shape(candidate.candidate_text)
    structure = address_structure(candidate.candidate_text)
    credible_address = structure.credible or (zh_address and is_malaysian_cjk_address(candidate.candidate_text))

    if candidate.confidence < OCR_CONFIDENCE_FLOOR:
        return "UNCERTAIN", proposed, scores[top], ev, version
    # A locally bound field meaning supersedes an isolated number's learned
    # shape, even when its model scores are close. Opposing positive cues
    # keep the value reviewable instead of suppressing a potentially private field.
    if hard_negative:
        if phone_cue or address_cue:
            ev.append(Evidence("RULE_ML_CONFLICT", "strong", "uncertainty", "opposing field cues"))
            return "UNCERTAIN", proposed, scores[top], ev, version
        if top in SENSITIVE:
            ev.append(Evidence("RULE_ML_CONFLICT", "strong", "negative", "negative field"))
        return "NON_SENSITIVE", None, scores[top], ev, version
    if public and not (phone_cue or address_cue):
        return "NON_SENSITIVE", None, scores[top], ev, version
    if not phone_cue and (address_cue or top == "ADDRESS") and has_explicit_foreign_address(candidate.candidate_text):
        if structure.potential or "ADDRESS_COMPONENT_MY" in codes:
            ev.append(Evidence("RULE_ML_CONFLICT", "strong", "uncertainty", "non-Malaysian jurisdiction cue"))
            return "UNCERTAIN", "ADDRESS", scores[top], ev, version
        return "NON_SENSITIVE", None, scores[top], ev, version
    if is_bare_postcode(candidate.candidate_text) and not (phone_cue or address_cue):
        if candidate.confidence >= ANCHORED_OCR_FLOOR:
            return "NON_SENSITIVE", None, scores[top], ev, version
        return "UNCERTAIN", None, scores[top], ev, version

    # The frozen EN/MS model is not independent evidence for a CJK form.
    # An explicit scope-checked rule can confirm only once the source value
    # itself has been localized; on conflict or doubt keep review, not a
    # misleading model certainty or a discarded sensitive candidate.
    zh_field = (localized_chinese_field(candidate.candidate_text, candidate.field_label or context_text)
                if candidate.label_relation else None)
    if zh_field is not None:
        if (verified_value and candidate.confidence >= ANCHORED_OCR_FLOOR
                and not public and not codes & CONTEXT_NEGATIVES
                and not (phone_cue and address_cue)):
            ev.append(Evidence("SPATIAL_LABEL_VALUE", "strong", "positive", "localized scope-checked field"))
            return zh_field, zh_field, candidate.confidence, ev, version
        return "UNCERTAIN", zh_field, scores[top], ev, version

    # A complete, independently localized Malaysian value in an explicit
    # field is stronger evidence than a synthetic-context model disagreement.
    # The source read must be exact, high-confidence and geometry-verified
    # before the scan path can promote it to an automatic category.
    anchored_field = (
        candidate.label_relation and candidate.distance_normalized is not None
        and candidate.confidence >= ANCHORED_OCR_FLOOR
        and not public and not codes & CONTEXT_NEGATIVES
        and not (phone_cue and address_cue)
    )
    if anchored_field and verified_value and top != rule:
        # A weak background score can be superseded by an exact explicit field
        # plus an independently verified value shape and source-frame extent.
        # A competing sensitive class remains review-only.
        if (phone_cue and shape is not None and not address_cue
                and top in {"PHONE", "NON_SENSITIVE"}
                and (top == "PHONE" or scores["NON_SENSITIVE"] < MODEL_SUPPORT_FLOOR)):
            ev.append(Evidence("SPATIAL_LABEL_VALUE", "strong", "positive",
                               STRUCTURED_FIELD_CONFIRMATION))
            return "PHONE", "PHONE", scores[top], ev, version
        if (address_cue and credible_address and not phone_cue
                and top in {"ADDRESS", "NON_SENSITIVE"}
                and (top == "ADDRESS" or scores["NON_SENSITIVE"] < MODEL_SUPPORT_FLOOR)):
            ev.append(Evidence("SPATIAL_LABEL_VALUE", "strong", "positive",
                               STRUCTURED_FIELD_CONFIRMATION))
            return "ADDRESS", "ADDRESS", scores[top], ev, version
    if (anchored_field and top != rule and rule == "PHONE" and phone_cue and shape is not None
            and not address_cue):
        ev.append(Evidence("RULE_ML_CONFLICT", "strong", "uncertainty", "rule and model differ"))
        return "UNCERTAIN", "PHONE", scores[top], ev, version
    if (anchored_field and top != rule and rule == "ADDRESS" and address_cue and credible_address
            and not phone_cue):
        ev.append(Evidence("RULE_ML_CONFLICT", "strong", "uncertainty", "rule and model differ"))
        return "UNCERTAIN", "ADDRESS", scores[top], ev, version

    if rule in SENSITIVE and top == rule and margin >= MODEL_MARGIN_FLOOR and scores[top] >= MODEL_SUPPORT_FLOOR:
        # Isolated, unpunctuated digits do not convey that the value is a
        # phone number rather than a differently labelled identifier.
        if rule == "PHONE" and not phone_cue and re.fullmatch(r"[0-9]+", normalize(candidate.candidate_text)):
            return "UNCERTAIN", "PHONE", scores[top], ev, version
        if require_value_geometry and candidate.label_relation and not verified_value:
            return "UNCERTAIN", rule, scores[top], ev, version
        ev.append(Evidence("RULE_ML_AGREEMENT", "strong", "positive", "rule and model agree"))
        return rule, rule, scores[top], ev, version

    # A narrow, explainable agreement lane uses stronger symbolic evidence
    # in lieu of the generic ML margin. Top and runner-up must agree with
    # sensitive class versus background, not two competing private classes.
    # Nothing here treats the model score as a calibrated probability.
    supported_anchor = (
        rule in SENSITIVE and top == rule and ordered[1] == "NON_SENSITIVE"
        and scores[top] > scores[ordered[1]]
        and candidate.confidence >= ANCHORED_OCR_FLOOR
        and candidate.label_relation and candidate.distance_normalized is not None
        and not public and not codes & CONTEXT_NEGATIVES
    )
    if supported_anchor and top == "PHONE" and phone_cue and shape is not None and not address_cue:
        if not verified_value:
            return "UNCERTAIN", "PHONE", scores[top], ev, version
        ev.append(Evidence("SPATIAL_LABEL_VALUE", "strong", "positive",
                           STRUCTURED_FIELD_CONFIRMATION))
        return "PHONE", "PHONE", scores[top], ev, version
    if (supported_anchor and top == "ADDRESS" and not phone_cue and credible_address
            and (has_explicit_address_label(context_text) or zh_address)):
        ev.append(Evidence("RULE_ML_AGREEMENT", "moderate", "positive", ANCHORED_AGREEMENT))
        # Preserve a conservative proposal on unresolved localized
        # geometry, including multiline fields with competing OCR rows.
        if require_value_geometry and not verified_value:
            return "UNCERTAIN", "ADDRESS", scores[top], ev, version
        return rule, rule, scores[top], ev, version

    if margin < MODEL_MARGIN_FLOOR:
        return "UNCERTAIN", proposed, scores[top], ev, version
    if rule in SENSITIVE:
        if top != rule:
            ev.append(Evidence("RULE_ML_CONFLICT", "strong", "uncertainty", "rule and model differ"))
        return "UNCERTAIN", rule, scores[top], ev, version
    if rule == "UNCERTAIN":
        return "UNCERTAIN", top if top in SENSITIVE else None, scores[top], ev, version
    if top in SENSITIVE and scores[top] >= MODEL_SUPPORT_FLOOR and candidate.label_relation:
        if (top == "PHONE" and shape is None) or (top == "ADDRESS" and (not credible_address or public)):
            ev.append(Evidence("RULE_ML_CONFLICT", "strong", "uncertainty", "value structure uncorroborated"))
            return "UNCERTAIN", top, scores[top], ev, version
        if require_value_geometry and not verified_value:
            return "UNCERTAIN", top, scores[top], ev, version
        ev.append(Evidence("ML_SUPPORT", "moderate", "positive", "model with spatial relation"))
        return top, top, scores[top], ev, version
    return "NON_SENSITIVE", None, scores[top], ev, version


def _address_review_box(candidate: Candidate, frame: FrameMeta, category: str,
                        proposed: str | None, evidence_items: list[Evidence]) -> BoundingBox:
    """Use the same bounded review extent when structural evidence upgrades an address."""
    box = candidate.box
    anchored = any(item.code == "RULE_ML_AGREEMENT" and item.detail == ANCHORED_AGREEMENT
                   or item.code == "SPATIAL_LABEL_VALUE"
                   and item.detail == STRUCTURED_FIELD_CONFIRMATION
                   for item in evidence_items)
    if (category != "UNCERTAIN" and not (category == "ADDRESS" and anchored)
            or proposed != "ADDRESS" or not candidate.label_relation):
        return box
    codes = {item.code for item in evidence_items}
    explicit = bool(codes & ADDRESS_CUES) or has_chinese_address_label(candidate.context_text)
    if not explicit or "ADDRESS_COMPONENT_MY" not in codes or codes & ADDRESS_BLOCKERS:
        return box
    if not candidate.multiline:
        # Do not expand a weak cue with just a single region/street mention.
        structure = re.findall(
            r"\b(?:no\.?\s*\d+|unit\s*[a-z0-9-]+|"
            r"jalan|lorong|taman|kampung|\d{5})\b", normalize(candidate.candidate_text)
        )
        if len(set(structure)) < 2 and not is_malaysian_cjk_address(candidate.candidate_text):
            return box
    height = float(np.median([token.box.height for token in candidate.tokens]))
    px = max(3, min(20, int(np.ceil(.46 * height))))
    py = max(3, min(18, int(np.ceil(.40 * height))))
    x0, y0 = max(0, box.x-px), max(0, box.y-py)
    x1, y1 = min(frame.width, box.x+box.width+px), min(frame.height, box.y+box.height+py)
    return BoundingBox(x0, y0, x1-x0, y1-y0)


def _multiline_value(candidate: Candidate) -> bool:
    if not candidate.multiline or len(candidate.tokens) < 2:
        return False
    first = candidate.tokens[0].box
    return any(
        t.confidence >= ANCHORED_OCR_FLOOR
        and t.box.y + t.box.height / 2 - (first.y + first.height / 2) >= .65 * first.height
        for t in candidate.tokens[1:]
    )


def _geometry_with_coverage_guard(box: BoundingBox, candidate: Candidate,
                                  frame: FrameMeta, category: str) -> BoundingBox:
    """Preserve a bounded margin around multi-row address glyphs and their gaps."""
    if category != "ADDRESS" or not _multiline_value(candidate):
        return box
    height = float(np.median([t.box.height for t in candidate.tokens]))
    px = max(3, min(20, int(np.ceil(.46 * height))))
    py = max(3, min(18, int(np.ceil(.40 * height))))
    # Keep the observed far edge of the original multi-row OCR region,
    # where a re-read can be slightly narrower on a slanted physical row.
    # Do not restore the old left edge: it may be the coalesced field label.
    left = max(0, box.x - px)
    top = max(0, min(box.y, candidate.box.y) - py)
    right = min(frame.width, max(box.x + box.width, candidate.box.x + candidate.box.width) + px)
    bottom = min(frame.height, max(box.y + box.height, candidate.box.y + candidate.box.height) + py)
    return BoundingBox(left, top, right - left, bottom - top)


def _keep_detection_candidates(detections: list[Detection], candidates: list[Candidate]) -> list[bool]:
    keep = [True] * len(detections)
    for index, detection in enumerate(detections):
        if detection.category not in SENSITIVE:
            continue
        candidate = candidates[index]
        if not candidate.label_relation or not candidate.field_label:
            continue
        for other_index in range(index):
            other = detections[other_index]
            prior = candidates[other_index]
            if (not keep[other_index] or other.category != detection.category
                    or not prior.label_relation or not prior.field_label
                    or normalize(candidate.field_label) != normalize(prior.field_label)
                    or detection.box.iou(other.box) < (.80 if detection.category == "PHONE" else .85)):
                continue
            if detection.category == "PHONE":
                value = re.sub(r"\D", "", normalize(candidate.candidate_text))
                old_value = re.sub(r"\D", "", normalize(prior.candidate_text))
                same_value = (value == old_value and phone_field_shape(candidate.candidate_text) is not None
                              and phone_field_shape(prior.candidate_text) is not None)
            else:
                value = re.sub(r"[^\w\s]", "", normalize(candidate.candidate_text)).strip()
                old_value = re.sub(r"[^\w\s]", "", normalize(prior.candidate_text)).strip()
                same_value = (len(value) >= 12 and value == old_value
                              and candidate.box.iou(prior.box) >= .65)
            if same_value:
                # Multiple preprocess reads can produce highly overlapping
                # confirmed detections for one labelled value. Keep the
                # highest-confidence complete source read only.
                winner = max((index, other_index), key=lambda i: candidates[i].confidence)
                keep[index if winner == other_index else other_index] = False
                if winner == other_index:
                    break
    for index, detection in enumerate(detections):
        if not keep[index]:
            continue
        if detection.category != "UNCERTAIN" or detection.proposed_category not in SENSITIVE:
            continue
        for other_index, other in enumerate(detections):
            if other_index == index or other.category != detection.proposed_category:
                continue
            same_ocr_region = candidates[index].box.iou(candidates[other_index].box) >= .85
            uncertain_box = getattr(detection, "box", None)
            verified_box = getattr(other, "box", None)
            label = candidates[index].field_label
            verified_label = candidates[other_index].field_label
            if (not same_ocr_region and uncertain_box is not None and verified_box is not None
                    and label and verified_label and normalize(label) == normalize(verified_label)):
                x = max(uncertain_box.x, verified_box.x)
                y = max(uncertain_box.y, verified_box.y)
                right = min(uncertain_box.x + uncertain_box.width,
                            verified_box.x + verified_box.width)
                bottom = min(uncertain_box.y + uncertain_box.height,
                             verified_box.y + verified_box.height)
                covered = max(0, right - x) * max(0, bottom - y)
                verified_area = verified_box.width * verified_box.height
                uncertain_area = uncertain_box.width * uncertain_box.height
                left_text = "".join(ch for ch in normalize(candidates[index].candidate_text) if ch.isalnum())
                right_text = "".join(ch for ch in normalize(candidates[other_index].candidate_text)
                                      if ch.isalnum())
                same_value_fragment = (min(len(left_text), len(right_text)) >= 12
                                       and (left_text in right_text or right_text in left_text))
                same_ocr_region = (verified_area < .85 * uncertain_area
                                   and covered >= .70 * verified_area and same_value_fragment)
            if same_ocr_region:
                # An independently confirmed, same-class value from the same
                # ink region makes this broader review proposal redundant. A
                # same-field label and almost-complete verified-box containment
                # are required before dropping a separately localized proposal.
                keep[index] = False
                break
    return keep


def _classify_candidates(candidates: list[Candidate], frame: FrameMeta, method: str,
                         model_dir: Path, score_observer=None, *,
                         verified_boxes: dict[int, BoundingBox] | None = None):
    detections, hints, detection_candidates = [], [], []
    version = None
    for candidate in candidates:
        verified = None if verified_boxes is None else verified_boxes.get(id(candidate))
        category, proposed, score, ev, version = _decide(
            candidate, method, model_dir, score_observer, verified_value=verified is not None,
            require_value_geometry=verified_boxes is not None,
        )
        if category == "NON_SENSITIVE":
            continue
        # Preserve the normal conservative review extent in unconfirmed
        # cases; tighter boxes represent proven whole confirmed values.
        box = (_geometry_with_coverage_guard(verified, candidate, frame, category)
               if verified is not None and category in SENSITIVE else
               _address_review_box(candidate, frame, category, proposed, ev)
               if method == "hybrid" else candidate.box)
        detection = Detection(new_id(), None, category, proposed, max(0., min(1., score)), method,
                              box, frame.time_ms, frame.time_ms + 1, ev)
        detections.append(detection)
        detection_candidates.append(candidate)
        hints.append(AssociationHint(detection.detection_id, normalize(candidate.candidate_text),
                                     [t.box for t in candidate.tokens], candidate.confidence))
    keep = _keep_detection_candidates(detections, detection_candidates)
    return ([d for d, selected in zip(detections, keep) if selected],
            [h for h, selected in zip(hints, keep) if selected], version)


def classify(tokens: list[OCRToken], frame: FrameMeta, method: str, context: dict | None = None) -> list[Detection]:
    if method not in METHODS:
        raise ValueError("UNKNOWN_METHOD")
    model_dir = Path((context or {}).get("model_dir", os.environ.get("PRIVACYSHIELD_MODEL_DIR", "models/ml")))
    return _classify_candidates(group_tokens(tokens), frame, method, model_dir)[0]


def _frame_candidates(tokens: list[OCRToken], *, spatial: bool) -> list[Candidate]:
    if spatial:
        return group_tokens(tokens)
    # Keep text inside the token unchanged. This ablation removes only
    # geometry-driven grouping and evidence from neighbouring OCR tokens.
    return [Candidate([t], t.text, "", t.box, t.confidence, None, False) for t in tokens]


def _merge_token(tokens: list[OCRToken], new_token: OCRToken) -> None:
    """Keep the strongest OCR reading for an overlapping box across variants."""
    new_norm = normalize(new_token.text)
    for idx, old in enumerate(tokens):
        if new_token.box.iou(old.box) <= .6:
            continue
        if new_norm == normalize(old.text):
            if new_token.confidence > old.confidence:
                tokens[idx] = new_token
            return
        if new_token.confidence > old.confidence + .08 or (old.confidence < .5 and new_token.confidence >= old.confidence):
            tokens[idx] = new_token
        return
    tokens.append(new_token)


def _read_variant(tokens: list[OCRToken], frame: np.ndarray, meta: FrameMeta, engine,
                  mode: str, roi: BoundingBox | None) -> None:
    image, transform, _ = prepare_frame(frame, meta, mode, roi)
    variant_meta = FrameMeta(meta.time_ms, image.shape[1], image.shape[0], meta.source_frame_index,
                             meta.rotation_applied, meta.source_pts_ms)
    for token in engine.read(image, variant_meta):
        box = transform.to_source(token.box, meta.width, meta.height)
        mapped = OCRToken(token.token_id, token.text, token.confidence, box, meta, engine.engine_id)
        _merge_token(tokens, mapped)


ADDRESS_CUES = {"CUE_ADDRESS_EN", "CUE_ALAMAT_MS"}
ADDRESS_BLOCKERS = {
    "CUE_PHONE_EN", "CUE_TELEFON_MS", "NEGATIVE_ORDER_ID",
    "NEGATIVE_INVOICE", "NEGATIVE_REFERENCE", "NEGATIVE_PRICE", "PUBLIC_LOCATION",
}
POSTCODE = re.compile(r"(?<![0-9])[0-9]{5}(?![0-9])")


def _codes(value: str, context: str = "") -> set[str]:
    return {item.code for item in evidence(value, context)}


def _address_retry_region(candidates: list[Candidate], meta: FrameMeta) -> tuple[Candidate, BoundingBox] | None:
    """Select one small crop when an explicitly labelled address was only partly read."""
    chosen = []
    for candidate in candidates:
        if not candidate.label_relation:
            continue
        codes = _codes(candidate.candidate_text, candidate.context_text)
        if (not codes & ADDRESS_CUES or "ADDRESS_COMPONENT_MY" not in codes
                or codes & ADDRESS_BLOCKERS or has_explicit_foreign_address(candidate.candidate_text)):
            continue
        postcode = bool(POSTCODE.search(normalize(candidate.candidate_text)))
        if candidate.multiline and postcode and candidate.confidence >= OCR_CONFIDENCE_FLOOR:
            continue
        chosen.append((candidate, postcode))
    if not chosen:
        return None
    target, _ = min(chosen, key=lambda pair: (pair[1], not pair[0].multiline, -pair[0].confidence))
    box = target.box
    line_h = int(np.median([token.box.height for token in target.tokens]))
    x_margin = min(34, max(4, round(box.width * .14)))
    x, y = max(0, box.x - x_margin), max(0, box.y - min(15, max(3, line_h // 4)))
    right = min(meta.width, box.x + box.width + x_margin)
    bottom = min(meta.height, box.y + box.height + min(90, max(12, 2 * line_h)))
    w, h = right - x, bottom - y
    if w > min(600, .75 * meta.width) or h > min(320, .75 * meta.height):
        return None
    return target, BoundingBox(x, y, w, h)


def _same_ink_line(a: BoundingBox, b: BoundingBox) -> bool:
    intersection = min(a.x + a.width, b.x + b.width) - max(a.x, b.x)
    center_delta = abs((a.y + a.height / 2) - (b.y + b.height / 2))
    return (intersection >= .7 * min(a.width, b.width)
            and min(a.width, b.width) >= .5 * max(a.width, b.width)
            and center_delta <= .33 * min(a.height, b.height)
            and min(a.height, b.height) >= .45 * max(a.height, b.height))


def _address_read_rank(token: OCRToken) -> tuple[bool, bool, bool, float]:
    codes = _codes(token.text)
    return (bool(codes & ADDRESS_CUES), bool(POSTCODE.search(normalize(token.text))),
            "ADDRESS_COMPONENT_MY" in codes, token.confidence)


def _merge_address_retry(tokens: list[OCRToken], extra: list[OCRToken], roi: BoundingBox) -> list[OCRToken]:
    """Keep stronger address evidence from the crop, not its other printed fields."""
    merged = tokens[:]
    for token in sorted(extra, key=lambda item: -item.confidence):
        box = token.box
        if not (roi.x <= box.x+box.width/2 < roi.x+roi.width
                and roi.y <= box.y+box.height/2 < roi.y+roi.height):
            continue
        # Reinsert boundaries before known words after OCR joins them.
        separated = re.sub(r"\b((?i:jalan|lorong|taman|kampung))(?=[A-Z][a-z])", r"\1 ", token.text)
        text = re.sub(r"(?<!\d)(\d{5})(?=[a-z])", r"\1 ", normalize(separated))
        token = replace(token, text=text)
        codes = _codes(token.text)
        if "ADDRESS_COMPONENT_MY" not in codes or codes & ADDRESS_BLOCKERS:
            continue
        overlap = [base for base in merged if _same_ink_line(box, base.box)]
        if overlap and (any(_codes(base.text) & ADDRESS_BLOCKERS for base in overlap)
                        or _address_read_rank(token) <= max(_address_read_rank(base) for base in overlap)):
            continue
        merged = [base for base in merged if base not in overlap]
        merged.append(token)
    return merged


def _add_address_evidence(candidates: list[Candidate], target: Candidate, reread: list[Candidate],
                          roi: BoundingBox) -> list[Candidate]:
    """Retain every full-frame decision and only grow its box with reobserved continuations."""
    original = target.box
    possible = []
    for candidate in reread:
        if not candidate.label_relation or not candidate.multiline:
            continue
        codes = _codes(candidate.candidate_text, candidate.context_text)
        if not codes & ADDRESS_CUES or "ADDRESS_COMPONENT_MY" not in codes or codes & ADDRESS_BLOCKERS:
            continue
        line = candidate.box
        if (original.iou(line) < .24 or abs(line.x-original.x) > 20
                or abs(line.y-original.y) > 15
                or roi.union(line) != roi):
            continue
        widened = original.union(line)
        if widened == original:
            continue
        # The same line may be a little narrower after a cleaner crop, and
        # that must never remove existing value pixels from a review proposal.
        gain = widened.width * widened.height - original.width * original.height
        possible.append((gain, widened, candidate))
    if not possible:
        return candidates
    _, widened, best = max(possible, key=lambda item: item[0])
    # Only extend geometry. Text and classification are the original full-frame
    # evidence; retain the raw observed word extents for review provenance.
    observed = list(dict.fromkeys([*target.tokens, *best.tokens]))
    grown = replace(target, box=widened, tokens=observed)
    return [grown if candidate is target else candidate for candidate in candidates]


def _phone_retry_region(candidates: list[Candidate], meta: FrameMeta) -> tuple[Candidate, BoundingBox] | None:
    """Retry one explicit numeric-looking phone field, never an unrelated identifier."""
    options = []
    for candidate in candidates:
        if (not candidate.label_relation or candidate.distance_normalized is None
                or candidate.distance_normalized > 2 or candidate.confidence < ANCHORED_OCR_FLOOR):
            continue
        codes = _codes(candidate.candidate_text, candidate.context_text)
        if (not (codes & PHONE_CUES or has_chinese_phone_label(candidate.context_text))
                or codes & (CONTEXT_NEGATIVES | ADDRESS_CUES | {"PUBLIC_LOCATION"})
                or phone_field_shape(candidate.candidate_text) is not None):
            continue
        value = normalize(candidate.candidate_text)
        digits = re.sub(r"[^0-9]", "", value)
        if not re.fullmatch(r"[0-9+() -]+", value) or not 9 <= len(digits) <= 13:
            continue
        box = candidate.box
        h = int(np.median([token.box.height for token in candidate.tokens]))
        pad_x, pad_y = max(4, min(28, h // 2)), max(4, min(16, h // 3))
        x, y = max(0, box.x - pad_x), max(0, box.y - pad_y)
        right, bottom = min(meta.width, box.x + box.width + pad_x), min(meta.height, box.y + box.height + pad_y)
        w, h = right - x, bottom - y
        if w <= min(650, .75 * meta.width) and h <= min(200, .5 * meta.height):
            options.append((candidate, BoundingBox(x, y, w, h)))
    return max(options, key=lambda pair: pair[0].confidence, default=None)


def _close_phones(a: str, b: str) -> bool:
    """Only comparable local reads, not a string repair or arbitrary substring."""
    a, b = (re.sub(r"[^0-9]", "", normalize(value)) for value in (a, b))
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) <= 1
    if abs(len(a) - len(b)) != 1:
        return False
    shorter, longer = sorted((a, b), key=len)
    difference = next((i for i, (x, y) in enumerate(zip(shorter, longer)) if x != y), len(shorter))
    return shorter == longer[:difference] + longer[difference + 1:]


def _replace_phone_with_reread(candidates: list[Candidate], target: Candidate,
                               reread: list[Candidate]) -> list[Candidate]:
    plausible = [
        candidate for candidate in reread
        if candidate.confidence >= .86
        and phone_field_shape(candidate.candidate_text) is not None
        # The original OCR line may include the label whereas the reread
        # box encloses just its value. Match the physical line, not exact
        # IoU of these intentionally different box granularities.
        and _same_ink_line(target.box, candidate.box)
        and _close_phones(target.candidate_text, candidate.candidate_text)
        and not _codes(candidate.candidate_text, candidate.context_text) & CONTEXT_NEGATIVES
    ]
    groups = {re.sub(r"[^0-9]", "", normalize(c.candidate_text)) for c in plausible}
    if len(groups) != 1:
        return candidates
    recovered = max(plausible, key=lambda candidate: candidate.confidence)
    # The original remains visible to the reviewer: never shrink its source
    # region or splice digits. The adapter now reasons over an independent
    # complete read of that same bounded region, with the original label.
    updated = replace(target, candidate_text=recovered.candidate_text,
                      confidence=min(target.confidence, recovered.confidence),
                      box=target.box.union(recovered.box),
                      tokens=list(dict.fromkeys([*target.tokens, *recovered.tokens])))
    return [updated if candidate is target else candidate for candidate in candidates]


def _verified_geometry(candidates: list[Candidate], frame: np.ndarray, meta: FrameMeta,
                       engine, warnings: list[str]) -> dict[int, BoundingBox]:
    """Obtain intact value-only geometry without guessing a substring span."""
    from .ocr.base import OCRModelError
    from .value_localize import has_inline_label, localize_value

    exact = {}
    inline = []
    for candidate in candidates:
        if (not candidate.label_relation or candidate.distance_normalized is None
                or candidate.confidence < ANCHORED_OCR_FLOOR or not candidate.tokens):
            continue
        context_text = _candidate_context(candidate)
        rule, items = rule_decision(candidate.candidate_text, context_text)
        scoped = localized_chinese_field(candidate.candidate_text, candidate.field_label or candidate.context_text)
        codes = {item.code for item in items}
        explicit_shape = (
            candidate.label_relation
            and ((has_explicit_phone_label(candidate.field_label or candidate.context_text)
                  and phone_field_shape(candidate.candidate_text) is not None)
                 or (has_explicit_address_label(candidate.field_label or candidate.context_text)
                     and address_structure(candidate.candidate_text).credible))
        )
        if ((rule not in SENSITIVE and scoped is None and not explicit_shape)
                or codes & (CONTEXT_NEGATIVES | {"PUBLIC_LOCATION"})):
            continue
        if has_inline_label(candidate):
            inline.append((candidate, scoped is not None or rule == "ADDRESS"))
            continue
        # Grouping already excluded the separate label. The text must be
        # exhaustively represented by these source value tokens. Synthetic
        # strings recovered from a competing merged OCR row do not qualify.
        source = " ".join(token.text for token in candidate.tokens)
        if normalize(source) == normalize(candidate.candidate_text):
            box = candidate.tokens[0].box
            for token in candidate.tokens[1:]:
                box = box.union(token.box)
            exact[id(candidate)] = box

    # Two independent bounded rereads per frame permit a phone and address
    # on the same label. Alternate full-frame reads can produce duplicate
    # candidates on one physical line, so they must not consume both slots.
    line_groups: list[list[Candidate]] = []
    for candidate, preferred in sorted(
            inline, key=lambda item: (not item[1],
                                     not bool(item[1] and not re.search(r"\s", item[0].candidate_text)),
                                     -item[0].confidence)):
        is_phone = bool(_codes(candidate.candidate_text, candidate.context_text) & PHONE_CUES)
        group = next((items for items in line_groups
                      if _same_ink_line(candidate.box, items[0].box)
                      and bool(_codes(items[0].candidate_text, items[0].context_text) & PHONE_CUES) == is_phone), None)
        if group is None:
            if len(line_groups) == 2:
                continue
            line_groups.append([candidate])
        else:
            group.append(candidate)
    # OCR variants can disagree about whitespace and crop localization. Try
    # equivalent candidates for one ink line serially, so a failed duplicate
    # never steals a second-field reread slot from its sibling field.
    for group in line_groups:
        for candidate in group:
            try:
                box = localize_value(frame, meta, engine, candidate)
            except OCRModelError:
                warnings.append("VALUE_LOCALIZATION_REREAD_FAILED")
                continue
            if box is not None:
                exact[id(candidate)] = box
                break
    return exact


def scan_frame(frame_bgr: np.ndarray, meta: FrameMeta, engine, method: str,
               roi: BoundingBox | None = None, *, preprocess: bool = True,
               spatial: bool = True, model_dir: Path | None = None, score_observer=None) -> ScanResult:
    """Scan one oriented frame; ablation flags default to the normal pipeline."""
    if method not in METHODS:
        raise ValueError("UNKNOWN_METHOD")
    validate_frame(frame_bgr, meta, roi)
    start = perf_counter()
    coverage = "region_only" if roi else "full_frame"
    warnings: list[str] = []
    actual, fallback, version = method, False, None
    path = (Path(model_dir) if model_dir is not None
            else Path(os.environ.get("PRIVACYSHIELD_MODEL_DIR", "models/ml")))
    try:
        if method in {"hybrid", "ml_only"}:
            try:
                _, version = load_model(path)
            except ModelUnavailable:
                actual, fallback = "rules", True
                warnings.append("MODEL_UNAVAILABLE")
        tokens: list[OCRToken] = []
        modes = choose_variants(frame_bgr) if preprocess and roi is None else ["original"]
        for mode in modes[:2]:
            _read_variant(tokens, frame_bgr, meta, engine, mode, roi)
        candidates = _frame_candidates(tokens, spatial=spatial)
        recovery_attempted = False
        if preprocess and roi is None and candidates:
            request = _address_retry_region(candidates, meta) if spatial else None
            if request is not None:
                from .ocr.base import OCRModelError

                target, address = request
                recovery_attempted = True
                extra: list[OCRToken] = []
                try:
                    _read_variant(extra, frame_bgr, meta, engine, "roi_upscale", address)
                except OCRModelError:
                    warnings.append("ADDRESS_ROI_RETRY_FAILED")
                else:
                    trial = _merge_address_retry(tokens, extra, address)
                    if trial != tokens:
                        candidates = _add_address_evidence(
                            candidates, target, _frame_candidates(trial, spatial=spatial), address
                        )
            else:
                phone_request = _phone_retry_region(candidates, meta) if spatial else None
                if phone_request is not None:
                    from .ocr.base import OCRModelError

                    target, phone_roi = phone_request
                    recovery_attempted = True
                    reread: list[OCRToken] = []
                    try:
                        _read_variant(reread, frame_bgr, meta, engine, "roi_upscale", phone_roi)
                    except OCRModelError:
                        warnings.append("PHONE_ROI_RETRY_FAILED")
                    else:
                        candidates = _replace_phone_with_reread(candidates, target, _frame_candidates(reread, spatial=spatial))
                else:
                    target = min(candidates, key=lambda c: c.confidence)
                    if target.confidence < OCR_CONFIDENCE_FLOOR:
                        recovery_attempted = True
                        _read_variant(tokens, frame_bgr, meta, engine, "roi_upscale", target.box)
                        candidates = _frame_candidates(tokens, spatial=spatial)
        try:
            geometry = (_verified_geometry(candidates, frame_bgr, meta, engine, warnings)
                        if preprocess and spatial and roi is None and actual == "hybrid" else None)
            detections, hints, used_version = _classify_candidates(
                candidates, meta, actual, path, score_observer, verified_boxes=geometry)
            version = used_version or version
            # Retain the main-branch recovery for weak or still-uncertain OCR
            # after the P1 label-aware rereads have run. Exact value recovery
            # remains the first localization path.
            weak_boxes = [c.box for c in candidates if c.confidence < .45]
            retry_boxes = weak_boxes[:2]
            if retry_boxes and preprocess and not recovery_attempted:
                retry_mode = "unsharp" if roi is not None else "roi_upscale"
                for target_box in retry_boxes:
                    _read_variant(tokens, frame_bgr, meta, engine, retry_mode, target_box)
                candidates = _frame_candidates(tokens, spatial=spatial)
                geometry = (_verified_geometry(candidates, frame_bgr, meta, engine, warnings)
                            if preprocess and spatial and roi is None and actual == "hybrid" else None)
                detections, hints, used_version = _classify_candidates(
                    candidates, meta, actual, path, score_observer, verified_boxes=geometry)
                version = used_version or version
        except ModelUnavailable:
            if method not in {"hybrid", "ml_only"}:
                raise
            actual, fallback, version = "rules", True, None
            if "MODEL_UNAVAILABLE" not in warnings:
                warnings.append("MODEL_UNAVAILABLE")
            detections, hints, _ = _classify_candidates(candidates, meta, actual, path)
        low_quality = candidates and all(c.confidence < OCR_CONFIDENCE_FLOOR for c in candidates)
        status = "low_quality" if low_quality else "completed"
    except ValueError:
        raise
    except Exception as exc:
        from .ocr.base import OCRModelError
        code = str(exc) if isinstance(exc, OCRModelError) else "OCR_INFERENCE_FAILED"
        warnings.append(code)
        detections, hints, status = [], [], "failed"
        coverage, actual, version = "incomplete", None, None
    metadata = ScanMetadata(status, coverage, method, actual, getattr(engine, "engine_id", None), version,
                            load_rules()["version"], (perf_counter() - start) * 1000, fallback, warnings)
    return ScanResult(meta, detections, metadata, hints)
