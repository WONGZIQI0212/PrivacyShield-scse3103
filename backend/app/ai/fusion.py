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
from .rules import evidence, load_rules, normalize, rule_decision
from .spatial import Candidate, group_tokens
from .types import AssociationHint, BoundingBox, Detection, Evidence, FrameMeta, OCRToken, ScanMetadata, ScanResult, new_id

METHODS = {"format_only", "rules", "ml_only", "hybrid"}
OCR_CONFIDENCE_FLOOR = .45
MODEL_SUPPORT_FLOOR = .70
MODEL_MARGIN_FLOOR = .15


def ai_versions() -> dict[str, str]:
    return {"rules": load_rules()["version"], "features": "features_v1", "fusion": "fusion_v5", "model": "lr_my_v1"}


def _decide(candidate: Candidate, method: str, model_dir: Path, score_observer=None) -> tuple[str, str | None, float, list[Evidence], str | None]:
    rule, ev = rule_decision(candidate.candidate_text, candidate.context_text, method == "format_only")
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
    observation = make_observation(candidate.candidate_text, candidate.context_text, candidate.confidence, candidate.distance_normalized)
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
    negative = any(e.code in {"NEGATIVE_ORDER_ID", "NEGATIVE_INVOICE", "NEGATIVE_REFERENCE"} for e in ev)
    positive = any(e.code in {"CUE_PHONE_EN", "CUE_TELEFON_MS", "CUE_ADDRESS_EN", "CUE_ALAMAT_MS"} for e in ev)
    if candidate.confidence < OCR_CONFIDENCE_FLOOR or margin < MODEL_MARGIN_FLOOR:
        return "UNCERTAIN", rule if rule in {"PHONE", "ADDRESS"} else top if top in {"PHONE", "ADDRESS"} else None, scores[top], ev, version
    if negative and not positive:
        ev.append(Evidence("RULE_ML_CONFLICT", "strong", "negative", "negative field"))
        return "NON_SENSITIVE", None, scores[top], ev, version
    if rule in {"PHONE", "ADDRESS"} and top == rule:
        if scores[top] < MODEL_SUPPORT_FLOOR:
            return "UNCERTAIN", rule, scores[top], ev, version
        ev.append(Evidence("RULE_ML_AGREEMENT", "strong", "positive", "rule and model agree"))
        return rule, rule, scores[top], ev, version
    if rule in {"PHONE", "ADDRESS"} and top != rule:
        ev.append(Evidence("RULE_ML_CONFLICT", "strong", "uncertainty", "rule and model differ"))
        return "UNCERTAIN", rule, scores[top], ev, version
    if rule == "UNCERTAIN":
        return "UNCERTAIN", top if top in {"PHONE", "ADDRESS"} else None, scores[top], ev, version
    if top in {"PHONE", "ADDRESS"} and scores[top] >= MODEL_SUPPORT_FLOOR and candidate.label_relation:
        if top == "PHONE" and not observation.regex_phone:
            # A phone-like label or strong model score is not corroboration of
            # digits. Retain the conservative review proposal on partial OCR.
            ev.append(Evidence("RULE_ML_CONFLICT", "strong", "uncertainty", "phone format uncorroborated"))
            return "UNCERTAIN", "PHONE", scores[top], ev, version
        ev.append(Evidence("ML_SUPPORT", "moderate", "positive", "model with spatial relation"))
        return top, top, scores[top], ev, version
    return "NON_SENSITIVE", None, scores[top], ev, version


def _address_review_box(candidate: Candidate, frame: FrameMeta, category: str,
                        proposed: str | None, evidence_items: list[Evidence]) -> BoundingBox:
    """Conservative review extent for anchored address text, not a confirmed classification."""
    box = candidate.box
    if category != "UNCERTAIN" or proposed != "ADDRESS" or not candidate.label_relation:
        return box
    codes = {item.code for item in evidence_items}
    if not codes & ADDRESS_CUES or "ADDRESS_COMPONENT_MY" not in codes or codes & ADDRESS_BLOCKERS:
        return box
    if not candidate.multiline:
        # Do not expand a weak cue with just a single region/street mention.
        structure = re.findall(
            r"\b(?:no\.?\s*\d+|unit\s*[a-z0-9-]+|"
            r"jalan|lorong|taman|kampung|\d{5})\b", normalize(candidate.candidate_text)
        )
        if len(set(structure)) < 2:
            return box
    height = float(np.median([token.box.height for token in candidate.tokens]))
    px = max(3, min(20, int(np.ceil(.46 * height))))
    py = max(3, min(18, int(np.ceil(.40 * height))))
    x0, y0 = max(0, box.x-px), max(0, box.y-py)
    x1, y1 = min(frame.width, box.x+box.width+px), min(frame.height, box.y+box.height+py)
    return BoundingBox(x0, y0, x1-x0, y1-y0)


def _classify_candidates(candidates: list[Candidate], frame: FrameMeta, method: str,
                         model_dir: Path, score_observer=None):
    detections, hints = [], []
    version = None
    for candidate in candidates:
        category, proposed, score, ev, version = _decide(candidate, method, model_dir, score_observer)
        if category == "NON_SENSITIVE":
            continue
        box = (_address_review_box(candidate, frame, category, proposed, ev)
               if method == "hybrid" else candidate.box)
        detection = Detection(new_id(), None, category, proposed, max(0., min(1., score)), method,
                              box, frame.time_ms, frame.time_ms + 1, ev)
        detections.append(detection)
        hints.append(AssociationHint(detection.detection_id, normalize(candidate.candidate_text),
                                     [t.box for t in candidate.tokens], candidate.confidence))
    return detections, hints, version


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


def _read_variant(tokens: list[OCRToken], frame: np.ndarray, meta: FrameMeta, engine,
                  mode: str, roi: BoundingBox | None) -> None:
    image, transform, _ = prepare_frame(frame, meta, mode, roi)
    variant_meta = FrameMeta(meta.time_ms, image.shape[1], image.shape[0], meta.source_frame_index,
                             meta.rotation_applied, meta.source_pts_ms)
    for token in engine.read(image, variant_meta):
        box = transform.to_source(token.box, meta.width, meta.height)
        mapped = OCRToken(token.token_id, token.text, token.confidence, box, meta, engine.engine_id)
        key = normalize(token.text)
        for index, previous in enumerate(tokens):
            if box.iou(previous.box) > .6 and key == normalize(previous.text):
                # A sharper variant or a targeted reread can raise confidence
                # without changing the recognised text or source location.
                if mapped.confidence > previous.confidence:
                    tokens[index] = mapped
                break
        else:
            tokens.append(mapped)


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
                or codes & ADDRESS_BLOCKERS):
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
        if preprocess and roi is None and candidates:
            request = _address_retry_region(candidates, meta) if spatial else None
            if request is not None:
                from .ocr.base import OCRModelError

                target, address = request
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
                target = min(candidates, key=lambda c: c.confidence)
                if target.confidence < OCR_CONFIDENCE_FLOOR:
                    _read_variant(tokens, frame_bgr, meta, engine, "roi_upscale", target.box)
                    candidates = _frame_candidates(tokens, spatial=spatial)
        try:
            detections, hints, used_version = _classify_candidates(
                candidates, meta, actual, path, score_observer)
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
    except Exception as exc:
        from .ocr.base import OCRModelError
        code = str(exc) if isinstance(exc, OCRModelError) else "OCR_INFERENCE_FAILED"
        warnings.append(code)
        detections, hints, status = [], [], "failed"
        coverage, actual, version = "incomplete", None, None
    metadata = ScanMetadata(status, coverage, method, actual, getattr(engine, "engine_id", None), version,
                            load_rules()["version"], (perf_counter() - start) * 1000, fallback, warnings)
    return ScanResult(meta, detections, metadata, hints)
