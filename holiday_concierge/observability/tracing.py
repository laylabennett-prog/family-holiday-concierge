"""OpenTelemetry distributed tracing helpers for Family Holiday Concierge (Stage 4).

Uses ``opentelemetry-api`` and ``opentelemetry-sdk`` locally (with an
``InMemorySpanExporter`` by default or optional ``ConsoleSpanExporter``), and
supports Google Cloud Trace export when ``ENABLE_CLOUD_TRACE=true``.
"""

from contextlib import contextmanager
import json
import os
from typing import Any, Iterator, Optional

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (
    BatchSpanProcessor,
    ConsoleSpanExporter,
    SimpleSpanProcessor,
    SpanExporter,
)
from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
    InMemorySpanExporter,
)
from opentelemetry.trace import Status, StatusCode

from .redaction import redact_pii, redact_text

SERVICE_NAME: str = "family-holiday-concierge"

_TRACING_CONFIGURED: bool = False
_DEFAULT_IN_MEMORY_EXPORTER: Optional[InMemorySpanExporter] = None


def _to_otel_attribute_value(value: Any) -> Any:
    """Convert arbitrary values into OpenTelemetry-safe redacted primitives."""
    redacted = redact_pii(value)
    if isinstance(redacted, (bool, int, float, str)):
        return redacted
    if isinstance(redacted, (list, tuple)) and all(
        isinstance(item, (bool, int, float, str)) for item in redacted
    ):
        return list(redacted)
    return json.dumps(redacted, default=str)


def _build_cloud_trace_exporter() -> Optional[SpanExporter]:
    """Load Google Cloud Trace exporter when ``ENABLE_CLOUD_TRACE=true``."""
    if os.environ.get("ENABLE_CLOUD_TRACE", "").strip().lower() != "true":
        return None
    try:
        from opentelemetry.exporter.cloud_trace import CloudTraceSpanExporter

        return CloudTraceSpanExporter()
    except Exception:
        return None


def configure_tracing(
    exporter: Optional[SpanExporter] = None,
    use_console_exporter: bool = False,
    service_name: str = SERVICE_NAME,
) -> TracerProvider:
    """Configure OpenTelemetry tracing once and return the active ``TracerProvider``.

    Args:
        exporter: Optional custom ``SpanExporter`` (such as an
            ``InMemorySpanExporter`` in tests) to attach via ``SimpleSpanProcessor``.
        use_console_exporter: If ``True``, also attaches a ``ConsoleSpanExporter``.
        service_name: OpenTelemetry ``service.name`` resource attribute.

    Returns:
        TracerProvider: Active OpenTelemetry SDK ``TracerProvider``.
    """
    global _TRACING_CONFIGURED, _DEFAULT_IN_MEMORY_EXPORTER

    current = trace.get_tracer_provider()
    if isinstance(current, TracerProvider):
        provider = current
    else:
        provider = TracerProvider(
            resource=Resource.create({"service.name": service_name})
        )
        trace.set_tracer_provider(provider)

    if not _TRACING_CONFIGURED:
        cloud_exporter = _build_cloud_trace_exporter()
        if cloud_exporter is not None:
            provider.add_span_processor(BatchSpanProcessor(cloud_exporter))
        else:
            _DEFAULT_IN_MEMORY_EXPORTER = InMemorySpanExporter()
            provider.add_span_processor(
                SimpleSpanProcessor(_DEFAULT_IN_MEMORY_EXPORTER)
            )
        _TRACING_CONFIGURED = True

    if exporter is not None:
        provider.add_span_processor(SimpleSpanProcessor(exporter))

    if use_console_exporter:
        provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))

    return provider


def get_in_memory_exporter() -> InMemorySpanExporter:
    """Return the default local ``InMemorySpanExporter`` for span inspection."""
    configure_tracing()
    global _DEFAULT_IN_MEMORY_EXPORTER
    if _DEFAULT_IN_MEMORY_EXPORTER is None:
        _DEFAULT_IN_MEMORY_EXPORTER = InMemorySpanExporter()
        configure_tracing(exporter=_DEFAULT_IN_MEMORY_EXPORTER)
    return _DEFAULT_IN_MEMORY_EXPORTER


def get_current_trace_context() -> tuple[Optional[str], Optional[str]]:
    """Return ``(trace_id, span_id)`` as lowercase hex strings for the active span."""
    span = trace.get_current_span()
    span_context = span.get_span_context() if span is not None else None
    if span_context is not None and span_context.is_valid:
        return (
            f"{span_context.trace_id:032x}",
            f"{span_context.span_id:016x}",
        )
    return (None, None)


@contextmanager
def start_span(
    name: str,
    attributes: Optional[dict[str, Any]] = None,
) -> Iterator[trace.Span]:
    """Context manager creating a traced span with redacted attributes and error capture.

    Args:
        name: Logical span name (for example ``"tool.search_dual_diet_restaurants"``).
        attributes: Optional dictionary of span attributes (automatically redacted).

    Yields:
        trace.Span: Active OpenTelemetry span.
    """
    configure_tracing()
    tracer = trace.get_tracer(SERVICE_NAME)
    with tracer.start_as_current_span(name) as span:
        if attributes:
            redacted_attrs = redact_pii(attributes)
            for key, value in redacted_attrs.items():
                if value is not None:
                    span.set_attribute(str(key), _to_otel_attribute_value(value))
        try:
            yield span
        except Exception as exc:
            span.record_exception(exc)
            span.set_status(Status(StatusCode.ERROR, redact_text(str(exc))))
            raise
