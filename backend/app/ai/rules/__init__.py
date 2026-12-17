"""Versioned Malaysian rule knowledge base."""
from __future__ import annotations

import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

from ..types import Evidence

RULES_PATH = Path(__file__).with_name("my_v1.json")


@lru_cache(maxsize=1)
def load_rules() -> dict:
    data = json.loads(RULES_PATH.read_text(encoding="utf-8"))
    assert data["version"] == "my_v1"
    codes = set()
    for rule in data["rules"]:
        if not {"id", "evidence_code", "category", "regex", "language", "polarity", "priority", "weight", "provenance", "examples"} <= rule.keys():
            raise ValueError("INVALID_RULE_SCHEMA")
        re.compile(rule["regex"])
        if rule["id"] in codes:
            raise ValueError("DUPLICATE_RULE")
        codes.add(rule["id"])
    return data


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).casefold()
    text = re.sub(r"\s+", " ", text).strip()
    # Repair OCR O runs adjacent to numeric characters, never in words.
    return re.sub(r"(?<=\d)o+|o+(?=\d)", lambda m: "0" * len(m.group(0)), text)


def evidence(candidate: str, context: str = "") -> list[Evidence]:
    value, surrounding = normalize(candidate), normalize(context)
    found = []
    for rule in load_rules()["rules"]:
        # Format must match candidate; contextual labels/negatives may match nearby text.
        source = value if rule["id"] in {"phone_mobile", "phone_landline", "address_component", "date"} else f"{surrounding} {value}"
        if re.search(rule["regex"], source, re.IGNORECASE):
            found.append(Evidence(rule["evidence_code"], "strong" if rule["priority"] >= 80 else "moderate", rule["polarity"], rule["id"]))
    return found


def rule_decision(candidate: str, context: str = "", format_only: bool = False) -> tuple[str, list[Evidence]]:
    ev = evidence(candidate, "" if format_only else context)
    codes = {e.code for e in ev}
    phone_format = "PHONE_FORMAT_MY" in codes
    address_parts = len(re.findall(r"\b(?:no\.?\s*\d+|unit\s+[a-z0-9-]+|jalan|lorong|taman|kampung|\d{5})\b", normalize(candidate)))
    if format_only:
        return ("PHONE" if phone_format else "ADDRESS" if address_parts >= 2 else "NON_SENSITIVE"), ev
    phone_cue = bool(codes & {"CUE_PHONE_EN", "CUE_TELEFON_MS"})
    address_cue = bool(codes & {"CUE_ADDRESS_EN", "CUE_ALAMAT_MS"})
    hard_negative = bool(codes & {"NEGATIVE_ORDER_ID", "NEGATIVE_INVOICE", "NEGATIVE_REFERENCE"})
    negative = any(e.polarity == "negative" for e in ev)
    if hard_negative and not (phone_cue or address_cue):
        return "NON_SENSITIVE", ev
    if (phone_cue and phone_format) and (address_cue and address_parts >= 2):
        return "UNCERTAIN", ev
    if phone_cue and phone_format:
        return ("UNCERTAIN" if hard_negative else "PHONE"), ev
    if address_cue and address_parts >= 2:
        return ("UNCERTAIN" if hard_negative else "ADDRESS"), ev
    if negative:
        return "NON_SENSITIVE", ev
    if phone_format:
        return "PHONE", ev
    if address_parts >= 2:
        return "UNCERTAIN", ev
    return "NON_SENSITIVE", ev
