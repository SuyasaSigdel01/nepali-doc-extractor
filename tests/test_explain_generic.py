import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "experiments"))

from explain import date_for_speech_ne, explain_generic  # noqa: E402


def test_amount_and_due_date_in_nepali():
    lines = explain_generic({"payable_amount": 1250.0, "due_date": "2083-09-30"}, "ne")
    assert lines[0] == "यो बिलमा तिर्नुपर्ने रकम रु १,२५० हो।"
    assert lines[1] == "तिर्ने अन्तिम मिति २०८३-०९-३० हो।"


def test_amount_and_due_date_in_english():
    lines = explain_generic({"payable_amount": 1250.0, "due_date": "15 Jan 2027"}, "en")
    assert lines[:2] == ["The amount to pay on this bill is Rs 1,250.", "Pay by 15 Jan 2027."]


def test_missing_facts_are_left_out_not_invented():
    lines = explain_generic({"payable_amount": 500.0}, "en")
    assert len(lines) == 2                     # amount + caveat, no due date line
    assert not any("Pay by" in line for line in lines)


def test_always_says_it_is_a_partial_reading():
    for lang, word in (("ne", "कागजमै"), ("en", "check the paper")):
        assert word in explain_generic({"payable_amount": 500.0}, lang)[-1]

def test_month_name_becomes_nepali():
    assert date_for_speech_ne("15 Jan 2027") == "१५ जनवरी २०२७"


def test_full_month_name_and_comma():
    assert date_for_speech_ne("January 15, 2027") == "जनवरी १५, २०२७"


def test_numeric_dates_only_change_digits():
    assert date_for_speech_ne("2083-09-30") == "२०८३-०९-३०"


def test_spoken_bill_uses_nepali_month():
    lines = explain_generic({"payable_amount": 500.0, "due_date": "15 Jan 2027"}, "ne")
    assert lines[1] == "तिर्ने अन्तिम मिति १५ जनवरी २०२७ हो।"