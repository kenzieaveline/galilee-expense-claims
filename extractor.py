"""Reads a receipt and returns structured fields.

Three modes, chosen automatically:
  1. AI (Google Gemini)   - when a GEMINI_API_KEY is available
  2. Demo                 - for the bundled sample receipts when no key is set
                            (uses pre-recorded extractions so the demo always works offline)
  3. Manual               - any other file with no key: the employee types the fields
"""
import hashlib
import json
import os
from pathlib import Path

from policy import POLICY

HERE = Path(__file__).parent
DEMO_EXTRACTIONS = json.loads((HERE / "sample_receipts" / "expected_extractions.json").read_text())

PROMPT = f"""You are reading a receipt for an expense claim at a Singapore fund manager.
Return ONLY a JSON object with these keys:
  merchant (string), receipt_date (YYYY-MM-DD), amount (number, the final total paid),
  currency (3-letter ISO code, e.g. SGD, USD, MYR), category (one of: {list(POLICY['categories'])}),
  has_alcohol (true/false - any beer, wine, spirits or cocktails on the bill),
  line_items (short string summary), confidence (0 to 1, how sure you are of merchant, date and amount).
If a field cannot be read, use null."""


LAST_ERROR = None  # technical detail of the last AI problem, shown on request


def file_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def get_api_key():
    key = os.environ.get("GEMINI_API_KEY")
    if key:
        return key
    try:
        import streamlit as st
        return st.secrets.get("GEMINI_API_KEY")
    except Exception:
        return None


def extract(data: bytes, mime_type: str):
    """Returns (fields dict or None, source label, error message or None)."""
    h = file_hash(data)
    key = get_api_key()
    global LAST_ERROR
    LAST_ERROR = None
    timeout_s = int(os.environ.get("AI_TIMEOUT_SECONDS", "25"))
    if key:
        try:
            from google import genai
            from google.genai import types
            import concurrent.futures
            client = genai.Client(api_key=key)
            model = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
            def _call():
                return client.models.generate_content(
                    model=model,
                    contents=[types.Part.from_bytes(data=data, mime_type=mime_type), PROMPT],
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        # Gemini 3.x: no temperature setting; low thinking = fast answers
                        thinking_config=types.ThinkingConfig(
                            thinking_level=os.environ.get("GEMINI_THINKING", "low")),
                    ),
                )

            # Hard time limit: if the AI is slow, fall back instead of spinning forever.
            pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
            future = pool.submit(_call)
            try:
                resp = future.result(timeout=timeout_s)
            except concurrent.futures.TimeoutError:
                raise TimeoutError(f"no reply from {model} within {timeout_s} seconds")
            finally:
                pool.shutdown(wait=False)
            fields = json.loads(resp.text)
            return fields, f"AI ({model})", None
        except Exception as e:  # fall through to backup/manual
            LAST_ERROR = f"{type(e).__name__}: {e}"
            slow = isinstance(e, TimeoutError)
            reason = (f"The AI reader took longer than {timeout_s} seconds" if slow
                      else "The AI reader is unavailable right now")
            if h in DEMO_EXTRACTIONS:
                return (DEMO_EXTRACTIONS[h]["fields"], "Backup (saved reading of this sample)",
                        f"{reason}, so the details were filled in from the backup. Please check them before submitting.")
            return None, "Manual", f"{reason}, so please type in the receipt details below."
    if h in DEMO_EXTRACTIONS:
        return DEMO_EXTRACTIONS[h]["fields"], "Demo (pre-recorded sample)", None
    return None, "Manual", "No AI key configured: please enter the receipt details below."
