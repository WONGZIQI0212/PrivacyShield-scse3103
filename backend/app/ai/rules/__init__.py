"""Versioned Malaysian rule knowledge base with frozen v1 feature compatibility."""
from __future__ import annotations

from dataclasses import dataclass
import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

from ..types import Evidence

RULES_VERSION = "my_v7"
RULES_PATH = Path(__file__).with_name(f"{RULES_VERSION}.json")
_HARD_NEGATIVES = {"NEGATIVE_ORDER_ID", "NEGATIVE_INVOICE", "NEGATIVE_REFERENCE"}
_PHONE_CUES = {"CUE_PHONE_EN", "CUE_TELEFON_MS"}
_ADDRESS_CUES = {"CUE_ADDRESS_EN", "CUE_ALAMAT_MS"}
_COLLAPSED_ADDRESS_LABELS_MS = {
    "alamat", "alamatpenerima", "alamatpengirim", "alamatpenghantaran",
    "alamatrumah", "alamatpejabat", "alamatbil", "alamatpemulangan",
    "alamatuntukpenerima", "alamatuntukpenghantaran", "alamatbagipenerima", "alamatbagipenghantaran",
    "alamatsuratmenyurat",
}
_COLLAPSED_ADDRESS_LABELS_EN = {
    "address", "deliveryaddress", "billingaddress", "shippingaddress",
    "returnaddress", "residentialaddress", "mailingaddress", "postaladdress", "recipientaddress",
    "streetaddress", "shiptoaddress", "shipto",
}
_COLLAPSED_PHONE_LABELS_EN = {
    "senderphone", "sendermobile", "sendertelephone", "recipientphone",
    "recipientmobile", "recipienttelephone", "emergencyphone", "emergencymobile",
    "officephone", "officemobile", "contactnumber", "contactno", "mobileno",
    "mobilenumber", "recipientmobilenumber", "sendermobilenumber", "recipienttel", "sendertel", "phoneno",
    "deliverycontactnumber", "deliverycontactno", "deliveryphone", "deliverymobile",
}
_COLLAPSED_PHONE_LABELS_MS = {
    "telefonbimbit", "nombortelefon", "telefonpenerima", "telefonpengirim", "nombortelefonpenerima",
    "nombortelefonpengirim", "telefonbimbitpenerima", "telefonbimbitpengirim", "notel", "notelefon",
    "telefonuntukpenghantaran", "telefonuntukpenerima", "telefonbagipenghantaran",
}
_PHONE_IDS = {"phone_mobile", "phone_landline"}
_VALUE_RULES = _PHONE_IDS | {"address_component", "date"}
_INLINE_PHONE = re.compile(
    r"^(?:(?:sender|recipient|emergency|office)\s+)?"
    r"(?:tel(?:ephone)?\.?|no\.?\s*tel\.?|telefon(?:\s+bimbit)?|phone|mobile|contact|whatsapp|hubungi)"
    r"(?:\s+(?:no\.?|number))?(?:\s*[:;]\s*|(?=\s*[+(0-9o]))"
)


# Optional Malaysian Mandarin label lexicon. Match only the start of a
# locally attached field; the public rule codes remain language-neutral here.
_CN_PHONE = re.compile(
    r"^(?:(?:收件人|寄件人|联络人|聯絡人|联系人|聯繫人|紧急|緊急)\s*)?"
    r"(?:联系电话|聯絡電話|联络电话|聯繫電話|联系手机|聯絡手機|联系方式|聯繫方式|联络方式|聯絡方式|手机|手機|电话|電話)"
    r"(?:号码|號碼|号|號)?(?=[:;、+()0-9\s]|$)"
)
_CN_ADDRESS = re.compile(
    r"^(?:(?:收件人|寄件人|收件|寄件|收货|收貨|送货|送貨|配送|邮寄|郵寄|寄送|邮递|郵遞|账单|帳單|退件|住宅)\s*)?"
    r"(?:地址|住址)(?=[:;、0-9\s]|$)"
)
_CN_TRACKING = re.compile(
    r"^(?:运单号|運單號|快递单号|快遞單號|物流单号|物流單號|订单号|訂單號|订单编号|訂單編號)"
    r"(?=[:;、+()0-9\s]|$)"
)
_CN_MY_COUNTRY = re.compile(r"马来西亚|馬來西亞|\bmalaysia\b")
_CN_MY_REGION = re.compile(
    r"柔佛|雪兰莪|雪蘭莪|槟城|檳城|吉隆坡|沙巴|砂拉越|"
    r"霹雳|霹靂|马六甲|馬六甲|森美兰|森美蘭|玻璃市|吉打|彭亨|吉兰丹|吉蘭丹|"
    r"登嘉楼|登嘉樓|布城|纳闽|納閩|新山|士姑来|士姑來|古来|古來|加影|"
    r"\b(?:johor|selangor|kuala lumpur|penang|sabah|sarawak)\b"
)
_FOREIGN_COUNTRY = (
    r"(?:singapore|indonesia|brunei(?: darussalam)?|india|people's republic of china|china|"
    r"hong kong|taiwan|united kingdom|united states(?: of america)?|"
    r"australia|new zealand|germany|france|japan|thailand|united arab emirates)"
)
_FOREIGN_TERMINAL = re.compile(
    r"(?:^|[,;]\s*)" + _FOREIGN_COUNTRY + r"(?:[ ,]+[0-9]{4,7})?\s*[.,;]*$"
)
_FOREIGN_POSTAL_TERMINAL = re.compile(
    r"\b" + _FOREIGN_COUNTRY + r"\s+[0-9]{6,7}\s*[.,;]*$"
)
_FOREIGN_CJK_START = re.compile(
    r"^(?:中华人民共和国|中華人民共和國|中国|中國|新加坡|香港|澳门|澳門|台湾|臺灣)"
    r"(?=[\s,，:：;；0-9]|(?:北京|上海|天津|重庆|重慶|广东|廣東|浙江|江苏|江蘇|福建|山东|山東|四川|河南|河北|湖南|湖北|区|區)|$)"
)
_FOREIGN_CJK_TAIL = re.compile(
    r"(?:[ ,，;；]|^)(?:中华人民共和国|中華人民共和國|中国|中國|新加坡|香港|澳门|澳門|台湾|臺灣)"
    r"(?:\s+[0-9]{4,7})?\s*[.。,，;；]*$"
)
_CN_PUBLIC = re.compile(r"机场|機場|火车站|火車站|地铁站|地鐵站|学校|學校|大学|大學|医院|醫院|博物馆|博物館|体育场|體育場")
_CN_ROAD = re.compile(r"[\u3400-\u9fff]{1,16}(?:路|街|巷|大道)")
_CN_LOCATOR = re.compile(r"(?<![0-9])[0-9]{1,5}[a-z]?\s*(?:号|號|室|单元|單元)|(?:门牌|門牌|单位|單位)\s*[a-z]*-?[0-9]{1,5}")
_CN_POSTCODE = re.compile(r"(?<![0-9])[0-9]{5}(?![0-9])")


_MIX_SEP = r"\s*(?:/|\||·|、)\s*"
_MIX_EN_PHONE = r"(?:(?:recipient|sender|emergency|notification|notify)(?:['’]s)?\s+)?(?:phone|tel(?:ephone)?|mobile|contact|whatsapp)(?:\s*(?:no\.?|number))?"
_MIX_EN_ADDRESS = r"(?:(?:recipient|sender)(?:['’]s)?\s+(?:street\s+)?|(?:shipping|ship[ -]?to|ship|postal|mailing|dispatch|delivery|billing|return)\s*)?address"
def _bilingual_label(chinese: re.Pattern[str], english: str) -> re.Pattern[str]:
    # Match two anchors of the same role. Latin and Han scripts have a
    # natural boundary even when OCR drops their space. Do not relax the
    # required end of the complete label or accept arbitrary words.
    core = chinese.pattern[1:chinese.pattern.rfind("(?=")]
    sep = r"(?:" + _MIX_SEP + r"|\s*)"
    return re.compile(r"^(?:" + core + sep + english + "|" + english + sep + core
                      + r")(?=[:;、+()0-9\s]|$)", re.I)


_MIX_PHONE = _bilingual_label(_CN_PHONE, _MIX_EN_PHONE)
_MIX_ADDRESS = _bilingual_label(_CN_ADDRESS, _MIX_EN_ADDRESS)


def has_chinese_phone_label(text: str) -> bool:
    """Recognize a standalone or leading Chinese contact field label."""
    return bool(_MIX_PHONE.match(_clean(text)) or _CN_PHONE.match(_clean(text)))


def has_chinese_address_label(text: str) -> bool:
    """Recognize a standalone or leading Chinese address field label."""
    return bool(_MIX_ADDRESS.match(_clean(text)) or _CN_ADDRESS.match(_clean(text)))


def chinese_label_prefix(text: str) -> tuple[str, str] | None:
    """Return the original leading Chinese field label and remaining raw value."""
    raw = text.lstrip()
    probe = unicodedata.normalize("NFKC", raw)
    for pattern in (_MIX_PHONE, _MIX_ADDRESS, _CN_PHONE, _CN_ADDRESS, _CN_TRACKING):
        match = pattern.match(probe)
        if match is None:
            continue
        if pattern in (_CN_PHONE, _CN_ADDRESS) and re.match(_MIX_SEP, probe[match.end():]):
            # An unresolved bilingual slash is not a single-language field.
            return None
        # Keep raw label/value text for spatial matching and retain source spelling.
        offset = 0
        for cut, char in enumerate(raw, 1):
            offset += len(unicodedata.normalize("NFKC", char))
            if offset >= match.end():
                return raw[:cut].rstrip(), raw[cut:].lstrip(" :;：；、\t")
    return None


def _after_cn_label(text: str, label: re.Pattern[str]) -> str:
    cleaned = _clean(text)
    match = label.match(cleaned)
    return cleaned[match.end():].lstrip(" :;、") if match else cleaned


def has_explicit_foreign_address(value: str) -> bool:
    """Reject a jurisdiction marker bound to the address, not a street or business name."""
    v = _after_cn_label(_after_cn_label(value, _MIX_ADDRESS), _CN_ADDRESS)
    return bool(_FOREIGN_TERMINAL.search(v) or _FOREIGN_POSTAL_TERMINAL.search(v)
                or _FOREIGN_CJK_START.search(v) or _FOREIGN_CJK_TAIL.search(v))


def is_malaysian_cjk_address(value: str) -> bool:
    """A CJK locator requires an independently supported Malaysian address."""
    v = _after_cn_label(_after_cn_label(value, _MIX_ADDRESS), _CN_ADDRESS)
    if has_explicit_foreign_address(v) or _CN_PUBLIC.search(v):
        return False
    country = bool(_CN_MY_COUNTRY.search(v))
    # Do not treat a locality embedded in a street or company name as a
    # second geographic clue (e.g., "槟城路" or "Jalan Johor").
    region = any(not re.match(r"(?:路|街|巷|大道|公司|銀行|银行|分行)", v[m.end():])
                 and not re.search(r"\b(?:jalan|lorong|persiaran|taman|kampung)\s+$", v[:m.start()])
                 for m in _CN_MY_REGION.finditer(v))
    jurisdiction = (country and region) or ((country or region) and bool(_CN_POSTCODE.search(v)))
    return bool(jurisdiction and _CN_LOCATOR.search(v)
                and (_CN_ROAD.search(v) or address_structure(v).street))


@lru_cache(maxsize=2)
def load_rules(version: str = RULES_VERSION) -> dict:
    if version not in {"my_v1", RULES_VERSION}:
        raise ValueError("UNKNOWN_RULE_VERSION")
    data = json.loads(RULES_PATH.with_name(f"{version}.json").read_text(encoding="utf-8"))
    if data["version"] != version:
        raise ValueError("RULE_VERSION_MISMATCH")
    ids = set()
    for rule in data["rules"]:
        if not {"id", "evidence_code", "category", "regex", "language", "polarity", "priority", "weight", "provenance", "examples"} <= rule.keys():
            raise ValueError("INVALID_RULE_SCHEMA")
        re.compile(rule["regex"])
        if rule["id"] in ids:
            raise ValueError("DUPLICATE_RULE")
        ids.add(rule["id"])
    return data


def normalize_v1(text: str) -> str:
    """Exact normalization used by the existing trained v1 feature pipeline."""
    text = unicodedata.normalize("NFKC", text).casefold()
    text = re.sub(r"\s+", " ", text).strip()
    return re.sub(r"(?<=\d)o+|o+(?=\d)", lambda match: "0" * len(match.group(0)), text)


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", text).casefold()).strip()


def normalize(text: str) -> str:
    """Normalize text but coerce OCR O only inside an otherwise numeric token."""
    text = _clean(text)
    return re.sub(r"(?<!\w)[0-9o]*[0-9][0-9o]*(?!\w)",
                  lambda match: match[0].replace("o", "0"), text)


@lru_cache(maxsize=1)
def _patterns() -> dict[str, re.Pattern[str]]:
    return {rule["id"]: re.compile(rule["regex"], re.IGNORECASE)
            for rule in load_rules()["rules"]}


def phone_shape(candidate: str) -> str | None:
    """Accept a complete Malaysian phone value, not a substring in unrelated text."""
    value = normalize(candidate).translate(str.maketrans("‐‑‒–—−", "------"))
    value = re.sub(r"\s*-\s*", "-", value)
    for name in ("mobile", "landline"):
        if _patterns()[f"phone_{name}"].fullmatch(value):
            return name
    return None


def phone_field_shape(text: str) -> str | None:
    """Allow one known leading field cue only if the remaining value fits exactly."""
    value = _after_cn_label(normalize(text), _MIX_PHONE)
    stripped = _INLINE_PHONE.sub("", value, count=1)
    return phone_shape(_after_cn_label(stripped, _CN_PHONE))


def is_bare_postcode(candidate: str) -> bool:
    """Exactly five ASCII digits after Unicode normalization, without OCR coercion."""
    value = _clean(candidate)
    if re.fullmatch(r"[0-9]{5}", value):
        return True
    codes = []
    label = re.compile(
        r"^(?:post\s*code|poskod|zip(?:\s+code)?)(?:\s*(?:only|sahaja))?"
        r"\s*[:：-]?\s*([0-9]{5})(?:\s+|$)"
    )
    while value:
        match = label.match(value)
        if match is None:
            break
        codes.append(match.group(1))
        value = value[match.end():].strip()
    # Alternate OCR passes can duplicate a complete postcode line. Accept
    # only repeated, explicitly labelled copies of the same five digits.
    return bool(codes and not value and len(set(codes)) == 1)


@dataclass(frozen=True)
class AddressStructure:
    street: bool
    locator: bool
    residential: bool
    building: bool
    postal: bool

    @property
    def credible(self) -> bool:
        """An anchored street, or a residential building with a unit/house locator."""
        return (self.street and self.locator) or (self.residential and self.locator)

    @property
    def potential(self) -> bool:
        """More than an isolated postcode, keyword, unit or public road."""
        return self.credible or (self.street and (self.postal or self.building or self.residential))


def address_structure(candidate: str) -> AddressStructure:
    flags = set()
    # OCR engines often return one box for a whole row and omit the spaces
    # between a locator, a road cue and the road name. Restore only boundaries
    # around a small set of recognized civic markers for structural parsing.
    # Keep the original observed value untouched for display and association.
    value = unicodedata.normalize("NFKC", candidate)
    value = re.sub(r"(?i)\b(unit)(?=[0-9]{1,4}(?:\s*[-/]\s*[a-z0-9]+)?)", r"\1 ", value)
    value = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", value)
    value = re.sub(r"(?<=[A-Za-z])(?=[0-9]{5}(?![0-9]))", " ", value)
    value = re.sub(r"(?<=\d)(?=[A-Z])", " ", value)
    value = re.sub(r"(?i)(?<=\d)(?=jalan|lorong|persiaran|taman|kampung)", " ", value)
    value = re.sub(r"(?i)(jalan|lorong|persiaran|taman|kampung)(?=[a-z])", r"\1 ", value)
    value = normalize(value)
    for instance in _patterns()["address_component"].finditer(value):
        key = instance.lastgroup
        if key == "locator" and not re.search(r"[0-9]", instance[0]):
            continue
        flags.add(key)
    # A numbered building block is a locator when it is paired with a
    # recognized street/residential component. A bare block label alone is
    # still insufficient to form a credible address.
    if re.search(r"\b(?:blok|block)\s+[a-z]?-?[0-9]{1,4}[a-z]?\b", value, re.I):
        flags.add("locator")
    if re.search(r"\brumah\s*[0-9]{1,5}[a-z]?\b", value, re.I):
        flags.add("locator")
    if re.search(
        r"\b(?:apartment|apartmen|condominium|kondominium|residence|residensi)"
        r"\s+[a-z]?-?[0-9]{1,4}[a-z]?\b", value, re.I
    ):
        flags.add("locator")
    return AddressStructure(*(flag in flags for flag in ("street", "locator", "residential", "building", "postal")))


def evidence(candidate: str, context: str = "", *, rules_version: str = RULES_VERSION) -> list[Evidence]:
    if rules_version == "my_v1":
        value, surrounding = normalize_v1(candidate), normalize_v1(context)
        phone_kind = None
    elif rules_version == RULES_VERSION:
        value, surrounding = normalize(candidate), normalize(context)
        phone_kind = phone_field_shape(candidate)
    else:
        raise ValueError("UNKNOWN_RULE_VERSION")
    found = []
    for rule in load_rules(rules_version)["rules"]:
        rid = rule["id"]
        source = value if rid in _VALUE_RULES else f"{surrounding} {value}"
        if rules_version == RULES_VERSION and rid in _PHONE_IDS:
            matched = rid == f"phone_{phone_kind}"
        else:
            matched = bool(re.search(rule["regex"], source, re.IGNORECASE))
            if rules_version == RULES_VERSION and rid == "reference" and not matched:
                # A spatially bound label may arrive without its delimiter.
                matched = bool(re.fullmatch(r"tracking", surrounding))
        if matched:
            found.append(Evidence(rule["evidence_code"], "strong" if rule["priority"] >= 80 else "moderate",
                                  rule["polarity"], rid))
    if rules_version == RULES_VERSION:
        compact_labels = []
        for text in (candidate, context):
            leading = re.split(r"[:;\uff1a\uff1b]", normalize(text), maxsplit=1)[0]
            words = leading.split()
            compact_labels.extend(
                re.sub(r"[\W_]+", "", " ".join(words[:count]))
                for count in range(1, min(4, len(words)) + 1)
            )
        if not any(item.code in _ADDRESS_CUES for item in found):
            if any(label in _COLLAPSED_ADDRESS_LABELS_EN for label in compact_labels):
                found.append(Evidence("CUE_ADDRESS_EN", "strong", "positive", "collapsed_address_field_label"))
            elif any(label in _COLLAPSED_ADDRESS_LABELS_MS for label in compact_labels):
                found.append(Evidence("CUE_ALAMAT_MS", "strong", "positive", "collapsed_address_field_label"))
        if not any(item.code in _PHONE_CUES for item in found):
            if any(label in _COLLAPSED_PHONE_LABELS_EN for label in compact_labels):
                found.append(Evidence("CUE_PHONE_EN", "strong", "positive", "collapsed_phone_field_label"))
            elif any(label in _COLLAPSED_PHONE_LABELS_MS for label in compact_labels):
                found.append(Evidence("CUE_TELEFON_MS", "strong", "positive", "collapsed_phone_field_label"))
        if is_malaysian_cjk_address(value) and not any(item.code == "ADDRESS_COMPONENT_MY" for item in found):
            found.append(Evidence("ADDRESS_COMPONENT_MY", "moderate", "positive", "my_cjk_regional_locator"))
        if _CN_TRACKING.match(surrounding) or _CN_TRACKING.match(value):
            found.append(Evidence("NEGATIVE_REFERENCE", "strong", "negative", "zh_tracking_field"))
    return found


def cjk_address_component(text: str) -> bool:
    """Identify a structurally useful CJK address continuation, not lone fragments."""
    value = _clean(text)
    if (not re.search(r"[\u3400-\u9fff]", value) or chinese_label_prefix(value)
            or has_explicit_foreign_address(value) or _CN_PUBLIC.search(value)
            or any(ev.code in _HARD_NEGATIVES for ev in evidence(value))):
        return False
    if _CN_LOCATOR.search(value) and (_CN_ROAD.search(value) or address_structure(value).street):
        return True
    return bool(_CN_POSTCODE.search(value)
                and (_CN_MY_COUNTRY.search(value) or _CN_MY_REGION.search(value)))


def localized_chinese_field(value: str, label: str) -> str | None:
    """Semantic eligibility only; caller must establish geometry and OCR quality."""
    parsed = chinese_label_prefix(label)
    if parsed is None or parsed[1].strip():
        return None
    if any(ev.code in _HARD_NEGATIVES or ev.code == "PUBLIC_LOCATION"
           for ev in evidence(value, label)):
        return None
    if has_chinese_phone_label(label):
        return "PHONE" if phone_shape(value) is not None else None
    if not has_chinese_address_label(label) or has_explicit_foreign_address(value):
        return None
    clean = _clean(value)
    if _CN_PUBLIC.search(clean):
        return None
    if is_malaysian_cjk_address(value):
        return "ADDRESS"
    structure = address_structure(value)
    local = bool(_CN_MY_COUNTRY.search(clean) or any(
        not re.match(r"(?:路|街|巷|大道|公司|銀行|银行|分行)", clean[m.end():])
        and not re.search(r"\b(?:jalan|lorong|persiaran|taman|kampung)\s+$", clean[:m.start()])
        for m in _CN_MY_REGION.finditer(clean)
    ))
    return "ADDRESS" if structure.credible and local else None


def rule_decision(candidate: str, context: str = "", format_only: bool = False) -> tuple[str, list[Evidence]]:
    ev = evidence(candidate, "" if format_only else context)
    codes = {e.code for e in ev}
    phone = "PHONE_FORMAT_MY" in codes
    chinese_prefix = chinese_label_prefix(candidate)
    address_value = chinese_prefix[1] if chinese_prefix is not None else candidate
    # Keep source capitalization until address_structure restores OCR-collapsed
    # camel-case boundaries such as a building marker followed by its unit.
    addr = address_structure(address_value)
    cjk_address = is_malaysian_cjk_address(candidate)
    foreign = has_explicit_foreign_address(candidate)
    if format_only:
        return ("PHONE" if phone else "ADDRESS" if addr.potential or cjk_address else "NON_SENSITIVE"), ev
    phone_cue = bool(codes & _PHONE_CUES)
    address_cue = bool(codes & _ADDRESS_CUES)
    cn_phone = has_chinese_phone_label(context) or has_chinese_phone_label(candidate)
    cn_address = has_chinese_address_label(context) or has_chinese_address_label(candidate)
    explicit_phone = (phone_cue or cn_phone) and phone
    explicit_address = (address_cue or cn_address) and (addr.potential or cjk_address)
    foreign_or_public_cjk = foreign or (cn_address and bool(_CN_PUBLIC.search(normalize(candidate))))
    hard_negative = bool(codes & _HARD_NEGATIVES)
    public = "PUBLIC_LOCATION" in codes
    if hard_negative:
        return ("UNCERTAIN" if explicit_phone or explicit_address else "NON_SENSITIVE"), ev
    if explicit_phone and explicit_address:
        return "UNCERTAIN", ev
    if foreign and addr.potential:
        return "UNCERTAIN", ev
    if public and addr.potential:
        return ("UNCERTAIN" if explicit_address or addr.residential else "NON_SENSITIVE"), ev
    if explicit_phone:
        return "PHONE", ev
    if explicit_address:
        return ("ADDRESS" if (addr.credible or cjk_address) and not foreign_or_public_cjk else "UNCERTAIN"), ev
    if any(e.polarity == "negative" for e in ev):
        return "NON_SENSITIVE", ev
    if phone:
        return "PHONE", ev
    if addr.potential or cjk_address:
        return ("ADDRESS" if addr.credible and addr.residential and addr.postal and not foreign_or_public_cjk else "UNCERTAIN"), ev
    return "NON_SENSITIVE", ev
