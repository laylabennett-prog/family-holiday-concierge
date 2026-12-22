"""Offline unit tests for SQLite persistence, compaction, and async memory."""

import asyncio
from pathlib import Path
from types import SimpleNamespace

from google.adk.apps.app import EventsCompactionConfig
from google.adk.sessions import BaseSessionService
from google.genai import types

from holiday_concierge.memory import (
    AsyncMemoryConsolidator,
    ConciergeStateStore,
    after_agent_memory_callback,
    build_adk_compaction_config,
    build_adk_session_service,
    compact_conversation_history,
    default_memory_consolidator,
    estimate_messages_tokens,
)
from holiday_concierge.schemas import PendingReservation, TravellerDietaryProfile


def test_state_store_persists_profile_and_approval_across_instances(tmp_path: Path) -> None:
    db_file = tmp_path / "state.db"
    store_a = ConciergeStateStore(db_file)
    profile = TravellerDietaryProfile(
        user_id="family-01",
        adult_diet="vegetarian",
        child_diet="non-vegetarian",
        allergies=["sesame"],
        pace="balanced",
        favourite_cuisines=["portuguese"],
    )
    reservation = PendingReservation(
        approval_id="RES-TEST01",
        status="pending_confirmation",
        destination="lisbon",
        restaurant_name="Tilework Bistro",
        party_size=2,
        requested_date="2027-04-12",
        requested_time="18:00",
        adult_diet="vegetarian",
        child_diet="non_vegetarian",
        special_notes="Call +44 7700 900123 or demo.parent@example.com",
    )
    store_a.save_traveller_profile(profile)
    store_a.save_reservation_approval(reservation)

    store_b = ConciergeStateStore(db_file)
    reloaded_profile = store_b.get_traveller_profile("family-01")
    reloaded_res = store_b.get_reservation_approval("RES-TEST01")
    assert reloaded_profile == profile
    assert reloaded_res is not None
    assert reloaded_res.approval_id == "RES-TEST01"
    assert "7700 900123" not in reloaded_res.special_notes
    assert "demo.parent@example.com" not in reloaded_res.special_notes


def test_history_compaction_and_adk_config() -> None:
    short_chat = [
        {"role": "user", "content": "Hello"},
        {"role": "assistant", "content": "Hi there!"},
    ]
    assert compact_conversation_history(short_chat, max_tokens=2400, keep_recent_turns=4) == short_chat

    long_chat = [
        {
            "role": "user" if i % 2 == 0 else "assistant",
            "content": (
                f"Turn {i}: Planning fictional spring family dining across Lisbon, Rome, "
                "and Edinburgh for a vegetarian adult and non-vegetarian child."
            ),
        }
        for i in range(16)
    ]
    before = estimate_messages_tokens(long_chat)
    compacted = compact_conversation_history(long_chat, max_tokens=300, keep_recent_turns=4)
    after = estimate_messages_tokens(compacted)
    assert compacted[0]["role"] == "system"
    assert len(compacted) == 5
    assert after < before

    cfg = build_adk_compaction_config(compaction_interval=5, overlap_size=2)
    assert isinstance(cfg, EventsCompactionConfig)
    assert cfg.compaction_interval == 5
    assert cfg.overlap_size == 2


def test_async_memory_consolidator_redacts_and_flushes(
    tmp_path: Path,
    monkeypatch,
) -> None:
    db_file = tmp_path / "async_mem.db"
    monkeypatch.setenv("CONCIERGE_DB_PATH", str(db_file))
    store = ConciergeStateStore(db_file)

    async def _run() -> None:
        consolidator = AsyncMemoryConsolidator(store=store)
        ok = consolidator.enqueue_memory(
            "family-01",
            "sess-1",
            "Reach demo.parent@example.com at SW1A 1AA about Tilework Bistro.",
        )
        assert ok is True
        await consolidator.flush_and_stop()

        ctx = SimpleNamespace(
            session=SimpleNamespace(user_id="family-01", id="sess-2"),
            agent_name="family_holiday_concierge",
            user_content=types.Content(
                role="user",
                parts=[types.Part(text="Check spring weather in Lisbon")],
            ),
        )
        assert after_agent_memory_callback(ctx) is None
        await default_memory_consolidator.flush_and_stop()

    asyncio.run(_run())
    memories = ConciergeStateStore(db_file).get_session_memories("family-01")
    assert len(memories) >= 2
    summaries = " ".join(m["summary"] for m in memories)
    assert "demo.parent@example.com" not in summaries
    assert "SW1A 1AA" not in summaries


def test_build_adk_session_service(tmp_path: Path) -> None:
    svc = build_adk_session_service(tmp_path / "sessions.db")
    assert isinstance(svc, BaseSessionService)
