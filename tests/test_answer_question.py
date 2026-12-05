import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "experiments"))

from explain import answer_question  # noqa: E402

BILL = {
    "payable_amount": 1103.2,
    "due_amount": 543.2,
    "bill_amount": 560.0,
    "consumed_unit": 0.0,
    "reading_month": "श्रावण",
    "meter_status": "BLOCKED",
}


def test_payable_romanized():
    assert answer_question(BILL, "kati tirnu parcha?", "ne") == "जम्मा तिर्नुपर्ने रकम: रु १,१०३"


def test_payable_devanagari():
    assert answer_question(BILL, "कति तिर्नुपर्छ?", "ne") == "जम्मा तिर्नुपर्ने रकम: रु १,१०३"


def test_due_is_not_swallowed_by_kati():
    # Regression: "kati" used to match the payable branch before "baki".
    assert answer_question(BILL, "pahila ko baki kati cha?", "ne") == "बाँकी रकम: रु ५४३"