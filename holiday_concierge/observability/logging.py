"""Structured JSON logging with trace correlation and PII redaction (Stage 4)."""

from datetime import datetime, timezone
import json
import logging
import os
import sys
from typing import Any, Optional

from .redaction import redact_pii, redact_text
from .tracing import SERVICE_NAME, get_current_trace_context

_STANDARD_RECORD_FIELDS: frozenset[str] = frozenset(
    {
        "args",
        "asctime",
        "created",
        "exc_info",
        "exc_text",
        "filename",
        "funcName",
        "levelname",
        "levelno",
        "lineno",
        "module",
        "msecs",
        "message",
        "msg",
        "name",
        "pathname",
        "process",
        "processName",
        "relativeCreated",
        "stack_info",
        "taskName",
        "thread",
        "threadName",
    }
)


class JsonLogFormatter(logging.Formatter):
    """Formats every log record as one redacted JSON line with active trace IDs."""

    def __init__(self, service_name: str = SERVICE_NAME) -> None:
        super().__init__()
        self.service_name = service_name

    def format(self, record: logging.LogRecord) -> str:
        timestamp = (
            datetime.fromtimestamp(record.created, tz=timezone.utc)
            .isoformat(timespec="milliseconds")
            .replace("+00:00", "Z")
        )
        trace_id, span_id = get_current_trace_context()

        payload: dict[str, Any] = {
            "timestamp": timestamp,
            "severity": record.levelname,
            "service": self.service_name,
            "logger": record.name,
            "message": redact_text(record.getMessage()),
            "trace_id": getattr(record, "trace_id", None) or trace_id,
            "span_id": getattr(record, "span_id", None) or span_id,
        }

        extra_fields: dict[str, Any] = {}
        for key, value in record.__dict__.items():
            if key in _STANDARD_RECORD_FIELDS or key in ("trace_id", "span_id"):
                continue
            if key.startswith("_"):
                continue
            extra_fields[key] = value

        if extra_fields:
            redacted_extra = redact_pii(extra_fields)
            for key, value in redacted_extra.items():
                if key not in payload:
                    payload[key] = value

        if record.exc_info:
            payload["exception"] = redact_text(self.formatException(record.exc_info))

        return json.dumps(payload, default=str, ensure_ascii=False)


def configure_json_logging(
    level: Optional[str] = None,
    stream: Optional[Any] = None,
) -> logging.Logger:
    """Configure structured JSON logging on the ``holiday_concierge`` logger hierarchy.

    Args:
        level: Optional log level name (defaults to ``LOG_LEVEL`` env var or ``"INFO"``).
        stream: Optional output stream (defaults to ``sys.stderr``).

    Returns:
        logging.Logger: Configured package root logger.
    """
    resolved_level_name = (level or os.environ.get("LOG_LEVEL", "INFO")).strip().upper()
    resolved_level = getattr(logging, resolved_level_name, logging.INFO)

    pkg_logger = logging.getLogger("holiday_concierge")
    pkg_logger.setLevel(resolved_level)
    pkg_logger.propagate = False

    handler = logging.StreamHandler(stream or sys.stderr)
    handler.setFormatter(JsonLogFormatter())

    pkg_logger.handlers.clear()
    pkg_logger.addHandler(handler)
    return pkg_logger


def get_logger(name: str = "holiday_concierge") -> logging.Logger:
    """Return a structured JSON logger under the ``holiday_concierge`` namespace."""
    pkg_logger = logging.getLogger("holiday_concierge")
    if not pkg_logger.handlers:
        configure_json_logging()
    return logging.getLogger(name)
