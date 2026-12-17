import pytest
from fastapi.testclient import TestClient

import api.main as main

client = TestClient(main.app)

BILL = {"payable_amount": 1103.2, "due_amount": 543.2}


@pytest.fixture(autouse=True)
def fake_speech(tmp_path, monkeypatch):
    """Keep tests offline and out of data/: no gTTS call, audio goes to a temp dir."""
    calls = []

    def fake_speak(lines, dest, lang="ne"):
        calls.append((lines, lang))
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(b"fake mp3")
        return dest

    monkeypatch.setattr(main, "speak", fake_speak)
    monkeypatch.setattr(main, "AUDIO_DIR", tmp_path)
    monkeypatch.setattr(main, "summarise", no_ai)
    return calls


def no_ai(lines):
    """Tests never call the real Gemini. Tests that want an AI summary say so."""
    raise main.SummaryUnavailable("AI is off in tests")


def test_ask_answers_and_speaks(fake_speech):
    res = client.post("/ask", json={"question": "baki kati?", "fields": BILL})
    assert res.status_code == 200
    assert res.json()["answer"] == "बाँकी रकम: रु ५४३"
    assert res.json()["audio"].startswith("/audio/")
    assert fake_speech == [(["बाँकी रकम: रु ५४३"], "ne")]


@pytest.mark.parametrize("body", [
    {"question": "", "fields": BILL},                      # empty question
    {"question": "x" * 201, "fields": BILL},               # too long
    {"question": "kati?", "fields": BILL, "lang": "xyz"},  # unknown language
])
def test_ask_rejects_bad_input(body, fake_speech):
    res = client.post("/ask", json=body)
    assert res.status_code == 422
    assert fake_speech == []          # rejected before reaching gTTS


def test_ask_refuses_to_speak_huge_answers(fake_speech):
    fields = {"name": "A" * 5000}
    res = client.post("/ask", json={"question": "naam?", "fields": fields})
    assert res.status_code == 422
    assert fake_speech == []


def test_audio_serves_generated_file(tmp_path):
    (tmp_path / "abc_ne.mp3").write_bytes(b"fake mp3")
    assert client.get("/audio/abc_ne.mp3").content == b"fake mp3"
    assert client.get("/audio/missing.mp3").status_code == 404


def test_audio_refuses_files_outside_its_folder(tmp_path, monkeypatch):
    audio = tmp_path / "audio"
    audio.mkdir()
    (tmp_path / "secret.txt").write_text("private")
    monkeypatch.setattr(main, "AUDIO_DIR", audio)

    # On Windows "\" is a path separator, so "..\secret.txt" climbs out.
    assert client.get("/audio/..%5Csecret.txt").status_code == 404

    # A symlink inside the folder that points outside must not be followed.
    try:
        (audio / "link.mp3").symlink_to(tmp_path / "secret.txt")
    except OSError:
        pytest.skip("creating symlinks needs extra permissions on this OS")
    assert client.get("/audio/link.mp3").status_code == 404


@pytest.mark.parametrize("origin, allowed", [
    ("http://localhost:61442", True),       # Flutter web dev server
    ("http://127.0.0.1:8000", True),
    ("http://evil.example.com", False),
    ("http://localhost.evil.com", False),   # looks local, isn't
])
def test_cors_only_allows_local_origins(origin, allowed):
    res = client.options("/ask", headers={
        "Origin": origin,
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "content-type",
    })
    assert (res.headers.get("access-control-allow-origin") == origin) is allowed


def fake_upload():
    """A real (tiny) PNG, so the upload checks pass and OCR can be faked."""
    import io
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (20, 20), "white").save(buf, format="PNG")
    return {"file": ("bill.png", buf.getvalue(), "image/png")}


def fake_ocr(monkeypatch, tmp_path, lines):
    monkeypatch.setattr(main, "run_ocr", lambda image: tmp_path / "ocr.json")
    monkeypatch.setattr(main, "lines_from_ocr_json", lambda path: lines)


def test_extract_reads_any_bill(tmp_path, monkeypatch):
    fake_ocr(monkeypatch, tmp_path, [
        "Nepal Electricity Authority",
        "Total Amount: Rs. 1,250.00",
        "Due Date: 15 Jan 2027",
    ])
    res = client.post("/extract", files=fake_upload())
    assert res.status_code == 200
    body = res.json()
    assert body["fields"]["payable_amount"] == 1250.0
    assert body["fields"]["due_date"] == "15 Jan 2027"
    assert body["explanations"]["ne"][0] == "यो बिलमा तिर्नुपर्ने रकम रु १,२५० हो।"


def test_extract_refuses_documents_with_nothing_to_say(tmp_path, monkeypatch):
    fake_ocr(monkeypatch, tmp_path, ["Happy Dashain to all our customers!"])
    res = client.post("/extract", files=fake_upload())
    assert res.status_code == 422


ELECTRICITY = ["Nepal Electricity Authority", "Total Amount: Rs. 1,250.00", "Due Date: 15 Jan 2027"]

AI_SUMMARY = {
    "ne": ["तपाईंले 15 Jan 2027 सम्ममा Rs. 1,250.00 तिर्नुपर्छ।"],
    "en": ["Pay Rs. 1,250.00 by 15 Jan 2027."],
    "translation_ne": "जम्मा रकम: Rs. 1,250.00",
}


def test_extract_uses_the_ai_summary_when_it_passes(tmp_path, monkeypatch):
    fake_ocr(monkeypatch, tmp_path, ELECTRICITY)
    monkeypatch.setattr(main, "summarise", lambda lines: AI_SUMMARY)
    body = client.post("/extract", files=fake_upload()).json()
    assert body["summary_source"] == "ai"
    assert body["explanations"]["ne"] == ["तपाईंले १५ जनवरी २०२७ सम्ममा रु १,२५० तिर्नुपर्छ।"]
    assert body["explanations"]["en"] == AI_SUMMARY["en"]
    assert body["translation_ne"] == "जम्मा रकम: रु १,२५०"
    assert body["fields"]["payable_amount"] == 1250.0      # /ask still works


def test_extract_falls_back_to_rules_without_ai(tmp_path, monkeypatch):
    fake_ocr(monkeypatch, tmp_path, ELECTRICITY)
    body = client.post("/extract", files=fake_upload()).json()
    assert body["summary_source"] == "rules"
    assert body["translation_ne"] is None


def test_ai_reads_documents_the_rules_cannot(tmp_path, monkeypatch):
    letter = ["Dear customer,", "Our office will be closed on Friday for a holiday."]
    fake_ocr(monkeypatch, tmp_path, letter)
    summary = {"ne": ["शुक्रबार कार्यालय बन्द हुनेछ।"], "en": ["The office is closed on Friday."],
               "translation_ne": "प्रिय ग्राहक, बिदाको कारण शुक्रबार कार्यालय बन्द हुनेछ।"}
    monkeypatch.setattr(main, "summarise", lambda lines: summary)
    res = client.post("/extract", files=fake_upload())
    assert res.status_code == 200
    assert res.json()["explanations"]["ne"] == summary["ne"]


def test_water_bills_never_go_to_the_ai(tmp_path, monkeypatch):
    fake_ocr(monkeypatch, tmp_path, ["Khanepani bill"])
    monkeypatch.setattr(main, "classify", lambda lines: "water_bill")
    monkeypatch.setattr(main, "extract_fields", lambda lines: {
        "document_type": "water_bill", "payable_amount": 1103.2, "reading_month": "श्रावण",
        "bill_amount": 560.0,
    })

    def must_not_be_called(lines):
        raise AssertionError("a water bill was sent to the AI")

    monkeypatch.setattr(main, "summarise", must_not_be_called)
    body = client.post("/extract", files=fake_upload()).json()
    assert body["summary_source"] == "rules"