# Family Holiday Concierge (Stage 4 / v4)

A small, friendly Google ADK multi-agent demo that helps families plan days out and dual-diet meals (for example, a vegetarian adult and a non-vegetarian child) with guardrails, Human-in-the-Loop (HITL) booking approval, persistent SQLite state, history compaction, async background memory, and full Stage 4 observability and PII redaction.

All restaurants, dishes, weather forecasts, activities, and profiles are **100% fictional demo data** across three cities: **Lisbon**, **Rome**, and **Edinburgh**.

## Agent Team Architecture

```mermaid
flowchart TD
    app["ADK App (EventsCompactionConfig + ConciergePolicyPlugin)"]
    root["root_agent (Coordinator - Pro + Profile Tools + Async Memory Hook)"]
    workflow["holiday_planning_workflow (SequentialAgent)"]
    research["trip_research_pipeline (ParallelAgent)"]
    weather["weather_scout_agent (Flash)"]
    dining["restaurant_scout_agent (Flash)"]
    planner["itinerary_planner_agent (Pro)"]
    booking["booking_concierge_agent (Flash + Persistent HITL)"]

    app --> root
    root --> workflow
    root --> booking
    workflow --> research
    research --> weather
    research --> dining
    research --> planner
```

## Stage 2, Stage 3 & Stage 4 Highlights

- **Strategic model routing (`holiday_concierge/routing.py`):** `select_model_for_task()` routes quick lookups (`weather_lookup`, `restaurant_search`, `booking_stage`) to `gemini-3.5-flash` and complex reasoning (`coordinator`, `itinerary_planning`, or any request with 4+ constraints) to `gemini-3.1-pro-preview`.
- **Two-step persistent HITL booking flow:** `request_restaurant_reservation_approval` persists a mock reservation (`status: "pending_confirmation"`) in SQLite under a unique `approval_id` and calls `tool_context.request_confirmation(...)` when available. `confirm_restaurant_reservation` confirms only when `human_approved=True`, cancels cleanly when `False`, and rejects unknown or replayed IDs across restarts.
- **Persistent sessions & profiles (`holiday_concierge/memory/store.py`):** `ConciergeStateStore` uses SQLite (`CONCIERGE_DB_PATH`, defaulting to `concierge_state.db`) to store pseudonymous family dietary profiles (rejecting emails or spaces), session memory notes, and HITL reservation approvals. `build_adk_session_service()` wires ADK's SQLite session service with a safe fallback to `InMemorySessionService`.
- **History compaction (`holiday_concierge/memory/compaction.py`):** `compact_conversation_history()` collapses older turns into one concise system summary when estimated tokens exceed budget while leaving short chats untouched, and `build_adk_compaction_config()` wires ADK's `EventsCompactionConfig` into `app` and `build_runner()`.
- **Async memory consolidation (`holiday_concierge/memory/async_memory.py`):** `AsyncMemoryConsolidator` uses `asyncio.Queue`, `asyncio.create_task`, and `asyncio.to_thread` via a non-blocking `after_agent_callback` hook to persist short turn notes in the background without slowing down replies.
- **Production upgrade path:** The local SQLite store and background consolidator swap cleanly for **Vertex AI Session Service** (`VertexAiSessionService`) and **Vertex AI Memory Bank** when moving from local demo development to managed Google Cloud production.
- **Guardrails & Policy Plugin (`holiday_concierge/guardrails.py`):** ADK `before_model_callback`, `after_model_callback`, `before_tool_callback`, `after_tool_callback`, and `ConciergePolicyPlugin` block prompt-injection, approval-bypass attempts, and payment card or passport requests while auditing every tool call.
- **Observability & PII redaction (`holiday_concierge/observability/`):**
  - **PII redaction (`redaction.py`):** `redact_text()` and recursive `redact_pii()` strip emails, phone numbers, card numbers, UK postcodes, API keys, and sensitive keys before logs, spans, or SQLite writes (with optional Cloud DLP gated behind `ENABLE_CLOUD_DLP=true`).
  - **Distributed tracing (`tracing.py`):** OpenTelemetry `start_span()` wraps tool executions and async memory consolidation, exporting to an in-memory/console exporter locally or Cloud Trace when `ENABLE_CLOUD_TRACE=true`.
  - **Structured JSON logging & audit (`logging.py`, `audit.py`):** `JsonLogFormatter` emits one redacted JSON line per event correlated with active `trace_id`/`span_id` (zero bare `print()` calls), and `IntentOutcomeAuditor` logs paired `tool_intent` and `tool_outcome` records sharing an `action_id`.

## Project Layout

- `holiday_concierge/data.py` — Fictional restaurants, seasonal weather, and family activities for Lisbon, Rome, and Edinburgh (including one meat-only venue in Lisbon).
- `holiday_concierge/schemas.py` — Strict Pydantic v2 models (`extra="forbid"`) and guided `ToolErrorResponse`.
- `holiday_concierge/tools.py` — Seven validated tools (restaurants, weather, itinerary, persistent HITL booking, and pseudonymous dietary profiles).
- `holiday_concierge/memory/` — `store.py` (SQLite state & ADK session service), `compaction.py` (history compaction & ADK `EventsCompactionConfig`), and `async_memory.py` (`AsyncMemoryConsolidator` & non-blocking `after_agent_callback`).
- `holiday_concierge/observability/` — `redaction.py` (PII scrubbing + optional Cloud DLP), `tracing.py` (OpenTelemetry spans), `logging.py` (structured JSON logs), and `audit.py` (`IntentOutcomeAuditor`).
- `holiday_concierge/routing.py` — Strategic Flash vs Pro model selector.
- `holiday_concierge/guardrails.py` — ADK input/tool/output guardrails and `ConciergePolicyPlugin`.
- `holiday_concierge/agent.py` — Multi-agent hierarchy, `app`, `root_agent`, and `build_runner()`.
- `holiday_concierge/__init__.py` — Exports `root_agent` for ADK discovery.
- `requirements.txt` & `.env.example` — Dependencies and placeholder environment config (no real keys).

## Quick Setup

1. Create a virtual environment and install dependencies:

   ```bash
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   ```

2. Copy `.env.example` to `.env` and add your own `GEMINI_API_KEY`:

   ```bash
   cp .env.example .env
   ```

3. Run locally with ADK when ready:

   ```bash
   adk web --port 8000 .
   ```
