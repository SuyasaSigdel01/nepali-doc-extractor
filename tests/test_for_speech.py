import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "experiments"))

from explain import date_for_speech_ne, for_speech_ne  # noqa: E402


def test_gemini_sentence_becomes_all_nepali():
    # The real sentence Gemini wrote for our sample electricity bill.
    said = "तपाईंले 15 Jan 2027 सम्ममा Rs. 1,250.00 तिर्नुपर्छ।"
    assert for_speech_ne(said) == "तपाईंले १५ जनवरी २०२७ सम्ममा रु १,२५० तिर्नुपर्छ।"


def test_percent_keeps_its_sign():
    assert for_speech_ne("5% जरिवाना लाग्नेछ।") == "५% जरिवाना लाग्नेछ।"


def test_paisa_are_kept_when_not_zero():
    assert for_speech_ne("Rs 99.50 बाँकी छ।") == "रु ९९.५० बाँकी छ।"


def test_words_that_start_like_months_are_left_alone():
    # Regression: "Market" used to become "मार्च" because only "Mar" was checked.
    assert date_for_speech_ne("Market Road") == "Market Road"
    assert date_for_speech_ne("Decision 5") == "Decision ५"