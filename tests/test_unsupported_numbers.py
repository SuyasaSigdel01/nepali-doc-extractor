import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "experiments"))

from key_facts import unsupported_numbers  # noqa: E402

BILL = ["Total Amount: Rs. 1,250.00", "Due Date: 15 Jan 2027"]


def test_numbers_from_the_bill_are_supported():
    summary = "तपाईंले रु १,२५० तिर्नुपर्छ। अन्तिम मिति जनवरी १५, २०२७ हो।"
    assert unsupported_numbers(summary, BILL) == []


def test_invented_amount_is_caught():
    summary = "तपाईंले रु १,५०० तिर्नुपर्छ।"
    assert unsupported_numbers(summary, BILL) == ["१,५००"]


def test_rounding_to_whole_rupees_is_allowed():
    assert unsupported_numbers("रु १,१०३ तिर्नुहोस्।", ["Payable Amount: 1,103.20"]) == []


def test_english_summary_is_checked_too():
    assert unsupported_numbers("Pay Rs 1,250 by 16 Jan 2027.", BILL) == ["16"]


def test_summary_without_numbers():
    assert unsupported_numbers("यो बिजुलीको बिल हो।", BILL) == []