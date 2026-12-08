# Nepali Document Extractor

[![tests](https://github.com/SuyasaSigdel01/nepali-doc-extractor/actions/workflows/tests.yml/badge.svg)](https://github.com/SuyasaSigdel01/nepali-doc-extractor/actions/workflows/tests.yml)

Photograph a bill and hear what it says — in Nepali or English.

Most bills and official notices in Nepal are printed in English, or in a mix of
English labels and Devanagari values. For someone who doesn't read English
comfortably — often an older parent or grandparent — a bill is a page of
numbers with no way in. This reads the bill aloud in plain Nepali and says what
matters: how much to pay, and by when.

## What it does

1. You photograph a bill with the Android app (or upload one in the browser).
2. OCR reads the text and reconstructs reading order from bounding boxes.
3. Fields are matched against known label variants and normalised. Khanepani
   water bills have a full field schema; for any other bill (electricity,
   internet, school fees…) the amount to pay and the due date are found from
   common labels such as `Total`, `Amount Due`, `Due Date`, `जम्मा` and
   `अन्तिम मिति`.
4. A plain-language explanation is generated in both Nepali and English.
   Dates are spoken with Nepali month names (`15 Jan 2027` → `१५ जनवरी २०२७`),
   so the Nepali audio contains no English.
5. Both versions are spoken aloud as audio.
6. You can then ask a follow-up question about the bill, by typing or by
   tapping the microphone, in Devanagari (`बाँकी कति छ?`), Romanized Nepali
   (`kati tirnu parcha?`, `kahile samma tirnu?`) or English, and get a short
   spoken answer.

No LLM in the extraction path. That was deliberate: field extraction here is
deterministic and auditable, and a model that hallucinates a plausible-looking
amount on someone's water bill is worse than one that says it couldn't read it.
Question answering follows the same rule: it matches keywords against the
extracted fields and says so plainly when it can't answer.

## Results

Measured against hand-labeled ground truth, 27 fields per document:

| Document | Baseline | After extraction fixes |
|---|---|---|
| `water_bill_jestha` | 11.1% (3/27) | 48.1% (13/27) |
| `water_bill_shrawan` | 25.9% (7/27) | 59.3% (16/27) |
| **Overall** | **18.5%** | **53.7%** |

Reproduce with `python experiments/evaluate.py`.

**The eval set is two documents.** Seventeen were collected, two are labeled.
The percentages are a development signal, not a benchmark, and they're reported
here as such.

### What moved the number

Three fixes, all in the extraction layer, none in OCR:

- **Label-aware value splitting.** The parser looked for a colon or two spaces
  to separate label from value. OCR supplies neither — `'Previouis Unit ४४४ ००'`
  has one space and no colon. Since the matcher already knows which label it
  matched, it now slices the label off the front instead of guessing at
  separators. Nine fields recovered.
- **Similarity scoring on short labels.** Labels were compared against
  `line[:len(label) + 4]`, so `"Name"` was judged against eight characters and
  scored 0.667 — below the 0.7 threshold. Correct label, impossible test.
- **OCR digit confusions.** `1103.20` is read as `1।03.Z0` on thermal paper.
  A substitution table (danda → 1, Z → 2, O → 0) applied **only inside tokens
  that already contain a digit** fixes it without turning the word "no" into a
  zero.

### What's still wrong

The residual errors are character-level OCR damage, not matching logic:

| Field | Got | Want |
|---|---|---|
| `previous_unit` | `444.0` | `488.0` |
| `current_unit` | `448.0` | `488.0` |
| `reader_name` | — | the meter reader's name (OCR inserted a stray `I`) |
| `reading_date_bs` | — | `2083-02-10` (OCR: `20U3`) |

Devanagari numerals on thermal receipts are where this breaks down: `४८८`
reads as `४४४`, `२०८३` as `२०४३`. An image preprocessing pass
(greyscale + 2× upscale + CLAHE) fixed some fields and regressed others, which
is what motivates the planned hybrid design — OCR for printed documents, a
vision model for thermal receipts.

## Scope

- **Printed documents only.** Handwriting is flagged for manual review rather
  than guessed at.
- **Khanepani water bills** are the only template with a full field schema.
- **Any other bill** gets the two facts that can be found reliably without a
  template — the amount to pay and the due date — and the reading always ends
  by telling the listener to check the paper for anything else. If neither is
  found, the API returns `422` rather than inventing output.
- **Institutional notices** get a short spoken summary (issuer, date, subject).
- **No fraud detection, no medical documents.** Both were considered and
  dropped as unsafe to automate.

## Running it

### API

Tested with Python 3.11 and 3.13.

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

uvicorn api.main:app --reload
```

Open `http://127.0.0.1:8000` for a lightweight browser client. The first
upload is slow because EasyOCR downloads its Nepali and English models.

Audio generation calls Google TTS, so that step needs internet. Everything
else runs locally.

### Flutter app

The app in `app/` reads the API address at build time, so the same code runs
in Chrome on the laptop and on an Android phone.

```powershell
cd app
flutter run -d chrome          # talks to http://127.0.0.1:8000
flutter run -d <device-id> --dart-define=API_BASE=http://<laptop-ip>:8000
```

For the phone build:

- The Android project needs **Flutter 3.50 or newer** (it uses Gradle 9.5).
- In Android Studio's SDK Manager → SDK Tools, install **Android SDK
  Command-line Tools** and the **NDK version the build asks for**; the
  automatic NDK download can fail.
- Samsung phones on Windows need the
  [Samsung Android USB Driver](https://developer.samsung.com/android-usb-driver)
  before `flutter devices` can see them.
- Start the API with `--host 0.0.0.0`, and allow Python through Windows
  Firewall on **private** networks only. Anyone on the same Wi-Fi can reach
  it, so only do this on a network you trust.
- Plain `http` is allowed in debug builds only
  (`android/app/src/debug/AndroidManifest.xml`). Release builds need `https`.

### Endpoints

| Endpoint | Purpose |
|---|---|
| `GET /` | Browser client |
| `POST /extract` | Image in; fields, explanations and audio URLs out |
| `POST /ask` | Question + extracted fields in; short answer and audio URL out |
| `GET /audio/{name}` | Generated mp3 |
| `GET /health` | Liveness check |

## Security and privacy

Bills carry names, addresses and account numbers, so the API is built to keep
as little as possible and to fail closed:

- **Uploads** are capped at 8 MB, limited to image types, verified with Pillow,
  and guarded against decompression bombs.
- **Nothing is kept.** The uploaded image and its OCR text are deleted after
  each request. Generated audio is deleted after an hour and named with random
  UUIDs, so it can't be guessed.
- **`/ask` validates its input** (question length, number of fields, language)
  and refuses to speak answers over 300 characters, so it can't be used as a
  free text-to-speech service.
- **`/audio` only serves files from its own folder**, including against
  `..\` paths on Windows and symlinks.
- **CORS is limited to localhost origins.** This is a browser rule, not access
  control.
- **OCR and speech run in worker threads**, so one slow upload doesn't block
  other requests.
- **Spoken questions never reach this server.** The phone's own speech
  recognizer (Google's, on most Android phones) turns them into text, and only
  that text is sent to `/ask`. How well Nepali is recognised depends on the
  languages installed on the phone.

Not yet done: there is no authentication or rate limiting. Run it on a
trusted network only.

## Tests

```powershell
pip install -r requirements-dev.txt
pytest -q
```

The tests cover finding the amount and due date on any bill, the spoken
explanations (including Nepali month names), question answering (with
regression tests for bugs where `kati` swallowed `baki` questions and `tirnu`
swallowed `kahile` questions), `/extract` on bills without a template, `/ask`
validation, the spoken-answer limit, `/audio` path safety and CORS. The
Flutter app has its own format, analyze and test checks. Speech is stubbed, so they run offline in
under a second.

GitHub Actions runs them on every push. CI skips `easyocr` (it pulls in about
2 GB of PyTorch) because the tests never run OCR, which keeps a run to about
15 seconds.

## Layout

```
api/main.py            FastAPI service
app/                   Flutter client (Android and web)
  lib/main.dart        Capture, results, playback, typed and spoken questions
web/index.html         Lightweight browser client served at /
labels/                Bilingual display labels per document type
experiments/
  ocr.py               Shared OCR entry point, model loaded once
  batch_ocr.py         Bulk OCR over the sample set
  reorder.py           Reading-order reconstruction from bounding boxes
  preprocess.py        Greyscale / upscale / CLAHE experiment
  extract.py           Label matching and field extraction
  extract_notice.py    Issuer, date and subject from notices
  key_facts.py         Amount to pay and due date from any bill
  normalize.py         Digits, amounts, BS dates, OCR confusions
  explain.py           Bilingual explanations and question answering
  speak.py             Text to speech
  score.py             Per-field comparison against ground truth
  evaluate.py          Scoring across every labeled document
  show_lines.py        Debugging aid — what the extractor actually sees
  NOTES.md             Lab notebook: what was tried and what it showed
tests/                 pytest suite
.github/workflows/     CI
```

Sample documents and ground truth are not committed: they contain a real
customer's name, address and phone number.

## Next

- Translate English documents into Nepali and add a plain-language summary,
  with every amount and date in the summary checked against the OCR text
- Label more of the seventeen collected documents so the eval set means something
- Vision-model path for thermal receipts
- Field schemas for electricity bills and more notice types
- Authentication, rate limiting and an `https` backend before any public release