"""Offline unit tests for PII redaction, JSON logging, tracing, audit, and no print()."""

import ast
import asyncio
import io
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from holiday_concierge.agent import policy_plugin
from holiday_concierge.guardrails import after_tool_callback, before_tool_callback
from holiday_concierge.observability import (
    IntentOutcomeAuditor,
    configure_json_logging,
    configure_tracing,
    default_auditor,
    get_current_trace_context,
    get_in_memory_exporter,
    get_logger,
    redact_pii,
    redact_text,
    redact_with_cloud_dlp,
    start_span,
)


def test_redact_text_and_recursive_redact_pii(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENABLE_CLOUD_DLP", "false")
    sample = (
        "Email demo.parent@example.com, mobile +44 7700 900123, London 020 7946 0958, "
        "postcode SW1A 1AA, card 4111-2222-3333-4444, "
        "keys AIzaSySyntheticDemoKey12345 AQ.SyntheticToken987654 sk-syntheticsecret12345"
    )
    scrubbed = redact_text(sample)
    for leak in (
        "demo.parent@example.com",
        "7700 900123",
        "7946 0958",
        "SW1A 1AA",
        "4111-2222-3333-4444",
        "AIzaSySyntheticDemoKey12345",
        "AQ.SyntheticToken987654",
        "sk-syntheticsecret12345",
    ):
        assert leak not in scrubbed

    nested = redact_pii(
        {
            "city": "lisbon",
            "inner": {
                "email": "a@b.com",
                "phone": "07700 900123",
                "phone_number": "+44 7700 900123",
                "card_number": "4111222233334444",
                "passport": "AB123456",
                "address": "1 Demo Road",
                "postcode": "EH1 2NG",
                "api_key": "AIzaSySyntheticDemoKey12345",
                "password": "synthetic-password",
                "secret": "synthetic-secret",
                "token": "synthetic-token",
            },
        }
    )
    assert nested["city"] == "lisbon"
    for key in nested["inner"]:
        assert nested["inner"][key] == "[REDACTED]"

    assert redact_with_cloud_dlp("safe text") == "safe text"


def test_json_logging_and_span_trace_correlation() -> None:
    configure_tracing()
    exporter = get_in_memory_exporter()
    exporter.clear()

    stream = io.StringIO()
    configure_json_logging(level="INFO", stream=stream)
    logger = get_logger("holiday_concierge.test_obs")

    with start_span("test.obs_span", attributes={"email": "demo.parent@example.com"}):
        tid, sid = get_current_trace_context()
        assert tid is not None and len(tid) == 32
        assert sid is not None and len(sid) == 16
        logger.info(
            "Testing demo.parent@example.com at SW1A 1AA",
            extra={"secret": "never-log-me", "city": "rome"},
        )

    lines = [json.loads(line) for line in stream.getvalue().strip().splitlines()]
    assert len(lines) == 1
    record = lines[0]
    assert record["trace_id"] == tid
    assert record["span_id"] == sid
    assert record["severity"] == "INFO"
    assert record["secret"] == "[REDACTED]"
    assert "demo.parent@example.com" not in record["message"]
    assert "SW1A 1AA" not in record["message"]
    assert "test.obs_span" in [span.name for span in exporter.get_finished_spans()]


def test_intent_outcome_auditor_and_deduplication() -> None:
    auditor = IntentOutcomeAuditor()
    intent = auditor.record_intent(
        agent_name="restaurant_scout_agent",
        tool_name="search_dual_diet_restaurants",
        intended_args={"destination": "lisbon", "email": "demo.parent@example.com"},
    )
    outcome = auditor.record_outcome(
        action_id=intent["action_id"],
        tool_name="search_dual_diet_restaurants",
        agent_name="restaurant_scout_agent",
        result={"status": "ok", "total_matches": 2},
    )
    assert intent["event_type"] == "tool_intent"
    assert outcome["event_type"] == "tool_outcome"
    assert intent["action_id"] == outcome["action_id"]
    assert intent["intended_args"]["email"] == "[REDACTED]"

    default_auditor.clear()
    fake_tool = SimpleNamespace(name="search_dual_diet_restaurants")
    fake_ctx = SimpleNamespace(agent_name="restaurant_scout_agent", function_call_id="fc-dedup-1")
    asyncio.run(
        policy_plugin.before_tool_callback(
            tool=fake_tool,
            tool_args={"destination": "lisbon"},
            tool_context=fake_ctx,
        )
    )
    before_tool_callback(fake_tool, {"destination": "lisbon"}, fake_ctx)
    asyncio.run(
        policy_plugin.after_tool_callback(
            tool=fake_tool,
            tool_args={"destination": "lisbon"},
            tool_context=fake_ctx,
            result={"status": "ok"},
        )
    )
    after_tool_callback(fake_tool, {"destination": "lisbon"}, fake_ctx, {"status": "ok"})
    records = default_auditor.get_records()
    assert len(records) == 2
    assert records[0]["action_id"] == records[1]["action_id"]


def test_no_bare_print_calls_inside_package() -> None:
    package_dir = Path(__file__).resolve().parent.parent / "holiday_concierge"
    hits: list[str] = []
    for py_file in sorted(package_dir.rglob("*.py")):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "print"
            ):
                hits.append(f"{py_file}:{node.lineno}")
    assert hits == []
