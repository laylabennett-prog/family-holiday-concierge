# Family Holiday Concierge (Stage 2 / v2)

A small, friendly Google ADK multi-agent demo that helps families plan days out and dual-diet meals (for example, a vegetarian adult and a non-vegetarian child) with guardrails and Human-in-the-Loop (HITL) booking approval.

All restaurants, dishes, weather forecasts, and activities are **100% fictional demo data** across three cities: **Lisbon**, **Rome**, and **Edinburgh**.

## Agent Team Architecture

```mermaid
flowchart TD
    root["root_agent (Coordinator - Pro)"]
    workflow["holiday_planning_workflow (SequentialAgent)"]
    research["trip_research_pipeline (ParallelAgent)"]
    weather["weather_scout_agent (Flash)"]
    dining["restaurant_scout_agent (Flash)"]
    planner["itinerary_planner_agent (Pro)"]
    booking["booking_concierge_agent (Flash + HITL)"]

    root --> workflow
    root --> booking
    workflow --> research
    research --> weather
    research --> dining
    research --> planner
```

## Stage 2 Highlights

- **Strategic model routing (`holiday_concierge/routing.py`):** `select_model_for_task()` routes quick lookups (`weather_lookup`, `restaurant_search`, `booking_stage`) to `gemini-3.5-flash` and complex reasoning (`coordinator`, `itinerary_planning`, or any request with 4+ constraints) to `gemini-3.1-pro-preview`.
- **Two-step HITL booking flow:** `request_restaurant_reservation_approval` stages a mock reservation in memory (`status: "pending_confirmation"`) with a unique `approval_id` and calls `tool_context.request_confirmation(...)` when available. `confirm_restaurant_reservation` only confirms when `human_approved=True`, supports clean cancellation (`False`), and blocks unknown or replayed IDs.
- **Guardrails & Policy Plugin (`holiday_concierge/guardrails.py`):** Attaches ADK `before_model_callback`, `after_model_callback`, and `before_tool_callback` (plus a `BasePlugin` wrapper, `ConciergePolicyPlugin`) to block prompt-injection, approval-bypass attempts, and payment card or passport requests.

## Project Layout

- `holiday_concierge/data.py` — Fictional restaurants, seasonal weather, and family activities for Lisbon, Rome, and Edinburgh (including one meat-only venue in Lisbon).
- `holiday_concierge/schemas.py` — Strict Pydantic v2 models (`extra="forbid"`) and guided `ToolErrorResponse`.
- `holiday_concierge/tools.py` — Five validated tools (`search_dual_diet_restaurants`, `lookup_synthetic_destination_weather`, `plan_family_day_itinerary`, `request_restaurant_reservation_approval`, `confirm_restaurant_reservation`).
- `holiday_concierge/routing.py` — Strategic Flash vs Pro model selector.
- `holiday_concierge/guardrails.py` — ADK input/tool/output guardrails and `ConciergePolicyPlugin`.
- `holiday_concierge/agent.py` — Multi-agent hierarchy exporting `root_agent`.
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
