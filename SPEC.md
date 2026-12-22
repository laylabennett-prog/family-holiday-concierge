# Family Holiday Concierge (v1–v5 Spec)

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
3. Model: gemini-3.5-flash for fast lookups (paired with Pro routing and multi-agent in Stage 2).
4. Load GEMINI_API_KEY from the environment only (never hardcode keys).

## Stage 2 (v2): Multi-Agent, Routing, Guardrails & HITL

### Scope Boundary
100% synthetic data only (no real names, emails, keys, real project IDs, or internal links).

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
100% synthetic data (no real names, emails, keys, real project IDs, or internal links).
Keep the verified models (`gemini-3.5-flash` and `gemini-3.1-pro-preview`) and keep
`root_agent` loadable by `adk web`.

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

## Stage 4 (v4): Structured Logging, Intent/Outcome Audit, Tracing & PII Redaction

### Scope Boundary
Keep everything 100% synthetic, preserve verified models (`gemini-3.5-flash` and
`gemini-3.1-pro-preview`), preserve all v1/v2/v3 behaviour, and keep `root_agent`
loadable by `adk web`.

### PII Redaction (`holiday_concierge/observability/redaction.py`)
- `redact_text()` and recursive `redact_pii()` scrub emails, phone numbers, credit card
  numbers, UK postcodes, API keys (`AIza...`, `AQ....`, `sk-...`), and sensitive
  dictionary keys (`email`, `phone`, `phone_number`, `card_number`, `passport`,
  `address`, `postcode`, `api_key`, `password`, `secret`, `token`).
- Optional Google Cloud DLP helper (`google.cloud.dlp_v2`) gated behind
  `ENABLE_CLOUD_DLP=true` with graceful local fallback when disabled or uninstalled.
- Wired into `ConciergeStateStore` and `AsyncMemoryConsolidator` so raw PII is never
  persisted to SQLite.

### Distributed Tracing (`holiday_concierge/observability/tracing.py`)
- Uses OpenTelemetry (`opentelemetry-api`, `opentelemetry-sdk`) with optional Cloud Trace
  export when `ENABLE_CLOUD_TRACE=true` and `InMemorySpanExporter` / `ConsoleSpanExporter`
  locally.
- Exposes `configure_tracing()`, `get_current_trace_context()` returning `(trace_id,
  span_id)` hex strings, and a `start_span(name, attributes)` context manager that redacts
  attributes and records exceptions.
- Wraps tool executions and background async memory consolidation in spans.

### Structured JSON Logging (`holiday_concierge/observability/logging.py`)
- `JsonLogFormatter` emits one JSON line per log record with ISO-8601 UTC `timestamp`,
  `severity`, `service`, `logger`, redacted `message`, active `trace_id`/`span_id`, and
  recursively redacted extra metadata.
- Provides `configure_json_logging()` and `get_logger()`, with zero bare `print()` calls
  inside `holiday_concierge/`.

### Intent vs Outcome Audit (`holiday_concierge/observability/audit.py`)
- `IntentOutcomeAuditor` pairs `record_intent()` (`event_type="tool_intent"`, `action_id`,
  `agent_name`, `tool_name`, redacted `intended_args`) before tool calls with
  `record_outcome()` (`event_type="tool_outcome"`, matching `action_id`, `status`,
  `latency_ms`, `error_code`, redacted `summary`) afterwards.
- Wired into `ConciergePolicyPlugin`, `before_tool_callback`, and `after_tool_callback`
  across the agent team.

## Stage 5 (v5): Evals, Terraform IaC, CI/CD & Secret Manager

### Scope & Hygiene
Keep everything 100% synthetic (no real names, emails, API keys, real GCP project IDs,
or internal links), preserve all v1–v4 behaviour and verified models (`gemini-3.5-flash`
and `gemini-3.1-pro-preview`), and keep `root_agent` loadable by `adk web`.

### Secure Secret Management (`holiday_concierge/secrets.py`)
- `load_secret(secret_name, env_var, settings=None, version="latest", secret_client=None)`
  and `ensure_gemini_api_key()` fetch secrets from Google Cloud Secret Manager when
  `USE_SECRET_MANAGER=true` (with optional injected `secret_client` for unit tests and
  `SecretNotConfiguredError` that never logs or prints secret values), falling back to
  `os.getenv` for local development.
- Wired into `build_runner()` in `holiday_concierge/agent.py` without breaking `adk web`
  imports when no key is present at import time.

### Automated Evaluation Suite & CI/CD
- `evals/golden_dataset.json` (10 synthetic test cases) and `evals/run_eval.py` running
  in an isolated temporary SQLite database, validating exported Pydantic JSON schemas,
  printing a JSON summary report, and exiting `0` only on a 100% pass.
- Offline `pytest` suite under `tests/` (`test_tools.py`, `test_memory.py`,
  `test_guardrails_and_routing.py`, `test_observability.py`, `test_secrets.py`,
  `test_agent_wiring.py`) using temp directories and zero live LLM calls.
- `pyproject.toml` (pytest + ruff config, `line-length = 120`) and
  `.github/workflows/ci.yml` (`permissions: contents: read`) running `ruff check`,
  `pytest -v`, `python evals/run_eval.py`, and Terraform format/validate checks.

### Infrastructure as Code & Packaging
- `infra/terraform/` (`versions.tf`, `variables.tf`, `main.tf`, `outputs.tf`,
  `terraform.tfvars.example` with `"your-sandbox-project-id"` placeholder) provisioning
  GCP APIs, a least-privilege service account, Artifact Registry Docker repo, Secret
  Manager secret container (value added out-of-band), private versioned GCS state bucket,
  minimal IAM bindings, and an internal-only Cloud Run v2 service mounting `GEMINI_API_KEY`
  via `secret_key_ref`.
- Slim non-root `Dockerfile` (`adk api_server --host 0.0.0.0 --port ${PORT} .`),
  `Makefile` (`lint`, `test`, `eval`, `tf-validate`), and Apache 2.0 `LICENSE`.
