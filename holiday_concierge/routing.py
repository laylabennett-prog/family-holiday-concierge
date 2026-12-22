"""Strategic model routing for Family Holiday Concierge (Stage 2).

Routes quick, focused tool lookups to the fast Gemini Flash tier and escalates
complex reasoning, orchestration, itinerary planning, or heavily constrained
searches (4+ constraints) to the verified Gemini Pro model.
"""

FAST_MODEL: str = "gemini-3.5-flash"
PRO_MODEL: str = "gemini-3.1-pro-preview"

CONSTRAINT_ESCALATION_THRESHOLD: int = 4

FAST_TASK_TYPES: frozenset[str] = frozenset(
    {
        "weather",
        "weather_lookup",
        "restaurant_search",
        "restaurant_lookup",
        "booking_stage",
        "booking_concierge",
    }
)

COMPLEX_TASK_TYPES: frozenset[str] = frozenset(
    {
        "coordinator",
        "itinerary",
        "itinerary_planning",
        "multi_step_reasoning",
    }
)


def select_model_for_task(task_type: str, constraint_count: int = 0) -> str:
    """Choose between the fast Flash model and the verified Pro model for a task.

    Routing policy:
        - Any request with 4 or more constraints escalates to ``PRO_MODEL``.
        - Complex reasoning tasks (``coordinator``, ``itinerary_planning``,
          ``multi_step_reasoning``) always use ``PRO_MODEL``.
        - Fast, focused lookups (``weather_lookup``, ``restaurant_search``,
          ``booking_stage``) use ``FAST_MODEL`` when under 4 constraints.

    Args:
        task_type: Logical task name (case-insensitive; hyphens or spaces are
            normalised to underscores).
        constraint_count: Number of active user constraints (for example city,
            season, adult diet, child diet, price tier, child age). Defaults to
            ``0``.

    Returns:
        str: Verified Gemini model ID (``gemini-3.5-flash`` or
        ``gemini-3.1-pro-preview``).
    """
    normalised = task_type.strip().lower().replace("-", "_").replace(" ", "_")

    if constraint_count >= CONSTRAINT_ESCALATION_THRESHOLD:
        return PRO_MODEL

    if normalised in COMPLEX_TASK_TYPES or any(
        keyword in normalised for keyword in ("coordinator", "itinerary", "reason")
    ):
        return PRO_MODEL

    if normalised in FAST_TASK_TYPES or any(
        keyword in normalised for keyword in ("weather", "restaurant", "booking")
    ):
        return FAST_MODEL

    return FAST_MODEL
