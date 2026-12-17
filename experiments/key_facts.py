"""Find what an older reader most needs from any bill: how much to pay.

Works on OCR lines from any document type, with no per-template rules and
no AI. Template extractors (like the water bill one) stay more precise;
this is the fallback for everything else.
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from normalize import parse_amount, to_western_digits  # noqa: E402
# A number as OCR gives it: Western or Devanagari digits, lakh commas, decimals.
NUMBER = re.compile(r"[\d०-९][\d०-९,]*(?:\.[\d०-९]+)?")

# Labels that mean "this is what you have to pay".
PAY_WORDS = (
    "grand total", "total payable", "net payable", "amount payable",
    "amount due", "total due", "due amount", "net amount", "total amount",
    "payable", "total", "जम्मा", "तिर्नुपर्ने",
)

# Lines that mention these are counting something other than money.
NOT_MONEY = ("unit", "kwh", "consum", "reading", "qty", "quantity")


def amount_to_pay(lines: list[str]) -> float | None:
    """The amount next to a 'total / payable / due' label, or None.

    Scans from the bottom because the final total usually comes last
    ("Sub Total" above "Grand Total").
    """
    for line in reversed(lines):
        low = line.lower()
        if any(word in low for word in NOT_MONEY):
            continue
        for word in PAY_WORDS:
            at = low.find(word)
            if at == -1:
                continue
            match = NUMBER.search(line, at + len(word))
            if match:
                value = parse_amount(match.group())
                if value is not None:
                    return value
    return None


# Labels that introduce the last day to pay.
DUE_WORDS = (
    "due date", "last date", "pay by", "pay before", "payment due",
    "अन्तिम मिति", "भुक्तानी मिति",
)

# Dates the way bills print them.
DATE = re.compile(
    r"\d{1,2}[/-]\d{1,2}[/-]\d{2,4}"            # 15/01/2027
    r"|\d{4}[/-]\d{1,2}[/-]\d{1,2}"             # 2027-01-15, or BS 2083-09-30
    r"|\d{1,2}\s+[A-Za-z]{3,9}\.?,?\s+\d{4}"    # 15 Jan 2027
    r"|[A-Za-z]{3,9}\.?\s+\d{1,2},?\s+\d{4}"    # January 15, 2027
)


def due_date(lines: list[str]) -> str | None:
    """The date after a 'due date / last date' label, as printed, or None."""
    for line in lines:
        text = to_western_digits(line)
        low = text.lower()
        for word in DUE_WORDS:
            at = low.find(word)
            if at == -1:
                continue
            match = DATE.search(text, at + len(word))
            if match:
                return match.group()
    return None



def _numbers(text: str) -> list[tuple[str, float]]:
    """Every number in text, as written and as a value."""
    found = []
    for match in NUMBER.finditer(text):
        token = match.group().rstrip(",")
        value = parse_amount(token)
        if value is not None:
            found.append((token, value))
    return found


def unsupported_numbers(text: str, source_lines: list[str]) -> list[str]:
    """Numbers in text (say, an AI summary) that the document doesn't contain.

    A number counts as supported if it matches one in the document exactly, or
    matches one rounded to whole rupees ("1,103.20" on the bill, "१,१०३" in a
    summary). Anything else may have been invented, so it is returned.
    """
    source = {value for _, value in _numbers(" ".join(source_lines))}
    allowed = source | {float(round(value)) for value in source}
    return [token for token, value in _numbers(text) if value not in allowed]