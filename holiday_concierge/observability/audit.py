"""Intent vs. Outcome structured audit logging for tool calls (Stage 4)."""

import threading
import time
from typing import Any, Optional
import uuid

from .logging import get_logger
from .redaction import redact_pii, redact_text
from .tracing import get_current_trace_context

_audit_logger = get_logger("holiday_concierge.audit")


class IntentOutcomeAuditor:
    """Records paired ``tool_intent`` and ``tool_outcome`` audit events with shared ``action_id``."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._pending_by_action: dict[str, dict[str, Any]] = {}
        self._action_by_call_key: dict[str, str] = {}
        self._records: list[dict[str, Any]] = []

    def record_intent(
        self,
        *,
        agent_name: str,
        tool_name: str,
        intended_args: dict[str, Any],
        call_key: Optional[str] = None,
    ) -> dict[str, Any]:
        """Record a ``tool_intent`` event before a tool executes.

        Args:
            agent_name: Name of the invoking ADK agent.
            tool_name: Name of the tool about to run.
            intended_args: Raw tool arguments (automatically redacted before logging).
            call_key: Optional correlation key (such as ``function_call_id``) to
                prevent duplicate intent records when both plugin and agent
                callbacks are attached.

        Returns:
            dict[str, Any]: The emitted ``tool_intent`` audit record containing ``action_id``.
        """
        with self._lock:
            if call_key and call_key in self._action_by_call_key:
                existing_id = self._action_by_call_key[call_key]
                existing = self._pending_by_action.get(existing_id)
                if existing is not None:
                    return dict(existing["intent_event"])

            action_id = f"ACT-{uuid.uuid4().hex[:10].upper()}"
            trace_id, span_id = get_current_trace_context()
            redacted_args = redact_pii(intended_args or {})

            intent_event: dict[str, Any] = {
                "event_type": "tool_intent",
                "action_id": action_id,
                "agent_name": agent_name,
                "tool_name": tool_name,
                "intended_args": redacted_args,
                "trace_id": trace_id,
                "span_id": span_id,
            }

            self._pending_by_action[action_id] = {
                "started_at": time.perf_counter(),
                "agent_name": agent_name,
                "tool_name": tool_name,
                "intent_event": intent_event,
                "call_key": call_key,
            }
            if call_key:
                self._action_by_call_key[call_key] = action_id
            self._records.append(intent_event)

        _audit_logger.info(
            f"Tool intent: {agent_name} -> {tool_name}",
            extra=intent_event,
        )
        return dict(intent_event)

    def record_outcome(
        self,
        *,
        action_id: Optional[str] = None,
        call_key: Optional[str] = None,
        tool_name: str = "",
        agent_name: str = "unknown",
        result: Any = None,
        blocked: bool = False,
    ) -> Optional[dict[str, Any]]:
        """Record a paired ``tool_outcome`` event after a tool finishes or is blocked.

        Args:
            action_id: Explicit ``action_id`` returned by ``record_intent()``.
            call_key: Optional correlation key matching ``record_intent()``.
            tool_name: Fallback tool name if no pending intent exists.
            agent_name: Fallback agent name if no pending intent exists.
            result: Tool return dictionary or error payload.
            blocked: Set ``True`` if a guardrail blocked the tool before execution.

        Returns:
            Optional[dict[str, Any]]: The emitted ``tool_outcome`` audit record,
            or ``None`` if ``call_key`` was already finalised.
        """
        with self._lock:
            resolved_id = action_id
            if resolved_id is None and call_key is not None:
                resolved_id = self._action_by_call_key.pop(call_key, None)
                if resolved_id is None:
                    return None

            pending = (
                self._pending_by_action.pop(resolved_id, None)
                if resolved_id is not None
                else None
            )
            if pending is not None:
                stored_key = pending.get("call_key")
                if stored_key and stored_key in self._action_by_call_key:
                    self._action_by_call_key.pop(stored_key, None)
                latency_ms = round(
                    (time.perf_counter() - float(pending["started_at"])) * 1000.0,
                    2,
                )
                resolved_agent = str(pending["agent_name"])
                resolved_tool = str(pending["tool_name"])
            else:
                resolved_id = resolved_id or f"ACT-{uuid.uuid4().hex[:10].upper()}"
                latency_ms = 0.0
                resolved_agent = agent_name
                resolved_tool = tool_name

            status = "blocked" if blocked else "ok"
            error_code: Optional[str] = None
            raw_summary = f"{resolved_tool} completed with status={status}"

            if isinstance(result, dict):
                raw_status = result.get("status")
                if not blocked and raw_status:
                    status = str(raw_status)
                if result.get("error_code") is not None:
                    error_code = str(result.get("error_code"))
                if result.get("message"):
                    raw_summary = str(result.get("message"))
                elif "total_matches" in result:
                    raw_summary = f"Returned {result['total_matches']} matches."
            elif result is not None:
                raw_summary = str(result)[:200]

            trace_id, span_id = get_current_trace_context()
            outcome_event: dict[str, Any] = {
                "event_type": "tool_outcome",
                "action_id": resolved_id,
                "agent_name": resolved_agent,
                "tool_name": resolved_tool,
                "status": status,
                "latency_ms": latency_ms,
                "error_code": error_code,
                "summary": redact_text(raw_summary),
                "trace_id": trace_id,
                "span_id": span_id,
            }
            self._records.append(outcome_event)

        _audit_logger.info(
            f"Tool outcome: {resolved_tool} -> {status}",
            extra=outcome_event,
        )
        return dict(outcome_event)

    def get_records(self) -> list[dict[str, Any]]:
        """Return a shallow copy of recorded audit events (useful for inspection)."""
        with self._lock:
            return [dict(item) for item in self._records]

    def clear(self) -> None:
        """Clear in-memory audit history (helper for isolated tests)."""
        with self._lock:
            self._pending_by_action.clear()
            self._action_by_call_key.clear()
            self._records.clear()


default_auditor = IntentOutcomeAuditor()
