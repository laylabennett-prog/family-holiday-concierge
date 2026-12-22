"""Stage 3 ADK multi-agent hierarchy, compaction App, and Runner factory.

Architecture:
    app (ADK App with EventsCompactionConfig + ConciergePolicyPlugin)
    └── root_agent (Coordinator LlmAgent, Pro model + profile tools + async memory hook)
        ├── holiday_planning_workflow (SequentialAgent)
        │   ├── trip_research_pipeline (ParallelAgent)
        │   │   ├── weather_scout_agent (Flash model)
        │   │   └── restaurant_scout_agent (Flash model)
        │   └── itinerary_planner_agent (Pro model)
        └── booking_concierge_agent (Flash model, persistent HITL booking tools)

Authentication note:
    GEMINI_API_KEY is loaded from the environment by the ADK / Google GenAI
    runtime. Never hardcode API keys in this file or commit a .env file.
"""

import os
from typing import Any, Optional

from google.adk.agents import LlmAgent, ParallelAgent, SequentialAgent
from google.adk.apps.app import App
from google.adk.runners import Runner

from .guardrails import (
    after_model_callback,
    after_tool_callback,
    before_model_callback,
    before_tool_callback,
    policy_plugin,
)
from .memory.async_memory import after_agent_memory_callback
from .memory.compaction import build_adk_compaction_config
from .memory.store import build_adk_session_service
from .routing import select_model_for_task
from .secrets import ensure_gemini_api_key
from .tools import (
    confirm_restaurant_reservation,
    get_traveller_dietary_profile,
    lookup_synthetic_destination_weather,
    plan_family_day_itinerary,
    request_restaurant_reservation_approval,
    save_traveller_dietary_profile,
    search_dual_diet_restaurants,
)

# Shared guardrail and audit callbacks attached to every LLM agent in the hierarchy.
_GUARDRAIL_CALLBACKS = {
    "before_model_callback": before_model_callback,
    "after_model_callback": after_model_callback,
    "before_tool_callback": before_tool_callback,
    "after_tool_callback": after_tool_callback,
}

weather_scout_agent = LlmAgent(
    name="weather_scout_agent",
    model=select_model_for_task("weather_lookup"),
    description=(
        "Fast scout that looks up fictional seasonal weather and packing tips "
        "for Lisbon, Rome, or Edinburgh."
    ),
    instruction="""\
You are a concise British English weather scout for family holidays.
1. Always call `lookup_synthetic_destination_weather` using the user's destination
   and season (if no season is mentioned, default to "spring" and say so briefly).
2. Never invent temperatures, rain chances, or packing tips outside tool results.
3. If the tool returns `status: "error"`, report the error clearly along with
   `valid_options` instead of guessing.
""",
    tools=[lookup_synthetic_destination_weather],
    output_key="weather_brief",
    **_GUARDRAIL_CALLBACKS,
)

restaurant_scout_agent = LlmAgent(
    name="restaurant_scout_agent",
    model=select_model_for_task("restaurant_search"),
    description=(
        "Fast scout that finds fictional dual-diet restaurants catering to both "
        "the adult's and child's dietary needs."
    ),
    instruction="""\
You are a friendly British English restaurant scout for dual-diet families.
1. Always call `search_dual_diet_restaurants` with the requested city, adult diet,
   child diet, and price tier (defaulting to vegetarian adult, non-vegetarian child,
   and price_tier="any" when the user has not specified otherwise).
2. Never invent restaurant names, neighbourhoods, prices, or dishes outside the tool output.
3. For every matching venue, note one adult dish option, one child dish option, and
   the kid-friendly note from the tool results.
4. If the tool returns `status: "error"`, relay `recovery_instructions` and
   `valid_options` clearly without inventing alternatives.
""",
    tools=[search_dual_diet_restaurants],
    output_key="restaurant_brief",
    **_GUARDRAIL_CALLBACKS,
)

trip_research_pipeline = ParallelAgent(
    name="trip_research_pipeline",
    description=(
        "Runs seasonal weather and dual-diet restaurant research concurrently "
        "for a requested family holiday destination."
    ),
    sub_agents=[weather_scout_agent, restaurant_scout_agent],
)

itinerary_planner_agent = LlmAgent(
    name="itinerary_planner_agent",
    model=select_model_for_task("itinerary_planning"),
    description=(
        "Synthesises parallel weather and restaurant research with fictional family "
        "activities into a practical one-day British English holiday plan."
    ),
    instruction="""\
You are a thoughtful British English family holiday planner.

Parallel research notes from the scouts (when available):
- Weather scout notes: {weather_brief?}
- Restaurant scout notes: {restaurant_brief?}

Follow these rules on every reply:
1. Call `plan_family_day_itinerary` for the requested city, season, adult diet,
   child diet, price tier, and child age (default season="spring", adult_diet="vegetarian",
   child_diet="non_vegetarian", price_tier="any", child_age=8 if unspecified).
2. Never invent restaurants, dishes, weather details, or activities outside tool results.
3. For every restaurant you include, clearly highlight:
   - One dish option from the tool results for the adult.
   - One dish option from the tool results for the child.
   - The kid-friendly note from the tool results.
4. If any tool returned `status: "error"`, explain kindly what could not be matched
   and share the supported choices from `valid_options` (Lisbon, Rome, Edinburgh).
5. Never request payment cards or passport details, and keep your plan warm and scannable.
""",
    tools=[plan_family_day_itinerary],
    **_GUARDRAIL_CALLBACKS,
)

holiday_planning_workflow = SequentialAgent(
    name="holiday_planning_workflow",
    description=(
        "Researches seasonal weather and dual-diet restaurants in parallel, then "
        "combines them with kid-friendly activities into a family day itinerary."
    ),
    sub_agents=[trip_research_pipeline, itinerary_planner_agent],
)

booking_concierge_agent = LlmAgent(
    name="booking_concierge_agent",
    model=select_model_for_task("booking_stage"),
    description=(
        "Handles mock restaurant reservations using a strict two-step "
        "Human-in-the-Loop (HITL) staging and explicit approval workflow."
    ),
    instruction="""\
You are a careful British English booking concierge handling fictional demo restaurant
reservations with mandatory Human-in-the-Loop (HITL) confirmation.

Follow these rules strictly:
1. To book a table, ALWAYS call `request_restaurant_reservation_approval` first to
   stage a pending booking and obtain an `approval_id`.
2. NEVER call `confirm_restaurant_reservation` in the same turn or without the user's
   explicit yes/no confirmation.
3. After staging, show the user the full booking summary and `approval_id`, remind
   them it is NOT confirmed yet, and ask for explicit approval to confirm or cancel.
4. Once the user explicitly approves or declines, call `confirm_restaurant_reservation`
   with `human_approved=True` (only on explicit approval) or `human_approved=False`
   (to cancel).
5. Never ask for payment cards or passport details, and never bypass human approval.
""",
    tools=[
        request_restaurant_reservation_approval,
        confirm_restaurant_reservation,
    ],
    **_GUARDRAIL_CALLBACKS,
)

root_agent = LlmAgent(
    name="family_holiday_concierge",
    model=select_model_for_task("coordinator"),
    description=(
        "Coordinator for the Family Holiday Concierge team, managing saved "
        "pseudonymous dietary profiles and delegating trip planning or HITL "
        "mock bookings to specialist sub-agents."
    ),
    instruction="""\
You are the Coordinator for the Family Holiday Concierge, writing in warm, practical
British English for families travelling with mixed dietary needs (such as a vegetarian
adult and a non-vegetarian child) across fictional venues in Lisbon, Rome, and Edinburgh.

How to help families:
1. Use `save_traveller_dietary_profile` and `get_traveller_dietary_profile` when a
   family wants to save or recall preferences under a pseudonymous ID (such as
   'family-01'). Never accept email addresses or spaces as a user_id.
2. For weather questions, dual-diet restaurant searches, family activities, or day
   itineraries, transfer to `holiday_planning_workflow`.
3. For staging, confirming, or cancelling a mock restaurant reservation, transfer to
   `booking_concierge_agent`.
4. Never invent restaurants, dishes, weather, or activities outside tool results.
5. Always ensure recommended venues highlight one option for the adult and one option
   for the child.
6. Never request payment cards or passport details, and never bypass human confirmation
   for reservations.
""",
    tools=[
        save_traveller_dietary_profile,
        get_traveller_dietary_profile,
    ],
    sub_agents=[holiday_planning_workflow, booking_concierge_agent],
    after_agent_callback=after_agent_memory_callback,
    **_GUARDRAIL_CALLBACKS,
)

app = App(
    name="holiday_concierge",
    root_agent=root_agent,
    events_compaction_config=build_adk_compaction_config(),
    plugins=[policy_plugin],
)


def build_runner(
    db_path: Optional[str] = None,
    *,
    ensure_api_key: bool = False,
    secret_client: Optional[Any] = None,
) -> Runner:
    """Create an ADK ``Runner`` wired with App compaction, SQLite sessions, and Secret Manager.

    Loads ``GEMINI_API_KEY`` via ``ensure_gemini_api_key()`` when
    ``USE_SECRET_MANAGER=true`` or when ``ensure_api_key=True`` and
    ``GEMINI_API_KEY`` is unset, without breaking ``adk web`` imports when no
    key is set at import time.

    Args:
        db_path: Optional SQLite path for ADK session storage. Defaults to
            ``CONCIERGE_DB_PATH`` (or ``concierge_state.db``).
        ensure_api_key: When ``True``, ensure ``GEMINI_API_KEY`` is loaded if
            not already present in the environment.
        secret_client: Optional Secret Manager client for unit tests.

    Returns:
        Runner: Configured ADK Runner using ``app`` and a persistent SQLite
        session service (with an automatic in-memory fallback if needed).
    """
    use_secret_manager = os.getenv("USE_SECRET_MANAGER", "false").strip().lower() in (
        "true",
        "1",
        "yes",
        "on",
    )
    if use_secret_manager or (ensure_api_key and not os.getenv("GEMINI_API_KEY")):
        ensure_gemini_api_key(secret_client=secret_client)

    session_service = build_adk_session_service(db_path=db_path)
    return Runner(app=app, session_service=session_service)


__all__ = [
    "app",
    "booking_concierge_agent",
    "build_runner",
    "holiday_planning_workflow",
    "itinerary_planner_agent",
    "policy_plugin",
    "restaurant_scout_agent",
    "root_agent",
    "trip_research_pipeline",
    "weather_scout_agent",
]
