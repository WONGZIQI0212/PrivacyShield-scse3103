from backend.app.ai.rules import rule_decision, normalize, evidence


def test_phone_and_context_conflict():
    assert rule_decision("012-345 6789", "Tel:")[0] == "PHONE"
    assert rule_decision("012-345 6789", "Order ID")[0] == "NON_SENSITIVE"
    assert rule_decision("012-345 6789", "Telefon: Order ID")[0] == "UNCERTAIN"


def test_address_and_public_location():
    assert rule_decision("No. 18, Jalan Contoh, Taman Demo 80000", "Alamat:")[0] == "ADDRESS"
    assert rule_decision("Jalan Contoh", "University campus")[0] == "NON_SENSITIVE"
    assert rule_decision("No. 18, Jalan Contoh", "")[0] == "UNCERTAIN"


def test_legitimate_delivery_location_label_requires_complete_address_structure():
    assert rule_decision("No. 18 Jalan Contoh 1 Taman Demo 43000", "Delivery location")[0] == "ADDRESS"
    assert rule_decision("University Museum", "Delivery location")[0] == "NON_SENSITIVE"


def test_normalization_preserves_words():
    assert normalize("O12\u00a0 345") == "012 345"
    assert normalize("8oo00") == "80000"
    assert normalize("ORDER") == "order"


def test_malay_recipient_phone_label_does_not_create_address_cue():
    codes = {item.code for item in evidence("Hubungi penerima")}
    assert "CUE_TELEFON_MS" in codes
    assert "CUE_ALAMAT_MS" not in codes


def test_collapsed_malay_delivery_phone_label_is_a_phone_cue():
    codes = {item.code for item in evidence("016-246 8135", "Telefonuntukpenghantaran")}
    assert "CUE_TELEFON_MS" in codes
    assert "CUE_ALAMAT_MS" not in codes
    assert rule_decision("016-246 8135", "Telefonuntukpenghantaran")[0] == "PHONE"


def test_collapsed_malay_phone_label_never_reclassifies_tracking_id():
    codes = {item.code for item in evidence("741820963115", "IDJejak")}
    assert "NEGATIVE_REFERENCE" in codes
    assert rule_decision("741820963115", "IDJejak")[0] == "NON_SENSITIVE"


def test_malay_address_for_recipient_is_a_collapsed_address_cue():
    codes = {item.code for item in evidence("No. 18 Jalan Contoh 43000", "Alamatuntukpenerima")}
    assert "CUE_ALAMAT_MS" in codes
    assert rule_decision("No. 18 Jalan Contoh 43000", "Alamatuntukpenerima")[0] == "ADDRESS"


def test_invalid_010_mobile_prefix_is_not_a_phone():
    from backend.app.ai.rules import phone_shape

    assert phone_shape("010-492 8574") is None
    assert rule_decision("010-492 8574", "Telefon:")[0] != "PHONE"


def test_delivery_contact_number_is_recognized_when_ocr_collapses_spaces():
    codes = {item.code for item in evidence("014-246 8135", "Deliverycontactnumber")}
    assert "CUE_PHONE_EN" in codes
    assert rule_decision("014-246 8135", "Deliverycontactnumber")[0] == "PHONE"


def test_address_structure_restores_missing_unit_boundary_without_rewriting_text():
    from backend.app.ai.rules import address_structure

    assert address_structure("Unit83-A,JalanSampel").credible
