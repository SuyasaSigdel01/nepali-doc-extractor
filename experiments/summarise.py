"""A plain-language summary and translation of any document, from its OCR text.

Uses Gemini. Every number in what comes back is checked against the document
(key_facts.unsupported_numbers): a reply that mentions a number the document
doesn't contain is rejected, not read aloud.
"""

import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).parent))
from key_facts import unsupported_numbers  # noqa: E402

MODEL = "gemini-3.5-flash"

PROMPT = """You help older people in Nepal who don't read English understand documents.
Below is text that OCR read from a photo of a document. OCR text can contain mistakes.

Reply with JSON only, in exactly this shape:
{"summary_ne": ["..."], "summary_en": ["..."], "translation_ne": "..."}

summary_ne: 2 to 5 short, simple Nepali sentences: what the document is, who sent it,
and what the reader has to do (how much to pay and by when, if it says).
summary_en: the same sentences in simple English.
translation_ne: the whole document in plain Nepali.

Write every number exactly as the document has it. Never add a number that is not in
the text. If the text is too broken to understand, say so instead of guessing.

Document text:
"""


class SummaryUnavailable(Exception):
    """No summary: no API key, the API call failed, or the reply failed our checks."""


def _strip_fences(text: str) -> str:
    """Models sometimes wrap JSON in ```json ... ``` even when told not to."""
    text = text.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
        text = text.rsplit("```", 1)[0]
    return text


def summarise(lines: list[str], client=None) -> dict:
    """{"ne": [...], "en": [...], "translation_ne": "..."} or SummaryUnavailable.

    Pass a client to use a fake one in tests; by default a real Gemini client
    is made from GEMINI_API_KEY (read from .env).
    """
    if client is None:
        load_dotenv()
        if not os.environ.get("GEMINI_API_KEY"):
            raise SummaryUnavailable("GEMINI_API_KEY is not set")
        from google import genai
        client = genai.Client()

    try:
        reply = client.interactions.create(model=MODEL, input=PROMPT + "\n".join(lines))
        data = json.loads(_strip_fences(reply.output_text))
        summary_ne = [str(s) for s in data["summary_ne"]]
        summary_en = [str(s) for s in data["summary_en"]]
        translation_ne = str(data.get("translation_ne", ""))
    except Exception as error:
        raise SummaryUnavailable(f"Gemini reply unusable: {error}") from error

    if not summary_ne or not summary_en:
        raise SummaryUnavailable("Gemini returned an empty summary")

    invented = unsupported_numbers(" ".join(summary_ne + summary_en + [translation_ne]), lines)
    if invented:
        raise SummaryUnavailable(f"reply mentions numbers not in the document: {invented}")

    return {"ne": summary_ne, "en": summary_en, "translation_ne": translation_ne}