import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "experiments"))

import summarise as s  # noqa: E402

BILL = ["Nepal Electricity Authority", "Total Amount: Rs. 1,250.00", "Due Date: 15 Jan 2027"]

GOOD = {
    "summary_ne": ["यो नेपाल विद्युत प्राधिकरणको बिल हो।", "रु १,२५० जनवरी १५, २०२७ भित्र तिर्नुहोस्।"],
    "summary_en": ["This is an electricity bill.", "Pay Rs 1,250 by 15 Jan 2027."],
    "translation_ne": "नेपाल विद्युत प्राधिकरण। जम्मा रकम: रु. १,२५०.००। अन्तिम मिति: १५ जनवरी २०२७",
}


class FakeGemini:
    """Stands in for genai.Client(): no network, and remembers what it was asked."""

    def __init__(self, reply_text):
        self.reply_text = reply_text
        self.prompts = []
        self.interactions = self      # so client.interactions.create(...) works

    def create(self, model, input):
        self.prompts.append(input)
        return type("Reply", (), {"output_text": self.reply_text})()


def test_good_reply_is_returned():
    fake = FakeGemini(json.dumps(GOOD, ensure_ascii=False))
    result = s.summarise(BILL, client=fake)
    assert result["ne"] == GOOD["summary_ne"]
    assert result["en"] == GOOD["summary_en"]
    assert "Total Amount: Rs. 1,250.00" in fake.prompts[0]     # the document was sent


def test_invented_number_is_rejected():
    bad = dict(GOOD, summary_en=["Pay Rs 1,500 by 15 Jan 2027."])
    with pytest.raises(s.SummaryUnavailable, match="1,500"):
        s.summarise(BILL, client=FakeGemini(json.dumps(bad, ensure_ascii=False)))


def test_json_in_code_fences_is_accepted():
    fenced = "```json\n" + json.dumps(GOOD, ensure_ascii=False) + "\n```"
    assert s.summarise(BILL, client=FakeGemini(fenced))["en"] == GOOD["summary_en"]


def test_reply_that_is_not_json_is_rejected():
    with pytest.raises(s.SummaryUnavailable):
        s.summarise(BILL, client=FakeGemini("Sure! This is an electricity bill."))


def test_no_api_key_means_no_summary(monkeypatch):
    monkeypatch.setattr(s, "load_dotenv", lambda: None)    # ignore any real .env
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(s.SummaryUnavailable, match="GEMINI_API_KEY"):
        s.summarise(BILL)
        