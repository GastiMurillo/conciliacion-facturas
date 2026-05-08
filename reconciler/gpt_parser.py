import json
import os

import openai

from config import EXTRACTION_FIELDS, GPT_MODEL
from reconciler.normalizer import normalize_row

# Build the system prompt dynamically from EXTRACTION_FIELDS in config.py.
# When fields change, only config.py needs updating.
def _build_system_prompt() -> str:
    field_lines = "\n".join(
        f'  "{name}": {desc},'
        for name, desc in EXTRACTION_FIELDS.items()
    )
    confidence_line = '  "_parse_confidence": "high" if all fields found clearly, "medium" if some fields were inferred, "low" if significant uncertainty'

    return f"""You are a structured data extraction assistant specializing in invoices (Argentine and foreign).

Extract the following fields from the invoice text provided. Return ONLY a valid JSON object with exactly these keys:

{{
{field_lines}
{confidence_line}
}}

Rules:
- If a field cannot be found in the text, return null for that field. Do NOT invent or guess values.
- For dates: convert any format to YYYY-MM-DD. For ambiguous purely-numeric dates use context clues
  (language, vendor country, date labels) to determine DD/MM/YYYY vs MM/DD/YYYY.
  When in doubt, prefer DD/MM/YYYY (Argentine standard).
- For amounts: use dot as decimal separator, no currency symbols, no thousand separators.
- If '$' appears without further context in an Argentine invoice, assume ARS.
- Return ONLY the JSON object — no explanation, no markdown, no code fences.
"""


_SYSTEM_PROMPT = _build_system_prompt()


def parse_invoice_fields(raw_text: str, filename: str) -> dict:
    """Call GPT to extract structured invoice fields from raw PDF text.

    Returns a normalized dict with internal field names.
    On any failure, returns all-None dict with _parse_confidence='failed'.
    """
    try:
        client = openai.OpenAI(api_key=os.environ["OPENAI_API_KEY"])
        response = client.chat.completions.create(
            model=GPT_MODEL,
            response_format={"type": "json_object"},
            temperature=0,
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": f"FILENAME: {filename}\n\nINVOICE TEXT:\n{raw_text}",
                },
            ],
        )
        raw = json.loads(response.choices[0].message.content)
    except openai.APIError as e:
        return _failed_result(f"OpenAI API error: {e}")
    except json.JSONDecodeError as e:
        return _failed_result(f"GPT returned invalid JSON: {e}")
    except Exception as e:
        return _failed_result(f"Unexpected error during GPT call: {e}")

    # Extract only the fields we expect; unknown keys are ignored.
    extracted = {field: raw.get(field) for field in EXTRACTION_FIELDS}
    extracted["_parse_confidence"] = raw.get("_parse_confidence", "medium")

    return normalize_row(extracted)


def _failed_result(reason: str) -> dict:
    result = {field: None for field in EXTRACTION_FIELDS}
    result["_parse_confidence"] = "failed"
    result["_failure_reason"] = reason
    return result
