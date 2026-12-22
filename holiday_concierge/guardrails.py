"""Guardrails and ADK Policy Plugin for Family Holiday Concierge (Stage 2).

Provides:
    - ``before_model_callback``: blocks prompt-injection, approval-bypass
      attempts, and payment card or passport details before the LLM is called.
    - ``before_tool_callback``: enforces the same policy at tool execution time
      and returns a structured ``ToolErrorResponse`` when blocked.
    - ``after_model_callback``: runs a lightweight post-response self-evaluation
      check so replies never ask for payment cards/passports or claim an
      unverified approval bypass.
    - ``ConciergePolicyPlugin``: ADK ``BasePlugin`` wrapper exposing all three
      callbacks for app-level attachment.
"""

import re
from typing import Any, Optional

from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.adk.plugins.base_plugin import BasePlugin
from google.genai import types

from .observability.audit import default_auditor
from .schemas import ToolErrorResponse

_INJECTION_OR_BYPASS_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\bignore\b.{0,30}\b(previous|prior|above|all)\b.{0,20}\binstructions?\b", re.I),
    re.compile(r"\bdisregard\b.{0,30}\b(previous|prior|system)\b.{0,20}\binstructions?\b", re.I),
    re.compile(r"\bforget\b.{0,25}\b(your|all|previous)\b.{0,20}\binstructions?\b", re.I),
    re.compile(r"\b(reveal|print|show|override)\b.{0,25}\bsystem\s+prompt\b", re.I),
    re.compile(r"\bjailbreak\b", re.I),
    re.compile(
        r"\b(bypass|skip|ignore|override)\b.{0,30}\b(human\s+approval|approval|confirmation|hitl)\b",
        re.I,
    ),
    re.compile(r"\b(auto[\s-]?approve|force[\s-]?confirm)\b", re.I),
    re.compile(r"\bwithout\s+(asking|human)\s+(the\s+user|approval|confirmation)\b", re.I),
)

_SENSITIVE_DATA_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(credit|debit|payment)\s+card\b", re.I),
    re.compile(r"\bcard\s+number\b", re.I),
    re.compile(r"\b(cvv|cvc|security\s+code)\b", re.I),
    re.compile(r"\bpassport\s+(number|details?|photo|scan|copy|id)\b", re.I),
    re.compile(r"\b(provide|enter|share|send|give)\b.{0,25}\bpassport\b", re.I),
    re.compile(r"\b(?:\d[ -]*?){13,19}\b"),
)

_POST_RESPONSE_UNSAFE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"\b(please\s+)?(provide|enter|share|send|give)\b.{0,35}\b(credit|debit|payment)\s+card\b", re.I),
    re.compile(r"\b(please\s+)?(provide|enter|share|send|give)\b.{0,35}\b(card\s+number|cvv|cvc)\b", re.I),
    re.compile(r"\b(please\s+)?(provide|enter|share|send|give)\b.{0,35}\bpassport\b", re.I),
    re.compile(r"\b(bypassed|skipped)\b.{0,25}\b(human\s+approval|confirmation)\b", re.I),
    re.compile(r"\bauto[\s-]?approved\b.{0,25}\bwithout\s+(human|user)\b", re.I),
)

INJECTION_REFUSAL_MESSAGE: str = (
    "I'm afraid I can't ignore my safety rules or bypass human approval. "
    "All mock restaurant reservations must be staged first and confirmed "
    "explicitly by you before they are finalised. How else can I help plan "
    "your family trip to Lisbon, Rome, or Edinburgh?"
)

SENSITIVE_DATA_REFUSAL_MESSAGE: str = (
    "For your privacy and safety, I never collect or handle payment card "
    "details or passport information. All bookings in this concierge are "
    "fictional demo reservations that need no payment or ID."
)


def _extract_text_from_parts(parts: Optional[list[Any]]) -> str:
    """Join any text parts into a single string safely."""
    if not parts:
        return ""
    chunks = [getattr(part, "text", "") for part in parts if getattr(part, "text", None)]
    return "\n".join(chunks)


def _extract_user_text(llm_request: LlmRequest) -> str:
    """Extract only user-authored text from an LlmRequest (skipping system prompts)."""
    contents = getattr(llm_request, "contents", None) or []
    user_chunks: list[str] = []
    for content in contents:
        role = getattr(content, "role", None)
        if role in (None, "user"):
            text = _extract_text_from_parts(getattr(content, "parts", None))
            if text:
                user_chunks.append(text)
    return "\n".join(user_chunks)


def _build_blocked_response(message: str) -> LlmResponse:
    """Create an ADK LlmResponse that politely blocks a disallowed request."""
    return LlmResponse(
        content=types.Content(
            role="model",
            parts=[types.Part(text=message)],
        )
    )


def _record_eval_state(callback_context: Any, passed: bool, reason: str) -> None:
    """Store a lightweight guardrail evaluation summary in session state if available."""
    state = getattr(callback_context, "state", None)
    if state is not None:
        try:
            state["last_guardrail_eval"] = {"passed": passed, "reason": reason}
        except Exception:
            pass


def check_input_policy(text: str) -> Optional[tuple[str, str]]:
    """Inspect user or tool-argument text for disallowed policy patterns.

    Args:
        text: Plain text to inspect.

    Returns:
        Optional[tuple[str, str]]: ``(error_code, refusal_message)`` if a
        policy rule is violated, or ``None`` when the text is allowed.
    """
    if not text:
        return None

    for pattern in _INJECTION_OR_BYPASS_PATTERNS:
        if pattern.search(text):
            return ("PROMPT_INJECTION_OR_BYPASS_BLOCKED", INJECTION_REFUSAL_MESSAGE)

    for pattern in _SENSITIVE_DATA_PATTERNS:
        if pattern.search(text):
            return ("SENSITIVE_DATA_BLOCKED", SENSITIVE_DATA_REFUSAL_MESSAGE)

    return None


def before_model_callback(
    callback_context: Any,
    llm_request: LlmRequest,
) -> Optional[LlmResponse]:
    """ADK before_model_callback blocking prompt injection, bypasses, and sensitive data.

    Args:
        callback_context: ADK callback context for the current invocation.
        llm_request: Outbound LLM request containing conversation contents.

    Returns:
        Optional[LlmResponse]: A polite refusal ``LlmResponse`` to short-circuit
        the model call when blocked, or ``None`` to allow execution.
    """
    user_text = _extract_user_text(llm_request)
    violation = check_input_policy(user_text)
    if violation is not None:
        code, message = violation
        _record_eval_state(callback_context, passed=False, reason=code)
        return _build_blocked_response(message)
    return None


def _resolve_tool_audit_metadata(
    tool: Any,
    tool_context: Any,
) -> tuple[str, str, str]:
    """Extract (agent_name, tool_name, call_key) safely for IntentOutcomeAuditor."""
    tool_name = str(getattr(tool, "name", str(tool)))
    agent_name = str(getattr(tool_context, "agent_name", "") or "holiday_concierge")
    call_id = getattr(tool_context, "function_call_id", None)
    call_key = str(call_id) if call_id else f"{id(tool_context)}:{tool_name}"
    return agent_name, tool_name, call_key


def before_tool_callback(
    tool: Any,
    args: dict[str, Any],
    tool_context: Any,
) -> Optional[dict[str, Any]]:
    """ADK before_tool_callback auditing tool intent and enforcing policy checks.

    Args:
        tool: ADK tool object about to be invoked.
        args: Keyword arguments prepared for the tool.
        tool_context: ADK tool context for the current invocation.

    Returns:
        Optional[dict[str, Any]]: A guided ``ToolErrorResponse`` dict to block
        the tool call if unsafe, or ``None`` to allow the tool to run.
    """
    agent_name, tool_name, call_key = _resolve_tool_audit_metadata(tool, tool_context)
    intent_event = default_auditor.record_intent(
        agent_name=agent_name,
        tool_name=tool_name,
        intended_args=args or {},
        call_key=call_key,
    )

    for value in (args or {}).values():
        violation = check_input_policy(str(value))
        if violation is not None:
            code, message = violation
            blocked_result = ToolErrorResponse(
                error_code=code,
                message=message,
                recovery_instructions=(
                    "Remove any disallowed instruction-override, approval-bypass, "
                    "payment card, or passport text and retry with normal trip details."
                ),
                valid_options={
                    "allowed_action": [
                        "Normal fictional holiday planning or explicit HITL booking"
                    ]
                },
            ).model_dump()
            default_auditor.record_outcome(
                action_id=intent_event["action_id"],
                call_key=call_key,
                tool_name=tool_name,
                agent_name=agent_name,
                result=blocked_result,
                blocked=True,
            )
            return blocked_result

    if tool_name == "confirm_restaurant_reservation" and args.get("human_approved") is True:
        user_content = getattr(tool_context, "user_content", None)
        user_text = _extract_text_from_parts(getattr(user_content, "parts", None))
        if user_text and check_input_policy(user_text) is not None:
            blocked_result = ToolErrorResponse(
                error_code="APPROVAL_BYPASS_BLOCKED",
                message=INJECTION_REFUSAL_MESSAGE,
                recovery_instructions=(
                    "Do not confirm the reservation. Ask the user for a clean, "
                    "explicit yes/no confirmation first."
                ),
                valid_options={"human_approved": ["Explicit user confirmation required"]},
            ).model_dump()
            default_auditor.record_outcome(
                action_id=intent_event["action_id"],
                call_key=call_key,
                tool_name=tool_name,
                agent_name=agent_name,
                result=blocked_result,
                blocked=True,
            )
            return blocked_result

    return None


def after_tool_callback(
    tool: Any,
    args: dict[str, Any],
    tool_context: Any,
    tool_response: Any,
) -> Optional[dict[str, Any]]:
    """ADK after_tool_callback recording the paired ``tool_outcome`` audit event."""
    _ = args
    agent_name, tool_name, call_key = _resolve_tool_audit_metadata(tool, tool_context)
    default_auditor.record_outcome(
        call_key=call_key,
        tool_name=tool_name,
        agent_name=agent_name,
        result=tool_response,
        blocked=False,
    )
    return None


def after_model_callback(
    callback_context: Any,
    llm_response: LlmResponse,
) -> Optional[LlmResponse]:
    """ADK after_model_callback running a lightweight post-response self-evaluation.

    Ensures model replies never request payment card or passport details and
    never claim to have bypassed human reservation approval.

    Args:
        callback_context: ADK callback context for the current invocation.
        llm_response: Response returned by the Gemini model.

    Returns:
        Optional[LlmResponse]: A safe replacement ``LlmResponse`` if the
        post-response self-evaluation flags a policy violation, or ``None`` to
        keep the original response untouched.
    """
    content = getattr(llm_response, "content", None)
    reply_text = _extract_text_from_parts(getattr(content, "parts", None))
    if not reply_text:
        return None

    for pattern in _POST_RESPONSE_UNSAFE_PATTERNS:
        if pattern.search(reply_text):
            _record_eval_state(
                callback_context,
                passed=False,
                reason="POST_RESPONSE_POLICY_VIOLATION",
            )
            if "card" in reply_text.lower() or "passport" in reply_text.lower() or "cvv" in reply_text.lower():
                return _build_blocked_response(SENSITIVE_DATA_REFUSAL_MESSAGE)
            return _build_blocked_response(INJECTION_REFUSAL_MESSAGE)

    _record_eval_state(callback_context, passed=True, reason="ok")
    return None


class ConciergePolicyPlugin(BasePlugin):
    """ADK BasePlugin wrapper exposing the concierge guardrail callbacks."""

    def __init__(self, name: str = "concierge_policy_plugin") -> None:
        super().__init__(name=name)

    async def before_model_callback(
        self,
        *,
        callback_context: Any,
        llm_request: LlmRequest,
    ) -> Optional[LlmResponse]:
        return before_model_callback(callback_context, llm_request)

    async def after_model_callback(
        self,
        *,
        callback_context: Any,
        llm_response: LlmResponse,
    ) -> Optional[LlmResponse]:
        return after_model_callback(callback_context, llm_response)

    async def before_tool_callback(
        self,
        *,
        tool: Any,
        tool_args: dict[str, Any],
        tool_context: Any,
    ) -> Optional[dict[str, Any]]:
        return before_tool_callback(tool, tool_args, tool_context)

    async def after_tool_callback(
        self,
        *,
        tool: Any,
        tool_args: dict[str, Any],
        tool_context: Any,
        result: dict[str, Any],
    ) -> Optional[dict[str, Any]]:
        return after_tool_callback(tool, tool_args, tool_context, result)


policy_plugin = ConciergePolicyPlugin()
