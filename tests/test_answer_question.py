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


ANY_BILL = {"document_type": "bill", "payable_amount": 1250.0, "due_date": "2083-09-30"}


def test_due_date_devanagari():
    assert answer_question(ANY_BILL, "कहिले सम्म तिर्नुपर्छ?", "ne") == "तिर्ने अन्तिम मिति: २०८३-०९-३०"


def test_due_date_romanized():
    # "tirnu" alone would mean "how much"; "kahile" makes it "by when".
    assert answer_question(ANY_BILL, "kahile samma tirnu parcha?", "ne") == "तिर्ने अन्तिम मिति: २०८३-०९-३०"


def test_due_date_english():
    # "due" alone would mean "due amount"; "date" makes it "by when".
    assert answer_question(ANY_BILL, "What is the due date?", "en") == "Pay by: 2083-09-30"


def test_due_date_missing_is_said_plainly():
    assert answer_question(BILL, "kahile samma tirnu?", "ne") == "तिर्ने अन्तिम मिति भेटिएन।"

def test_due_date_answer_uses_nepali_month():
    bill = {"payable_amount": 500.0, "due_date": "15 Jan 2027"}
    assert answer_question(bill, "kahile samma?", "ne") == "तिर्ने अन्तिम मिति: १५ जनवरी २०२७"