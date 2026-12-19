"""One feature path for generated rows and live OCR candidates."""
from __future__ import annotations

from dataclasses import dataclass
from ..rules import evidence, normalize_v1

FEATURE_VERSION = "features_v1"
BOOL_COLUMNS = ("regex_phone", "regex_address", "cue_phone_en", "cue_phone_ms",
                "cue_address_en", "cue_address_ms", "cue_negative")


@dataclass(frozen=True)
class CandidateObservation:
    candidate_text: str
    context_text: str
    regex_phone: bool
    regex_address: bool
    cue_phone_en: bool
    cue_phone_ms: bool
    cue_address_en: bool
    cue_address_ms: bool
    cue_negative: bool
    ocr_confidence: float | None
    spatial_distance_normalized: float | None
    ocr_confidence_missing: bool
    spatial_distance_missing: bool


def make_observation(candidate_text: str, context_text: str,
                     ocr_confidence: float | None = None,
                     spatial_distance_normalized: float | None = None) -> CandidateObservation:
    if ocr_confidence is not None and not 0 <= ocr_confidence <= 1:
        raise ValueError("INVALID_OCR_CONFIDENCE")
    if spatial_distance_normalized is not None and spatial_distance_normalized < 0:
        raise ValueError("INVALID_SPATIAL_DISTANCE")
    # This model was fitted on v1 lexical features. Rule improvements are a
    # separate fusion input, not an unversioned training/inference change.
    candidate, context = normalize_v1(candidate_text), normalize_v1(context_text)
    codes = {e.code for e in evidence(candidate, context, rules_version="my_v1")}
    return CandidateObservation(candidate, context, "PHONE_FORMAT_MY" in codes,
                                "ADDRESS_COMPONENT_MY" in codes,
                                "CUE_PHONE_EN" in codes, "CUE_TELEFON_MS" in codes,
                                "CUE_ADDRESS_EN" in codes, "CUE_ALAMAT_MS" in codes,
                                any(c.startswith("NEGATIVE_") or c == "PUBLIC_LOCATION" for c in codes),
                                ocr_confidence, spatial_distance_normalized,
                                ocr_confidence is None, spatial_distance_normalized is None)


def ml_row(observation: CandidateObservation) -> dict:
    return {"candidate_text": observation.candidate_text,
            "context_text": observation.context_text,
            **{key: int(getattr(observation, key)) for key in BOOL_COLUMNS}}
