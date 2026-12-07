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
    return calls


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