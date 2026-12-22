"""Observability package: PII redaction, OpenTelemetry tracing, JSON logs, and audit."""

from .audit import IntentOutcomeAuditor, default_auditor
from .logging import JsonLogFormatter, configure_json_logging, get_logger
from .redaction import SENSITIVE_KEYS, redact_pii, redact_text, redact_with_cloud_dlp
from .tracing import (
    SERVICE_NAME,
    configure_tracing,
    get_current_trace_context,
    get_in_memory_exporter,
    start_span,
)

__all__ = [
    "IntentOutcomeAuditor",
    "JsonLogFormatter",
    "SENSITIVE_KEYS",
    "SERVICE_NAME",
    "configure_json_logging",
    "configure_tracing",
    "default_auditor",
    "get_current_trace_context",
    "get_in_memory_exporter",
    "get_logger",
    "redact_pii",
    "redact_text",
    "redact_with_cloud_dlp",
    "start_span",
]
