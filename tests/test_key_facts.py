import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "experiments"))

from key_facts import amount_to_pay  # noqa: E402


def test_electricity_bill_total():
    lines = [
        "Nepal Electricity Authority",
        "Consumer Name: Ram Bahadur",
        "Units Consumed: 145",
        "Energy Charge: Rs. 1,020.00",
        "Total Amount: Rs. 1,250.00",
        "Due Date: 15 Jan 2027",
    ]
    assert amount_to_pay(lines) == 1250.0


def test_grand_total_beats_sub_total():
    lines = ["Sub Total: Rs 1,000", "VAT 13%: Rs 130", "Grand Total: Rs 1,130"]
    assert amount_to_pay(lines) == 1130.0


def test_amount_without_currency_marker():
    assert amount_to_pay(["Amount Due 2,450.50"]) == 2450.5


def test_nepali_label_and_digits():
    assert amount_to_pay(["जम्मा तिर्नुपर्ने रकम: रु १,१०३"]) == 1103.0


def test_unit_counts_are_not_money():
    assert amount_to_pay(["Total Units: 488"]) is None


def test_document_without_amount():
    assert amount_to_pay(["Notice", "The college will remain closed tomorrow."]) is None