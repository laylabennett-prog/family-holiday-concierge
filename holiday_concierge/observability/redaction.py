"""PII and secret redaction helpers for Family Holiday Concierge (Stage 4).

Provides deterministic local regex and dictionary-key scrubbing via
``redact_text()`` and ``redact_pii()``, plus an optional Google Cloud DLP
helper gated behind ``ENABLE_CLOUD_DLP=true``.
"""

import os
import re
from typing import Any

from pydantic import BaseModel

SENSITIVE_KEYS: frozenset[str] = frozenset(
    {
        "email",
        "phone",
        "phone_number",
        "card_number",
        "passport",
        "passport_number",
        "address",
        "postcode",
        "api_key",
        "password",
        "secret",
        "token",
    }
)

_SENSITIVE_KEY_SUFFIXES: tuple[str, ...] = (
    "_email",
    "_phone",
    "_phone_number",
    "_card_number",
    "_passport",
    "_address",
    "_postcode",
    "_api_key",
    "_password",
    "_secret",
    "_token",
)

# Order matters: redact API keys, emails, cards, and postcodes before general phones.
_TEXT_REDACTION_RULES: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"\bAIza[0-9A-Za-z_-]{15,}\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"\bAQ\.[0-9A-Za-z_.-]{10,}\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"\bsk-[A-Za-z0-9_-]{12,}\b"), "[REDACTED_API_KEY]"),
    (
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
        "[REDACTED_EMAIL]",
    ),
    (re.compile(r"(?<!\w)(?:\d[ -]?){12,18}\d(?!\w)"), "[REDACTED_CARD]"),
    (
        re.compile(
            r"\b(?:GIR\s?0AA|"
            r"(?:[A-PR-UWYZ][0-9][0-9A-HJKSTUW]?|"
            r"[A-PR-UWYZ][A-HK-Y][0-9][0-9ABEHMNPRVWXY]?)"
            r"\s?[0-9][ABD-HJLNP-UW-Z]{2})\b",
            re.IGNORECASE,
        ),
        "[REDACTED_POSTCODE]",
    ),
    (
        re.compile(
            r"(?<!\w)(?:\+44\s?(?:\(0\)\s?)?|0)(?:7\d{3}|[123]\d{1,3})[\s.-]?\d{3,4}[\s.-]?\d{3,4}(?!\w)"
        ),
        "[REDACTED_PHONE]",
    ),
    (
        re.compile(
            r"(?<!\w)\+\d{1,3}[\s.-]?(?:\(\d{1,4}\)[\s.-]?)?(?:\d[\s.-]?){7,12}\d(?!\w)"
        ),
        "[REDACTED_PHONE]",
    ),
)


def _is_sensitive_key(key: str) -> bool:
    """Return True when a dictionary key represents PII or a credential."""
    normalised = key.strip().lower().replace("-", "_")
    if normalised in SENSITIVE_KEYS:
        return True
    return any(normalised.endswith(suffix) for suffix in _SENSITIVE_KEY_SUFFIXES)


def redact_with_cloud_dlp(text: str) -> str:
    """Optionally run Google Cloud DLP de-identification when ``ENABLE_CLOUD_DLP=true``.

    Gracefully bypasses Cloud DLP and returns ``text`` unchanged when disabled,
    when ``google-cloud-dlp`` is not installed, when no GCP project is set, or
    if the remote call fails.
    """
    if os.environ.get("ENABLE_CLOUD_DLP", "").strip().lower() != "true":
        return text

    project_id = (
        os.environ.get("GOOGLE_CLOUD_PROJECT")
        or os.environ.get("GCP_PROJECT")
        or ""
    ).strip()
    if not project_id or not text:
        return text

    try:
        from google.cloud import dlp_v2

        client = dlp_v2.DlpServiceClient()
        parent = f"projects/{project_id}/locations/global"
        inspect_config = {
            "info_types": [
                {"name": "EMAIL_ADDRESS"},
                {"name": "PHONE_NUMBER"},
                {"name": "CREDIT_CARD_NUMBER"},
                {"name": "PASSPORT"},
                {"name": "STREET_ADDRESS"},
            ]
        }
        deidentify_config = {
            "info_type_transformations": {
                "transformations": [
                    {
                        "primitive_transformation": {
                            "replace_with_info_type_config": {}
                        }
                    }
                ]
            }
        }
        response = client.deidentify_content(
            request={
                "parent": parent,
                "deidentify_config": deidentify_config,
                "inspect_config": inspect_config,
                "item": {"value": text},
            }
        )
        return response.item.value or text
    except Exception:
        return text


def redact_text(text: str) -> str:
    """Scrub emails, phone numbers, card numbers, UK postcodes, and API keys from text.

    Args:
        text: Raw input text to scrub.

    Returns:
        str: Redacted text safe for structured logs, spans, and persistence.
    """
    if not text:
        return text

    cleaned = text
    for pattern, replacement in _TEXT_REDACTION_RULES:
        cleaned = pattern.sub(replacement, cleaned)

    return redact_with_cloud_dlp(cleaned)


def redact_pii(value: Any) -> Any:
    """Recursively redact PII and sensitive keys across strings, dicts, lists, and tuples.

    Args:
        value: Any Python object (string, mapping, sequence, Pydantic model, or scalar).

    Returns:
        Any: Deeply redacted copy safe for logging, tracing, and persistence.
    """
    if isinstance(value, str):
        return redact_text(value)

    if isinstance(value, BaseModel):
        return redact_pii(value.model_dump())

    if isinstance(value, dict):
        redacted: dict[Any, Any] = {}
        for key, item in value.items():
            if isinstance(key, str) and _is_sensitive_key(key):
                redacted[key] = "[REDACTED]"
            else:
                redacted[key] = redact_pii(item)
        return redacted

    if isinstance(value, list):
        return [redact_pii(item) for item in value]

    if isinstance(value, tuple):
        return tuple(redact_pii(item) for item in value)

    return value
