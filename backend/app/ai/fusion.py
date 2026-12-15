"""Single Python adapter for P3. Private hints never enter browser DTOs."""
from __future__ import annotations

import os
from pathlib import Path
from time import perf_counter
import numpy as np

from .ml.features import make_observation
from .ml.infer import ModelUnavailable, load_model, predict
from .preprocess import choose_variants, prepare_frame, validate_frame
from .rules import load_rules, normalize, rule_decision
from .spatial import Candidate, group_tokens
from .types import AssociationHint, BoundingBox, Detection, Evidence, FrameMeta, OCRToken, ScanMetadata, ScanResult, new_id

METHODS = {"format_only", "rules", "ml_only", "hybrid"}
OCR_CONFIDENCE_FLOOR = .45
MODEL_SUPPORT_FLOOR = .70
MODEL_MARGIN_FLOOR = .15


def ai_versions() -> dict[str, str]:
    return {"rules": load_rules()["version"], "features": "features_v1", "fusion": "fusion_v3", "model": "lr_my_v1"}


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


def _classify_candidates(candidates: list[Candidate], frame: FrameMeta, method: str,
                         model_dir: Path, score_observer=None):
    detections, hints = [], []
    version = None
    for candidate in candidates:
        category, proposed, score, ev, version = _decide(candidate, method, model_dir, score_observer)
        if category == "NON_SENSITIVE":
            continue
        detection = Detection(new_id(), None, category, proposed, max(0., min(1., score)), method,
                              candidate.box, frame.time_ms, frame.time_ms + 1, ev)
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
