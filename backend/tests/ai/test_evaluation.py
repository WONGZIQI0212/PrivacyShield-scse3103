from evaluation.data.generate import generate
from evaluation.data.split import assert_disjoint
from evaluation.experiments.metrics import match_frame
from evaluation.experiments.text_baseline import evaluate_cases
from backend.app.ai.rules import phone_shape


def test_deterministic_family_splits():
    assert generate(2) == generate(2)
    assert_disjoint(generate(2), "template_family_id")


def test_synthetic_mobile_formats_respect_malaysian_011_length():
    for seed in (45310, 46110):
        rows = generate(20, seed=seed)
        mobiles = [row for row in rows if row["label"] == "PHONE"
                   and row["template_family_id"].startswith("phone_")
                   and row["noise_type"] == "none"]
        assert mobiles
        assert all(phone_shape(row["candidate_text"]) is not None for row in mobiles)
    assert phone_shape("010-492 8574") is None


def test_uncertain_is_false_negative():
    box = {"x": 10, "y": 20, "width": 50, "height": 20}
    result = match_frame([{"category": "PHONE", "box": box}], [{"category": "UNCERTAIN", "box": box}])
    assert result["fn"] == 1 and result["tp"] == 0
    assert result["precision"] is None


def test_baselines_use_same_cases_and_denominators():
    cases = [{"label": "PHONE", "candidate_text": "012-345 6789", "context_text": "Tel:"},
             {"label": "NON_SENSITIVE", "candidate_text": "012-345 6789", "context_text": "Order ID"}]
    results = evaluate_cases(cases)
    assert results["format_only"]["count"] == results["rules"]["count"] == 2
    assert results["rules"]["by_class"]["PHONE"]["fp"] == 0
