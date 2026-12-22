# Family Holiday Concierge (v1 Spec)

## Problem
Planning a family holiday when an adult is vegetarian and a child is not means
juggling separate menus, weather and kid-friendly activities across lots of tabs.

## Goal for v1 (Days 1 and 2)
Build a small, 100% synthetic Python ADK agent in a folder called holiday_concierge
using only fictional data (no real businesses, no personal details, no API keys).

## Supported Fictional Cities (3)
Lisbon, Rome and Edinburgh (2 to 3 fictional restaurants each, including at least one
meat-only venue in Lisbon so we can verify vegetarian filtering works).

## Required Behaviour
1. Clear system instructions acting as a friendly British English family travel planner.
   Never invent dishes outside tool results. Always highlight one option for the adult
   and one option for the child.
2. One tool called search_dual_diet_restaurants with:
   - A clear Google-style docstring explaining every parameter and return value.
   - Strict Pydantic v2 input validation (destination, adult_diet, child_diet, price_tier).
   - Guided error handling: if a city is unsupported or no venue matches, return a
     structured error dict with recovery_instructions and valid_options instead of crashing.
3. Model: gemini-3.5-flash for v1 (we will add Pro routing and multi-agent in Stage 2).
4. Load GEMINI_API_KEY from the environment only (never hardcode keys).

## Stage 2 (v2): Multi-Agent, Routing, Guardrails & HITL

### Scope Boundary
Stay 100% synthetic and in-memory only (no real names, emails, keys, internal links,
persistent SQLite/memory, OpenTelemetry/JSON logging, or Terraform yet).

### Multi-Agent Architecture (ADK)
- `root_agent` (Coordinator `LlmAgent`): Greets families in friendly British English
  and routes requests to either the planning workflow or the booking concierge.
- `holiday_planning_workflow` (`SequentialAgent`):
  1. `trip_research_pipeline` (`ParallelAgent`) running `weather_scout_agent` and
     `restaurant_scout_agent` concurrently.
  2. `itinerary_planner_agent` (`LlmAgent`) combining weather, fictional family
     activities, and dual-diet restaurants into a cohesive day plan.
- `booking_concierge_agent` (`LlmAgent`): Handles mock restaurant reservations using
  a two-step Human-in-the-Loop (HITL) approval flow.

### Stage 2 Synthetic Data & Validated Tools
- Expand fictional data for Lisbon, Rome, and Edinburgh with seasonal weather
  (`spring`, `summer`, `autumn`, `winter`) and kid-friendly activities.
- All tools enforce strict Pydantic v2 (`extra="forbid"`) schemas, thorough
  Google-style docstrings, and guided `ToolErrorResponse` dicts:
  - `search_dual_diet_restaurants` (from v1)
  - `lookup_synthetic_destination_weather`
  - `plan_family_day_itinerary`
  - `request_restaurant_reservation_approval` (stages an in-memory pending booking
    with an `approval_id` and calls `tool_context.request_confirmation` when available)
  - `confirm_restaurant_reservation` (confirms only when `human_approved=True` for a
    pending `approval_id`; cancels cleanly when `False`; rejects replay or unknown IDs)

### Strategic Model Routing
- `holiday_concierge/routing.py` provides `select_model_for_task()`:
  - Fast lookups (`weather_lookup`, `restaurant_search`, `booking_stage`) -> `gemini-3.5-flash`
  - Complex reasoning (`coordinator`, `itinerary_planning`, or lookups with 4+ constraints)
    -> `gemini-3.1-pro-preview`

### Guardrails & Policy Plugin
- `holiday_concierge/guardrails.py` provides ADK `before_model_callback`,
  `after_model_callback`, `before_tool_callback`, and an ADK `BasePlugin` wrapper
  (`ConciergePolicyPlugin`).
- Blocks prompt-injection or human-approval bypass attempts, never allows payment
  card or passport requests, and runs a lightweight post-response self-evaluation check.

## Stage 3 (v3): Context, Persistent State, Compaction & Async Memory

### Scope Boundary
Stay 100% synthetic (no real names, emails, keys, internal links, Day 4 OpenTelemetry/JSON
logging/full PII redaction, or Day 5 Terraform/Secret Manager/CI yet). Keep the verified
models (`gemini-3.5-flash` and `gemini-3.1-pro-preview`) and keep `root_agent` loadable
by `adk web`.

### Persistent Session State (`holiday_concierge/memory/store.py`)
- `ConciergeStateStore` backed by SQLite (path from `CONCIERGE_DB_PATH`, defaulting to
  `concierge_state.db`) with tables for `traveller_profiles`, `session_memories`, and
  `reservation_approvals`.
- Stage 2 HITL reservation approvals (`pending_confirmation`, `confirmed`, `cancelled`)
  persist in `ConciergeStateStore` across restarts with identical tool signatures.
- Two validated profile tools attached to `root_agent` (strict Pydantic v2 `extra="forbid"`,
  Google-style docstrings, guided `ToolErrorResponse`):
  - `save_traveller_dietary_profile`: allows pseudonymous IDs (for example `family-01`)
    and rejects emails or spaces in `user_id`; stores `adult_diet`, `child_diet`,
    `allergies`, `pace`, and `favourite_cuisines`.
  - `get_traveller_dietary_profile`: retrieves a saved profile or returns a guided
    `PROFILE_NOT_FOUND` error.
- `build_adk_session_service(db_path)` returns an ADK SQLite-backed session service
  (`SqliteSessionService` or `DatabaseSessionService`) with a clean fallback to
  `InMemorySessionService` if optional async DB drivers are unavailable.

### History Compaction (`holiday_concierge/memory/compaction.py`)
- `compact_conversation_history(messages, max_tokens=2400, keep_recent_turns=4)` estimates
  token usage, keeps short chats untouched, and collapses older turns into a single concise
  system summary when over budget.
- `build_adk_compaction_config(compaction_interval=5, overlap_size=2)` builds ADK's
  `EventsCompactionConfig`, wired into an ADK `App` and `build_runner()` helper in
  `holiday_concierge/agent.py`.

### Async Memory Operations (`holiday_concierge/memory/async_memory.py`)
- `AsyncMemoryConsolidator` uses `asyncio.Queue`, `asyncio.create_task`, and
  `asyncio.to_thread` to consolidate and persist short session memory notes into
  `ConciergeStateStore` in the background without blocking turns, plus `flush_and_stop()`.
- Wired via a safe non-blocking `after_agent_callback` hook on `root_agent`.

### Production Migration Note
- Local SQLite persistence and background consolidation swap cleanly for Vertex AI Session
  Service and Vertex AI Memory Bank in production deployments.
