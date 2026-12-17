from backend.app.ai.rules import rule_decision, normalize


def test_phone_and_context_conflict():
    assert rule_decision("012-345 6789", "Tel:")[0] == "PHONE"
    assert rule_decision("012-345 6789", "Order ID")[0] == "NON_SENSITIVE"
    assert rule_decision("012-345 6789", "Telefon: Order ID")[0] == "UNCERTAIN"


def test_address_and_public_location():
    assert rule_decision("No. 18, Jalan Contoh, Taman Demo 80000", "Alamat:")[0] == "ADDRESS"
    assert rule_decision("Jalan Contoh", "University campus")[0] == "NON_SENSITIVE"
    assert rule_decision("No. 18, Jalan Contoh", "")[0] == "UNCERTAIN"


def test_normalization_preserves_words():
    assert normalize("O12\u00a0 345") == "012 345"
    assert normalize("8oo00") == "80000"
    assert normalize("ORDER") == "order"
