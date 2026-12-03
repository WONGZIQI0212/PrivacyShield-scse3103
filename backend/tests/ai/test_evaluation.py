from evaluation.data.generate import generate
from evaluation.data.split import assert_disjoint
from evaluation.experiments.metrics import match_frame
from evaluation.experiments.text_baseline import evaluate_cases


def test_deterministic_family_splits():
    assert generate(2) == generate(2)
    assert_disjoint(generate(2), "template_family_id")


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
