"""Civic-line syntax only. Requires separate ownership, geography and reread evidence."""
import re
import unicodedata

_HAN_ROAD = r"[\u3400-\u9fff]{2,22}[路街巷径徑弄道]"
_CIVIC = re.compile(
    rf"(?:{_HAN_ROAD}\s*[0-9]{{1,5}}\s*[号號]|"
    r"(?:(?:no|lot|unit|blok|block)\.?\s*)?[0-9]{1,5}[a-z]?(?:[-/][0-9a-z]{1,5})?"
    r"\s*,?\s*(?:jalan|lorong|persiaran|lebuh|road|street)\s+[a-z][a-z0-9 './-]{2,64}"
    rf"\s*[,、/]\s*{_HAN_ROAD})", re.IGNORECASE
)


def civic_line(value):
    normalized = unicodedata.normalize("NFKC", value).strip()
    return bool(_CIVIC.fullmatch(normalized))
