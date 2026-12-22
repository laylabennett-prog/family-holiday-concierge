"""Conversation history compaction and ADK EventsCompactionConfig helpers (Stage 3)."""

import os
from typing import Any, Optional, Sequence

from google.adk.apps.app import EventsCompactionConfig

DEFAULT_MAX_TOKENS: int = 2400
DEFAULT_KEEP_RECENT_TURNS: int = 4
DEFAULT_COMPACTION_INTERVAL: int = 5
DEFAULT_OVERLAP_SIZE: int = 2


def estimate_tokens(text: str) -> int:
    """Estimate token count using a simple, readable ~4 characters-per-token rule."""
    stripped = text.strip()
    if not stripped:
        return 0
    return max(1, (len(stripped) + 3) // 4)


def estimate_messages_tokens(messages: Sequence[dict[str, Any]]) -> int:
    """Estimate total tokens across a sequence of chat message dictionaries."""
    total = 0
    for message in messages:
        role = str(message.get("role", ""))
        content = str(message.get("content", ""))
        total += estimate_tokens(role) + estimate_tokens(content) + 4
    return total


def _summarise_older_turns(
    older_messages: Sequence[dict[str, Any]],
    char_budget: int,
) -> str:
    """Collapse older turns into one concise, bounded system summary string."""
    snippets: list[str] = []
    for msg in older_messages:
        role = str(msg.get("role", "user")).strip() or "user"
        raw = " ".join(str(msg.get("content", "")).split())
        if not raw:
            continue
        snippet = raw[:70] + ("..." if len(raw) > 70 else "")
        snippets.append(f"{role}: {snippet}")

    header = f"Earlier conversation summary ({len(older_messages)} turns compacted): "
    body = " | ".join(snippets) if snippets else "prior holiday planning context."
    full_summary = header + body

    effective_budget = max(len(header) + 24, char_budget)
    if len(full_summary) > effective_budget:
        return full_summary[: effective_budget - 3].rstrip() + "..."
    return full_summary


def compact_conversation_history(
    messages: list[dict[str, Any]],
    max_tokens: int = DEFAULT_MAX_TOKENS,
    keep_recent_turns: int = DEFAULT_KEEP_RECENT_TURNS,
) -> list[dict[str, Any]]:
    """Compact older conversation turns when estimated tokens exceed ``max_tokens``.

    Short conversations that fit within ``max_tokens`` (or contain at most
    ``keep_recent_turns`` messages) are returned untouched. When over budget,
    older messages are collapsed into a single concise ``system`` summary
    message followed by the most recent ``keep_recent_turns`` turns.

    Args:
        messages: Ordered list of message dicts with ``"role"`` and ``"content"``.
        max_tokens: Soft token budget before compaction triggers. Defaults to
            ``2400``.
        keep_recent_turns: Number of latest turns to keep verbatim. Defaults to
            ``4``.

    Returns:
        list[dict[str, Any]]: Original messages (copied) if within budget, or
        ``[system_summary, *recent_messages]`` when compacted.
    """
    if not messages:
        return []

    current_tokens = estimate_messages_tokens(messages)
    safe_keep = max(0, keep_recent_turns)

    if current_tokens <= max_tokens or len(messages) <= safe_keep:
        return [dict(msg) for msg in messages]

    if safe_keep == 0:
        older = messages
        recent: list[dict[str, Any]] = []
    else:
        older = messages[:-safe_keep]
        recent = [dict(msg) for msg in messages[-safe_keep:]]

    recent_tokens = estimate_messages_tokens(recent)
    older_tokens = estimate_messages_tokens(older)

    # Keep the summary comfortably smaller than both the older turns and remaining budget.
    remaining_token_budget = max(25, max_tokens - recent_tokens - 10)
    target_summary_tokens = min(remaining_token_budget, max(25, older_tokens // 3), 180)
    summary_text = _summarise_older_turns(
        older_messages=older,
        char_budget=target_summary_tokens * 4,
    )

    summary_message = {"role": "system", "content": summary_text}
    return [summary_message, *recent]


def _read_positive_int_env(env_var: str, default: int) -> int:
    """Read a positive integer environment variable with a safe fallback."""
    raw = os.environ.get(env_var)
    if raw is None:
        return default
    try:
        parsed = int(raw.strip())
        return parsed if parsed > 0 else default
    except ValueError:
        return default


def build_adk_compaction_config(
    compaction_interval: Optional[int] = None,
    overlap_size: Optional[int] = None,
) -> EventsCompactionConfig:
    """Create ADK's ``EventsCompactionConfig`` for sliding-window event compaction.

    Args:
        compaction_interval: Number of turns between compaction passes.
            Defaults to ``CONCIERGE_COMPACTION_INTERVAL`` or ``5``.
        overlap_size: Number of recent turns kept as overlap across compactions.
            Defaults to ``CONCIERGE_COMPACTION_OVERLAP`` or ``2``.

    Returns:
        EventsCompactionConfig: Ready-to-wire ADK compaction configuration.
    """
    interval = (
        compaction_interval
        if compaction_interval is not None
        else _read_positive_int_env(
            "CONCIERGE_COMPACTION_INTERVAL",
            DEFAULT_COMPACTION_INTERVAL,
        )
    )
    overlap = (
        overlap_size
        if overlap_size is not None
        else _read_positive_int_env(
            "CONCIERGE_COMPACTION_OVERLAP",
            DEFAULT_OVERLAP_SIZE,
        )
    )
    return EventsCompactionConfig(
        compaction_interval=interval,
        overlap_size=overlap,
    )
