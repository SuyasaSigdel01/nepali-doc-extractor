"""Find what an older reader most needs from any bill: how much to pay.

Works on OCR lines from any document type, with no per-template rules and
no AI. Template extractors (like the water bill one) stay more precise;
this is the fallback for everything else.
"""

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from normalize import parse_amount  # noqa: E402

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