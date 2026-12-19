import pytest

from backend.app.ai.rules import (
    address_structure, evidence, is_bare_postcode, normalize, normalize_v1,
    phone_shape, rule_decision,
)


@pytest.mark.parametrize("value,kind", [
    ("(03) 2468 1357", "landline"), ("（03）　2468−1357", "landline"),
    ("+60 (3) 2468-1357", "landline"), ("082-246 813", "landline"),
    ("0162468135", "mobile"), ("011 2468 1357", "mobile"),
    ("+60 16-246 8135", "mobile"), ("O16 246 8135", "mobile"),
    ("03 - 24 68 13 57", "landline"),
])
def test_exact_phone_shapes(value, kind):
    assert phone_shape(value) == kind
    assert rule_decision(value)[0] == "PHONE"


@pytest.mark.parametrize("value", [
    "(03 2468 1357", "03) 2468 1357", "((03)) 2468 1357",
    "(RM 03) 2468 1357", "(03) 2468", "01624681357", "0112468135",
    "10162468135", "MY0162468135", "0162468135 extension 333",
    "42-0162468135", "016--2468135", "016-XXX XXXX", "60031624681357",
])
def test_phone_rejects_partial_placeholder_or_wrapped_ids(value):
    assert phone_shape(value) is None
    assert rule_decision(value, "Tel:")[0] != "PHONE"


@pytest.mark.parametrize("negative", [
    "Tracking:", "Tracking No.:", "No. penjejakan:", "Waybill No.",
    "Order ID:", "Invoice:", "Ref:", "Serial:", "SKU:", "Student ID:",
    "Bank Account:", "No. akaun:",
])
def test_same_digits_require_local_context(negative):
    value = "0162468135"
    assert rule_decision(value, "WhatsApp:")[0] == "PHONE"
    assert rule_decision(value, negative)[0] == "NON_SENSITIVE"
    assert rule_decision(value, "Telefon: " + negative)[0] == "UNCERTAIN"
    # Another field analyzed separately must not inherit this negative.
    assert rule_decision(value, "Emergency Contact:")[0] == "PHONE"


def test_tracking_noise_requires_a_field_cue_not_a_shipping_verb():
    value = "0162468135"
    assert rule_decision(value, "Track a parcel online")[0] == "PHONE"
    assert rule_decision(value, "The page is tracking movement")[0] == "PHONE"
    assert any(e.code == "NEGATIVE_REFERENCE" for e in evidence("MY261234567", "Tracking"))
    assert {e.code for e in evidence(value, "Tracking:")} == {"PHONE_FORMAT_MY", "NEGATIVE_REFERENCE"}
    assert not any(e.code == "NEGATIVE_REFERENCE" for e in evidence(value, "Tracking:", rules_version="my_v1"))


@pytest.mark.parametrize("value", [
    "No. 47 Jalan Ilustrasi", "Unit B-17 Persiaran Ilustrasi",
    "Unit C - 83 Lorong Ilustrasi", "No. 34 Kampung Contoh",
    "Unit 17 Condominium Ilustrasi",
])
def test_local_delivery_cue_requires_structured_address(value):
    assert address_structure(value).credible
    assert rule_decision(value, "Delivery Address:")[0] == "ADDRESS"


@pytest.mark.parametrize("value", [
    "Unit", "Unit A-123", "50000", "Floor 9", "Jalan Ilustrasi", "",
])
def test_address_label_or_fragment_alone_cannot_confirm(value):
    assert rule_decision(value, "Address:")[0] != "ADDRESS"


def test_public_or_unlabelled_never_confirms_weak_residential_evidence():
    assert rule_decision("No. 41 Jalan Ilustrasi", "")[0] == "UNCERTAIN"
    assert rule_decision("Jalan Ilustrasi", "Station:")[0] == "NON_SENSITIVE"
    assert rule_decision("No. 41 Jalan Ilustrasi", "Delivery Address: University campus")[0] == "UNCERTAIN"
    assert rule_decision("Unit 8 Condominium Ilustrasi, 50000", "")[0] == "ADDRESS"


def test_postcode_is_bare_only_as_a_complete_literal_value():
    assert is_bare_postcode("　８１０００ ")
    assert not is_bare_postcode("81O00")
    assert not is_bare_postcode("81000 Kulai")
    assert rule_decision("81000")[0] == "NON_SENSITIVE"
    assert is_bare_postcode("Postcode: 43000")
    assert is_bare_postcode("Poskod: 43000")
    assert is_bare_postcode("Postcode only: 43000")
    assert is_bare_postcode("Poskod sahaja: 43000")
    assert is_bare_postcode("Poskodsahaja 43000 Poskod sahaja 43000")
    assert not is_bare_postcode("Postcode: 43000 Kajang")
    assert rule_decision("Postcode: 43000")[0] == "NON_SENSITIVE"
    value = "No. 88 Jalan Ilustrasi, 81000 Kulai"
    assert address_structure(value).postal
    assert rule_decision(value, "Alamat")[0] == "ADDRESS"


def test_malay_tracking_id_is_negative_context_even_when_ocr_joins_words():
    codes = {item.code for item in evidence("IDJejak741820963115 LaluanKL-12")}
    assert "NEGATIVE_REFERENCE" in codes
    assert rule_decision("IDJejak741820963115 LaluanKL-12", "")[0] == "NON_SENSITIVE"


def test_legacy_normalization_is_frozen():
    assert normalize("O12\\u00a0 345".replace("\\u00a0", "\u00a0")) == "012 345"
    assert normalize("demo2") == "demo2"
    assert normalize_v1("demo2") == "dem02"
    assert not any(e.code == "PHONE_FORMAT_MY" for e in evidence("(03) 2468 1357", rules_version="my_v1"))
    assert any(e.code == "PHONE_FORMAT_MY" for e in evidence("(03) 2468 1357"))



@pytest.mark.parametrize("label", ["电话", "手機號碼", "收件人电话：", "緊急聯絡電話:", "联络电话；"])
def test_optional_chinese_phone_cue_local_and_mixed(label):
    from backend.app.ai.rules import has_chinese_phone_label
    assert has_chinese_phone_label(label)
    assert rule_decision("0162468135", label)[0] == "PHONE"
    assert rule_decision("0086 13800000000", label)[0] != "PHONE"
    assert rule_decision("13800000000", label)[0] != "PHONE"
    ev = evidence("0162468135", label)
    assert not any(e.code.startswith("CUE_") for e in ev)
    assert any(e.code == "PHONE_FORMAT_MY" for e in ev)


def test_optional_chinese_labels_stay_at_start_of_field():
    from backend.app.ai.rules import has_chinese_address_label, has_chinese_phone_label
    assert has_chinese_address_label("收貨地址：")
    assert has_chinese_address_label("地址: No. 47 Jalan Ilustrasi")
    assert not has_chinese_address_label("查询地址")
    assert not has_chinese_address_label("地址簿")
    assert not has_chinese_phone_label("查询电话")
    assert not has_chinese_phone_label("手机壳")
    assert rule_decision("电话： （03）2468 1357")[0] == "PHONE"
    assert rule_decision("0162468135", "運單號：")[0] == "NON_SENSITIVE"


def test_optional_cjk_address_requires_malaysian_locality_postcode_road_and_locator():
    from backend.app.ai.rules import is_malaysian_cjk_address
    value = "馬來西亞 柔佛州 士姑來 81300 示例路18號"
    assert is_malaysian_cjk_address(value)
    assert rule_decision(value, "收件地址：")[0] == "ADDRESS"
    assert {e.code for e in evidence(value, "收件地址：")} == {"ADDRESS_COMPONENT_MY"}
    assert rule_decision("No. 47 Jalan Ilustrasi", "地址：")[0] == "ADDRESS"
    assert rule_decision("中国 广东省 深圳 518000 示例路18号", "地址：")[0] != "ADDRESS"
    assert rule_decision("示例路18号", "地址：")[0] != "ADDRESS"
    assert rule_decision("馬來西亞 81300 示例大學 示例路18號", "地址：")[0] != "ADDRESS"
    assert not is_malaysian_cjk_address("馬來西亞 81300 示例路")

def test_chinese_prefix_exposes_original_label_and_value_for_spatial():
    from backend.app.ai.rules import chinese_label_prefix
    assert chinese_label_prefix("  收件人電話號碼： （03）2468 1357  ") == ("收件人電話號碼", "（03）2468 1357  ")
    assert chinese_label_prefix("收件地址：No. 18 Jalan Ilustrasi") == ("收件地址", "No. 18 Jalan Ilustrasi")
    assert chinese_label_prefix("物流單號：001122") == ("物流單號", "001122")
    assert chinese_label_prefix("地址") == ("地址", "")
    assert chinese_label_prefix("地址簿") is None


@pytest.mark.parametrize("text", ["Tel(03) 2468 1357", "Tel (03) 2468 1357", "Tel. (03) 2468 1357"])
def test_phone_field_without_colon_retains_complete_bracketed_value(text):
    from backend.app.ai.rules import phone_field_shape
    assert phone_field_shape(text) == "landline"
    assert phone_shape(text) is None
    assert rule_decision(text)[0] == "PHONE"


@pytest.mark.parametrize("text", [
    "Hotel(03) 2468 1357", "Last call Tel(03) 2468 1357", "Tel(03 2468 1357",
    "Tel(03) 2468 1357 Order ID 11", "Tel(03) 2468",
])
def test_phone_field_boundary_does_not_extract_substrings(text):
    from backend.app.ai.rules import phone_field_shape
    assert phone_field_shape(text) is None
    assert rule_decision(text)[0] != "PHONE"


@pytest.mark.parametrize("value,label", [
    ("No. 88 Jalan Besar, Singapore 209001", "Delivery address"),
    ("No. 12 Jalan Test, India 110001", "Address"),
    ("No. 42 Jalan Demo, London, United Kingdom", "Address"),
    ("No. 12 Jalan Test, Malaysia, India 110001", "Address"),
    ("中国广东省 深圳 518000 示例路18号", "地址："),
])
def test_explicit_foreign_jurisdiction_never_confirms(value, label):
    from backend.app.ai.rules import has_explicit_foreign_address
    assert has_explicit_foreign_address(value)
    assert rule_decision(value, label)[0] != "ADDRESS"


@pytest.mark.parametrize("value", [
    "No. 48 Jalan India", "No. 48 Jalan India 1, 50000 Kuala Lumpur, Malaysia",
    "No. 48 Jalan Ilustrasi, India Manufacturing Sdn Bhd, 50000 Kuala Lumpur",
    "中國銀行 大廈 馬來西亞 81300 示例路18號",
])
def test_country_name_as_street_or_company_is_not_a_jurisdiction_gate(value):
    from backend.app.ai.rules import has_explicit_foreign_address
    assert not has_explicit_foreign_address(value)


@pytest.mark.parametrize("value", [
    "马来西亚 槟城 实例街26号",
    "馬來西亞 雪蘭莪 模擬路42號",
    "Malaysia Sabah 示範巷31號",
    "柔佛 81300 虚构街19号",
])
def test_optional_cjk_country_plus_independent_region_or_postcode(value):
    from backend.app.ai.rules import is_malaysian_cjk_address
    assert is_malaysian_cjk_address(value)
    assert rule_decision(value, "收件地址：")[0] == "ADDRESS"


@pytest.mark.parametrize("value", [
    "马来西亚 实例街26号", "槟城 实例街26号", "馬來西亞 虛構州 實例街26號",
    "馬來西亞 沙巴 示範巷", "馬來西亞 沙巴 31號",
    "中國廣東省 馬來西亞 槟城 示范路31號",
    "馬來西亞 槟城 市立醫院 示例路31號",
    "馬來西亞 槟城路31號", "Malaysia Jalan Johor 31號",
])
def test_optional_cjk_missing_or_conflicting_anchors_still_cannot_confirm(value):
    from backend.app.ai.rules import is_malaysian_cjk_address
    assert not is_malaysian_cjk_address(value)
    assert rule_decision(value, "地址：")[0] != "ADDRESS"


@pytest.mark.parametrize("label", ["收件人電話 / Recipient Phone", "Mobile | 手機號碼", "聯絡電話", "寄件人电话"])
def test_bound_mixed_phone_label_requires_exact_malaysian_value(label):
    from backend.app.ai.rules import localized_chinese_field, chinese_label_prefix, phone_field_shape
    assert localized_chinese_field("(03) 5241 6738", label) == "PHONE"
    assert phone_field_shape(f"{label}： (03) 5241 6738") == "landline"
    assert chinese_label_prefix(f"{label}： +60 16 524 6738")[1] == "+60 16 524 6738"
    assert localized_chinese_field("+86 13800000000", label) is None


@pytest.mark.parametrize("label", ["收貨地址 / Delivery Address", "Recipient Address | 收件地址", "寄件人地址"])
def test_bound_mixed_address_needs_independent_locality(label):
    from backend.app.ai.rules import localized_chinese_field, chinese_label_prefix
    assert localized_chinese_field("No. 62 Lorong Rekaan, Johor 81300", label) == "ADDRESS"
    assert localized_chinese_field("馬來西亞 沙巴 示範路29號", label) == "ADDRESS"
    assert chinese_label_prefix(f"{label}： No. 62 Lorong Rekaan, Johor")[1].startswith("No. 62")
    assert localized_chinese_field("No. 62 Lorong Rekaan, Singapore 219999", label) is None
    assert localized_chinese_field("No. 62 Lorong Rekaan", label) is None
    assert localized_chinese_field("Malaysia Jalan Johor 29號", label) is None


@pytest.mark.parametrize("label", ["查询电话", "手機殼", "电话 / Address", "地址簿", "地址：查詢", "快遞單號", "電話 物流單號"])
def test_conflicting_or_unrelated_chinese_text_is_not_a_bound_label(label):
    from backend.app.ai.rules import localized_chinese_field
    assert localized_chinese_field("0165246738", label) is None
    assert localized_chinese_field("No. 62 Lorong Rekaan, Johor", label) is None


def test_cjk_address_continuation_needs_address_structure_not_footer():
    from backend.app.ai.rules import cjk_address_component, chinese_label_prefix
    assert cjk_address_component("示範巷28號")
    assert cjk_address_component("81300 柔佛州 新山")
    assert not cjk_address_component("81300")
    assert not cjk_address_component("柔佛州")
    assert not cjk_address_component("易碎物品 小心搬运")
    assert not cjk_address_component("物流單號：示範巷28號")
    assert not cjk_address_component("收件地址 / Shipping Address：示範巷28號")
    assert not cjk_address_component("中國廣東省 深圳 518000 示例路18號")
    assert chinese_label_prefix("收件地址 / Shipping Address：示範巷28號") == ("收件地址 / Shipping Address", "示範巷28號")
    assert chinese_label_prefix("Shipping Address / 收件地址：示範巷28號") == ("Shipping Address / 收件地址", "示範巷28號")
    assert chinese_label_prefix("电话 / Tracking：0165246738") is None


@pytest.mark.parametrize("label", [
    "联系方式", "聯絡方式", "Notification Phone / 聯絡方式",
    "聯繫方式 / Contact Number", "寄件人联络方式 / Sender Phone", "联系方式/Contactnumber",
])
def test_contact_descriptors_require_a_complete_malaysian_number(label):
    from backend.app.ai.rules import localized_chinese_field
    assert localized_chinese_field("(03) 5742 8691", label) == "PHONE"
    assert localized_chinese_field("example@example.test", label) is None
    assert localized_chinese_field("@example", label) is None
    assert localized_chinese_field("+86 13800000000", label) is None


@pytest.mark.parametrize("label", [
    "邮寄地址", "郵遞地址 / Postal Address", "Dispatch Address / 寄送地址",
    "Ship-to Address / 配送地址", "收件地址 / Recipient’s Street Address", "ShiptoAddress/郵寄地址",
])
def test_postal_aliases_require_malaysian_private_address(label):
    from backend.app.ai.rules import localized_chinese_field
    assert localized_chinese_field("No. 59 Lorong Ilustrasi, Selangor 43000", label) == "ADDRESS"
    assert localized_chinese_field("馬來西亞 霹靂 示範路32號", label) == "ADDRESS"
    assert localized_chinese_field("馬來西亞 霹靂 市立醫院 示範路32號", label) is None
    assert localized_chinese_field("No. 59 Lorong Ilustrasi, Singapore 219999", label) is None


@pytest.mark.parametrize("value", [
    "No.18JalanContoh",
    "no.18jalancontoh",
    "No.18JalanContohTamanRekaan",
])
def test_address_structure_recovers_ocr_collapsed_malay_word_boundaries(value):
    from backend.app.ai.rules import address_structure
    structure = address_structure(value)
    assert structure.street and structure.locator and structure.credible
    assert rule_decision(value, "Alamat Penghantaran:")[0] == "ADDRESS"


def test_collapsed_malay_field_label_still_supplies_address_cue():
    value = "No.27LorongRekaan"
    assert "CUE_ALAMAT_MS" in {item.code for item in evidence(value, "AlamatPenghantaran")}
    assert rule_decision(value, "AlamatPenghantaran")[0] == "ADDRESS"


@pytest.mark.parametrize("label", [
    "DeliveryAddress", "ShippingAddress", "RecipientAddress", "ShiptoAddress",
])
def test_collapsed_english_address_field_is_explicit(label):
    from backend.app.ai.spatial import has_explicit_address_label
    value = "No. 18 Jalan Contoh"
    assert has_explicit_address_label(label)
    assert "CUE_ADDRESS_EN" in {item.code for item in evidence(value, label)}
    assert rule_decision(value, label)[0] == "ADDRESS"


def test_hyphenated_ship_to_address_alias_is_explicit_after_ocr_normalization():
    from backend.app.ai.spatial import has_explicit_address_label
    label = "Ship-to Address"
    assert has_explicit_address_label(label)
    assert "CUE_ADDRESS_EN" in {item.code for item in evidence("Unit C-18 Jalan Reka", label)}


def test_field_cue_survives_neighbor_context_after_the_label():
    from backend.app.ai.spatial import has_explicit_address_label
    context = "Ship-toAddress parcel service"
    assert has_explicit_address_label(context)
    assert "CUE_ADDRESS_EN" in {item.code for item in evidence("Unit C-18 Jalan Reka", context)}


@pytest.mark.parametrize("value", [
    "Blok D-7, Taman Rekaan",
    "Block C-18, Jalan Simulasi",
])
def test_numbered_building_block_is_locator_only_with_street_structure(value):
    from backend.app.ai.rules import address_structure
    structure = address_structure(value)
    assert structure.locator and structure.street and structure.credible
    assert not address_structure("Block 5").credible


def test_rule_classifier_preserves_case_for_collapsed_address_structure():
    value = "BlokD7TamanRekaanPahang26000"
    assert address_structure(value).credible
    assert rule_decision(value, "AlamatRumah")[0] == "ADDRESS"


def test_malay_rumah_number_is_a_locator_when_paired_with_a_street():
    value = "Rumah 18 Lorong Ujian"
    structure = address_structure(value)
    assert structure.locator and structure.street and structure.credible
    assert rule_decision(value, "Alamat Penerima")[0] == "ADDRESS"


@pytest.mark.parametrize(("label", "cue"), [
    ("RecipientMobile", "CUE_PHONE_EN"),
    ("SenderTelephone", "CUE_PHONE_EN"),
    ("TelefonPenerima", "CUE_TELEFON_MS"),
])
def test_collapsed_phone_field_label_retains_language_cue(label, cue):
    value = "014-782 4900"
    codes = {item.code for item in evidence(value, label)}
    assert cue in codes
    assert "CUE_ADDRESS_EN" not in codes
    assert rule_decision(value, label)[0] == "PHONE"


@pytest.mark.parametrize("label", ["TelefonPenerima", "TelefonPengirim", "NomborTelefonPenerima"])
def test_collapsed_malay_phone_labels_are_spatially_explicit(label):
    from backend.app.ai.spatial import has_explicit_phone_label
    assert has_explicit_phone_label(label)


@pytest.mark.parametrize("label", [
    "Nombor Telefon", "NomborTelefon", "Telefon Bimbit", "TelefonBimbit",
])
def test_standard_malay_phone_aliases_accept_spaced_and_collapsed_ocr(label):
    from backend.app.ai.spatial import has_explicit_phone_label
    value = "018 330 7712"
    assert has_explicit_phone_label(label)
    assert "CUE_TELEFON_MS" in {item.code for item in evidence(value, label)}
    assert rule_decision(value, label)[0] == "PHONE"


def test_collapsed_address_recovery_does_not_make_a_road_word_sensitive():
    assert not address_structure("jalananjauh").credible
    assert rule_decision("JalananJauh", "Alamat:")[0] != "ADDRESS"
