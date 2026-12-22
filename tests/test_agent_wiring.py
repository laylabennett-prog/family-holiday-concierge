"""Offline unit tests verifying the Stage 2-5 ADK multi-agent hierarchy and App wiring."""

from pathlib import Path

from google.adk.agents import LlmAgent, ParallelAgent, SequentialAgent
from google.adk.apps.app import App
from google.adk.cli.utils.agent_loader import AgentLoader
from google.adk.runners import Runner
from google.adk.tools import FunctionTool

from holiday_concierge import root_agent
from holiday_concierge.agent import (
    app,
    booking_concierge_agent,
    build_runner,
    holiday_planning_workflow,
    itinerary_planner_agent,
    restaurant_scout_agent,
    trip_research_pipeline,
    weather_scout_agent,
)
from holiday_concierge.guardrails import (
    after_model_callback,
    after_tool_callback,
    before_model_callback,
    before_tool_callback,
)
from holiday_concierge.memory import after_agent_memory_callback
from holiday_concierge.routing import FAST_MODEL, PRO_MODEL
from holiday_concierge.tools import (
    confirm_restaurant_reservation,
    get_traveller_dietary_profile,
    lookup_synthetic_destination_weather,
    plan_family_day_itinerary,
    request_restaurant_reservation_approval,
    save_traveller_dietary_profile,
    search_dual_diet_restaurants,
)


def test_multi_agent_hierarchy_and_callbacks() -> None:
    assert isinstance(root_agent, LlmAgent)
    assert isinstance(holiday_planning_workflow, SequentialAgent)
    assert isinstance(trip_research_pipeline, ParallelAgent)
    assert isinstance(booking_concierge_agent, LlmAgent)

    assert root_agent.sub_agents == [holiday_planning_workflow, booking_concierge_agent]
    assert holiday_planning_workflow.sub_agents == [trip_research_pipeline, itinerary_planner_agent]
    assert trip_research_pipeline.sub_agents == [weather_scout_agent, restaurant_scout_agent]

    assert root_agent.model == PRO_MODEL
    assert itinerary_planner_agent.model == PRO_MODEL
    assert weather_scout_agent.model == FAST_MODEL
    assert restaurant_scout_agent.model == FAST_MODEL
    assert booking_concierge_agent.model == FAST_MODEL

    assert root_agent.after_agent_callback is after_agent_memory_callback
    for agent in (
        root_agent,
        weather_scout_agent,
        restaurant_scout_agent,
        itinerary_planner_agent,
        booking_concierge_agent,
    ):
        assert agent.before_model_callback is before_model_callback
        assert agent.after_model_callback is after_model_callback
        assert agent.before_tool_callback is before_tool_callback
        assert agent.after_tool_callback is after_tool_callback


def test_app_runner_agent_loader_and_tool_declarations(
    tmp_path: Path,
    monkeypatch,
) -> None:
    monkeypatch.setenv("USE_SECRET_MANAGER", "false")
    assert isinstance(app, App)
    assert app.root_agent is root_agent
    assert app.events_compaction_config is not None

    runner = build_runner(db_path=str(tmp_path / "adk_sessions.db"))
    assert isinstance(runner, Runner)

    repo_root = Path(__file__).resolve().parent.parent
    loaded = AgentLoader(str(repo_root)).load_agent("holiday_concierge")
    assert loaded is not None

    for tool_fn in (
        search_dual_diet_restaurants,
        lookup_synthetic_destination_weather,
        plan_family_day_itinerary,
        request_restaurant_reservation_approval,
        confirm_restaurant_reservation,
        save_traveller_dietary_profile,
        get_traveller_dietary_profile,
    ):
        decl = FunctionTool(tool_fn)._get_declaration()
        assert decl is not None
        assert decl.name == tool_fn.__name__
