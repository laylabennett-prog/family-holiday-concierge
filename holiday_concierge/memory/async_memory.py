"""Background asynchronous memory consolidation for Family Holiday Concierge (Stage 3).

Uses ``asyncio.Queue``, ``asyncio.create_task``, and ``asyncio.to_thread`` so
writing concise session memory summaries to SQLite never blocks a live agent turn.
"""

import asyncio
from typing import Any, Optional

from ..guardrails import check_input_policy
from ..observability.logging import get_logger
from ..observability.redaction import redact_text
from ..observability.tracing import start_span
from .store import ConciergeStateStore, get_state_store

MAX_MEMORY_NOTE_CHARS: int = 280
_logger = get_logger("holiday_concierge.memory.async_memory")


def _consolidate_note(raw_note: str) -> str:
    """Redact PII, normalise whitespace, and trim a turn note into a concise summary."""
    scrubbed = redact_text(raw_note)
    cleaned = " ".join(scrubbed.split())
    if len(cleaned) > MAX_MEMORY_NOTE_CHARS:
        return cleaned[: MAX_MEMORY_NOTE_CHARS - 3].rstrip() + "..."
    return cleaned


class AsyncMemoryConsolidator:
    """Non-blocking background worker that consolidates and persists session memories."""

    def __init__(
        self,
        store: Optional[ConciergeStateStore] = None,
        max_queue_size: int = 100,
    ) -> None:
        self._store: Optional[ConciergeStateStore] = store
        self._max_queue_size: int = max_queue_size
        self._queue: Optional[asyncio.Queue[Optional[tuple[str, str, str]]]] = None
        self._worker_task: Optional[asyncio.Task[None]] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None

    def _resolve_store(self) -> ConciergeStateStore:
        return self._store if self._store is not None else get_state_store()

    def start(self) -> None:
        """Start the background worker task on the active asyncio event loop."""
        loop = asyncio.get_running_loop()
        if (
            self._worker_task is not None
            and not self._worker_task.done()
            and self._loop is loop
        ):
            return

        self._loop = loop
        self._queue = asyncio.Queue(maxsize=self._max_queue_size)
        self._worker_task = asyncio.create_task(
            self._worker_loop(),
            name="concierge-async-memory-worker",
        )

    def enqueue_memory(
        self,
        user_id: str,
        session_id: str,
        raw_note: str,
    ) -> bool:
        """Enqueue a session memory note without blocking the caller.

        Returns ``True`` when the note was queued for background persistence, or
        ``False`` if no event loop is running, the note is empty/unsafe, or the
        queue is full.
        """
        summary = _consolidate_note(raw_note)
        if not summary or check_input_policy(summary) is not None:
            return False

        try:
            self.start()
        except RuntimeError:
            return False

        if self._queue is None:
            return False

        try:
            self._queue.put_nowait((user_id, session_id, summary))
            return True
        except asyncio.QueueFull:
            return False

    async def _worker_loop(self) -> None:
        """Drain queued memory notes and persist them via ``asyncio.to_thread``."""
        assert self._queue is not None
        while True:
            item = await self._queue.get()
            try:
                if item is None:
                    return
                user_id, session_id, summary = item
                store = self._resolve_store()
                with start_span(
                    "memory.consolidate_session_note",
                    attributes={"user_id": user_id, "session_id": session_id},
                ):
                    await asyncio.to_thread(
                        store.add_session_memory,
                        user_id,
                        session_id,
                        summary,
                    )
                    _logger.debug(
                        "Consolidated session memory note",
                        extra={"user_id": user_id, "session_id": session_id},
                    )
            finally:
                self._queue.task_done()

    async def flush_and_stop(self) -> None:
        """Wait for all queued memories to persist, then stop the worker cleanly."""
        if self._queue is None or self._worker_task is None:
            return

        await self._queue.join()
        await self._queue.put(None)
        await self._worker_task
        self._queue = None
        self._worker_task = None
        self._loop = None


# Shared non-blocking consolidator used by the Coordinator's after_agent_callback.
default_memory_consolidator = AsyncMemoryConsolidator()


def after_agent_memory_callback(callback_context: Any) -> None:
    """Safe non-blocking ADK ``after_agent_callback`` that enqueues a brief turn note.

    Always returns ``None`` so the agent's visible reply is never altered.
    """
    try:
        session = getattr(callback_context, "session", None)
        user_id = str(getattr(session, "user_id", "") or "family-demo")
        session_id = str(getattr(session, "id", "") or "session-default")
        agent_name = str(getattr(callback_context, "agent_name", "concierge"))

        user_content = getattr(callback_context, "user_content", None)
        parts = getattr(user_content, "parts", None) or []
        user_text = " ".join(
            getattr(part, "text", "") for part in parts if getattr(part, "text", None)
        ).strip()

        if not user_text:
            return None

        note = f"Turn handled by {agent_name}: user asked '{user_text[:180]}'"
        default_memory_consolidator.enqueue_memory(
            user_id=user_id,
            session_id=session_id,
            raw_note=note,
        )
    except Exception:
        # Background memory consolidation must never break a live user turn.
        return None
    return None
