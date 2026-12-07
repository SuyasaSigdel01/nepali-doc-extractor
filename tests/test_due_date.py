import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "experiments"))

from key_facts import due_date  # noqa: E402


def test_day_month_name_year():
    assert due_date(["Total Amount: Rs 1,250", "Due Date: 15 Jan 2027"]) == "15 Jan 2027"


def test_slashes():
    assert due_date(["Last date of payment: 30/09/2083"]) == "30/09/2083"


def test_month_name_first():
    assert due_date(["Please pay by: January 15, 2027"]) == "January 15, 2027"


def test_nepali_label_and_digits():
    assert due_date(["भुक्तानी गर्ने अन्तिम मिति: २०८३-०९-३०"]) == "2083-09-30"


def test_due_amount_is_not_a_date():
    assert due_date(["Due Amount: Rs 543"]) is None


def test_document_without_due_date():
    assert due_date(["Notice", "Holiday on 2083-09-30 for Maghe Sankranti."]) is None