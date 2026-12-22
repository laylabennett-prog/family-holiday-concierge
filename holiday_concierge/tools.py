"""Tools exposed to the Family Holiday Concierge ADK agent team (v1 + Stage 2 + Stage 3)."""

import uuid
from typing import Any, Optional

from google.adk.tools import ToolContext
from pydantic import ValidationError

from .data import FICTIONAL_ACTIVITIES, FICTIONAL_RESTAURANTS, FICTIONAL_WEATHER
from .memory.store import get_state_store
from .observability.tracing import start_span
from .schemas import (
    SUPPORTED_CITIES,
    SUPPORTED_DIETS,
    SUPPORTED_PACES,
    SUPPORTED_PRICE_TIERS,
    SUPPORTED_SEASONS,
    FamilyActivity,
    ItineraryPlanRequest,
    ItineraryPlanSuccess,
    PendingReservation,
    ReservationApprovalRequest,
    ReservationApprovalStaged,
    ReservationConfirmationRequest,
    ReservationConfirmationResult,
    Restaurant,
    RestaurantSearchRequest,
    RestaurantSearchSuccess,
    SeasonalWeather,
    ToolErrorResponse,
    TravellerDietaryProfile,
    TravellerProfileLookupRequest,
    TravellerProfileResponse,
    WeatherLookupRequest,
    WeatherLookupSuccess,
)


def reset_pending_reservations() -> None:
    """Clear stored mock reservation approvals (useful between isolated test runs)."""
    get_state_store().clear_reservation_approvals()


def _base_valid_options() -> dict[str, list[str]]:
    """Return the standard dictionary of allowed search values."""
    return {
        "destination": list(SUPPORTED_CITIES),
        "adult_diet": list(SUPPORTED_DIETS),
        "child_diet": list(SUPPORTED_DIETS),
        "price_tier": list(SUPPORTED_PRICE_TIERS),
        "season": list(SUPPORTED_SEASONS),
        "pace": list(SUPPORTED_PACES),
    }


def _validation_error_response(
    exc: ValidationError,
    destination: object = None,
    allowed_fields: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Convert a Pydantic ValidationError into a guided ToolErrorResponse dict."""
    failed_fields = {
        str(error["loc"][0]) for error in exc.errors() if error.get("loc")
    }
    all_options = _base_valid_options()
    valid_options = (
        {key: all_options[key] for key in allowed_fields if key in all_options}
        if allowed_fields
        else all_options
    )

    if "destination" in failed_fields:
        return ToolErrorResponse(
            error_code="UNSUPPORTED_CITY",
            message=(
                f"Sorry, '{destination}' is not a supported city in our demo directory."
            ),
            recovery_instructions=(
                "Let the user know which fictional cities are supported, or retry "
                "using one of the cities in valid_options['destination']."
            ),
            valid_options=valid_options,
        ).model_dump()

    if "user_id" in failed_fields:
        valid_options["user_id_examples"] = ["family-01", "traveller_02"]
        return ToolErrorResponse(
            error_code="INVALID_USER_ID",
            message=(
                "The user_id must be a pseudonymous identifier without email "
                "addresses or spaces (for example 'family-01')."
            ),
            recovery_instructions=(
                "Ask the user to pick a short pseudonymous ID containing only "
                "letters, numbers, hyphens, or underscores, then retry."
            ),
            valid_options=valid_options,
        ).model_dump()

    field_list = ", ".join(sorted(failed_fields)) or "input parameters"
    return ToolErrorResponse(
        error_code="INVALID_INPUT",
        message=f"Invalid value supplied for: {field_list}.",
        recovery_instructions=(
            "Check valid_options and retry with supported values and valid types."
        ),
        valid_options=valid_options,
    ).model_dump()


def _filter_restaurants(
    destination: str,
    adult_diet: str,
    child_diet: str,
    price_tier: str,
) -> tuple[list[Restaurant], list[Restaurant]]:
    """Return (all_city_venues, matching_venues) using strict dual-diet filtering."""
    city_venues = [
        venue for venue in FICTIONAL_RESTAURANTS if venue.city == destination
    ]
    matches: list[Restaurant] = []
    for venue in city_venues:
        if adult_diet != "any" and adult_diet not in venue.supported_diets:
            continue
        if child_diet != "any" and child_diet not in venue.supported_diets:
            continue
        if price_tier != "any" and venue.price_tier != price_tier:
            continue
        matches.append(venue)
    return city_venues, matches


def _find_weather(destination: str, season: str) -> Optional[SeasonalWeather]:
    """Look up a fictional seasonal weather record by city and season."""
    for record in FICTIONAL_WEATHER:
        if record.city == destination and record.season == season:
            return record
    return None


def _pick_activities_for_weather(
    destination: str,
    season: str,
    weather: SeasonalWeather,
) -> tuple[FamilyActivity, FamilyActivity]:
    """Select two fictional activities tailored to the destination and season."""
    city_activities = [
        activity
        for activity in FICTIONAL_ACTIVITIES
        if activity.city == destination and season in activity.ideal_seasons
    ]
    if weather.rain_chance == "high" or season == "winter":
        ordered = sorted(
            city_activities,
            key=lambda item: (0 if item.setting == "indoor" else 1, item.name),
        )
    else:
        ordered = sorted(
            city_activities,
            key=lambda item: (
                0 if item.setting in ("outdoor", "mixed") else 1,
                item.name,
            ),
        )
    return ordered[0], ordered[1]


def search_dual_diet_restaurants(
    destination: str,
    adult_diet: str,
    child_diet: str,
    price_tier: str = "any",
) -> dict[str, Any]:
    """Search fictional family restaurants that cater to both an adult and a child's diet.

    Validates all arguments strictly with Pydantic v2 before filtering the
    fictional restaurant directory. Both the adult's diet and the child's diet
    must be supported by the same venue (unless set to ``"any"``). If the city
    is unsupported, any parameter is invalid, or no restaurant matches, this
    tool returns a structured error dictionary with recovery instructions
    instead of raising an exception.

    Args:
        destination: City to search (case-insensitive). Supported values are
            ``"lisbon"``, ``"rome"``, and ``"edinburgh"``.
        adult_diet: Dietary preference for the adult (case-insensitive; hyphens
            or spaces such as ``"non-vegetarian"`` are accepted). Supported
            values are ``"vegetarian"``, ``"vegan"``, ``"non_vegetarian"``, and
            ``"any"``.
        child_diet: Dietary preference for the child (case-insensitive; hyphens
            or spaces such as ``"non-vegetarian"`` are accepted). Supported
            values are ``"vegetarian"``, ``"vegan"``, ``"non_vegetarian"``, and
            ``"any"``.
        price_tier: Optional price tier filter (case-insensitive). Supported
            values are ``"budget"``, ``"moderate"``, ``"upscale"``, and
            ``"any"``. Defaults to ``"any"``.

    Returns:
        dict[str, Any]: A JSON-serialisable dictionary representing either a
        successful search (``status == "ok"``) with matching fictional
        ``restaurants``, or a guided ``ToolErrorResponse`` dictionary
        (``status == "error"``) with ``error_code``, ``message``,
        ``recovery_instructions``, and ``valid_options``.
    """
    with start_span(
        "tool.search_dual_diet_restaurants",
        attributes={
            "destination": destination,
            "adult_diet": adult_diet,
            "child_diet": child_diet,
            "price_tier": price_tier,
        },
    ):
        try:
            request = RestaurantSearchRequest(
                destination=destination,
                adult_diet=adult_diet,
                child_diet=child_diet,
                price_tier=price_tier,
            )
        except ValidationError as exc:
            return _validation_error_response(
                exc,
                destination=destination,
                allowed_fields=["destination", "adult_diet", "child_diet", "price_tier"],
            )

        city_venues, matches = _filter_restaurants(
            destination=request.destination,
            adult_diet=request.adult_diet,
            child_diet=request.child_diet,
            price_tier=request.price_tier,
        )

        if not matches:
            available_tiers = sorted({venue.price_tier for venue in city_venues})
            available_diets = sorted(
                {diet for venue in city_venues for diet in venue.supported_diets}
            )
            valid_options = {
                "destination": list(SUPPORTED_CITIES),
                "adult_diet": list(SUPPORTED_DIETS),
                "child_diet": list(SUPPORTED_DIETS),
                "price_tier": list(SUPPORTED_PRICE_TIERS),
                "available_price_tiers_in_city": available_tiers,
                "available_diets_in_city": available_diets,
            }
            return ToolErrorResponse(
                error_code="NO_MATCHING_RESTAURANTS",
                message=(
                    f"No fictional restaurants in {request.destination.title()} matched "
                    f"adult_diet='{request.adult_diet}', child_diet='{request.child_diet}', "
                    f"and price_tier='{request.price_tier}'."
                ),
                recovery_instructions=(
                    "Try retrying with price_tier='any' or adjusting one of the diet "
                    "filters using available_price_tiers_in_city and "
                    "available_diets_in_city, then explain the options clearly to the user."
                ),
                valid_options=valid_options,
            ).model_dump()

        return RestaurantSearchSuccess(
            destination=request.destination,
            adult_diet=request.adult_diet,
            child_diet=request.child_diet,
            price_tier=request.price_tier,
            total_matches=len(matches),
            restaurants=matches,
        ).model_dump()


def lookup_synthetic_destination_weather(
    destination: str,
    season: str,
) -> dict[str, Any]:
    """Look up fictional seasonal weather and packing advice for a supported city.

    Validates ``destination`` and ``season`` strictly with Pydantic v2 and
    returns a synthetic seasonal forecast from our demo data, or a guided error
    dictionary if either value is unsupported.

    Args:
        destination: Holiday city (case-insensitive). Supported values are
            ``"lisbon"``, ``"rome"``, and ``"edinburgh"``.
        season: Travel season (case-insensitive). Supported values are
            ``"spring"``, ``"summer"``, ``"autumn"``, and ``"winter"``.

    Returns:
        dict[str, Any]: On success (``status == "ok"``), returns ``weather``
        containing ``city``, ``season``, ``avg_high_c``, ``avg_low_c``,
        ``rain_chance``, ``summary``, and ``packing_tip``. On invalid input
        (``status == "error"``), returns a ``ToolErrorResponse`` dictionary with
        ``recovery_instructions`` and ``valid_options``.
    """
    with start_span(
        "tool.lookup_synthetic_destination_weather",
        attributes={"destination": destination, "season": season},
    ):
        try:
            request = WeatherLookupRequest(destination=destination, season=season)
        except ValidationError as exc:
            return _validation_error_response(
                exc,
                destination=destination,
                allowed_fields=["destination", "season"],
            )

        weather = _find_weather(request.destination, request.season)
        if weather is None:
            return ToolErrorResponse(
                error_code="WEATHER_NOT_FOUND",
                message=(
                    f"No seasonal weather entry found for {request.destination.title()} "
                    f"in {request.season}."
                ),
                recovery_instructions=(
                    "Choose a city and season from valid_options and retry."
                ),
                valid_options={
                    "destination": list(SUPPORTED_CITIES),
                    "season": list(SUPPORTED_SEASONS),
                },
            ).model_dump()

        return WeatherLookupSuccess(weather=weather).model_dump()


def plan_family_day_itinerary(
    destination: str,
    season: str,
    adult_diet: str,
    child_diet: str,
    price_tier: str = "any",
    child_age: int = 8,
    days: int = 1,
) -> dict[str, Any]:
    """Build a fictional family itinerary matching weather, trip length, and dual-diet needs.

    Combines synthetic seasonal weather, two weather-appropriate fictional
    family activities (morning and afternoon), and dual-diet verified
    restaurants in the requested city.

    Args:
        destination: Holiday city (case-insensitive): ``"lisbon"``, ``"rome"``,
            or ``"edinburgh"``.
        season: Travel season (case-insensitive): ``"spring"``, ``"summer"``,
            ``"autumn"``, or ``"winter"``.
        adult_diet: Adult dietary preference: ``"vegetarian"``, ``"vegan"``,
            ``"non_vegetarian"``, or ``"any"``.
        child_diet: Child dietary preference: ``"vegetarian"``, ``"vegan"``,
            ``"non_vegetarian"``, or ``"any"``.
        price_tier: Optional restaurant price tier: ``"budget"``, ``"moderate"``,
            ``"upscale"``, or ``"any"``. Defaults to ``"any"``.
        child_age: Age of the child in years (integer from 1 to 17). Defaults
            to ``8``.
        days: Number of itinerary days (integer from 1 to 7). Defaults to ``1``.

    Returns:
        dict[str, Any]: On success (``status == "ok"``), returns ``weather``,
        ``morning_activity``, ``afternoon_activity``, and ``dining_options``.
        If inputs are invalid or no restaurants match, returns a structured
        ``ToolErrorResponse`` dictionary with ``recovery_instructions`` and
        ``valid_options``.
    """
    with start_span(
        "tool.plan_family_day_itinerary",
        attributes={
            "destination": destination,
            "season": season,
            "adult_diet": adult_diet,
            "child_diet": child_diet,
            "price_tier": price_tier,
            "child_age": child_age,
            "days": days,
        },
    ):
        try:
            request = ItineraryPlanRequest(
                destination=destination,
                season=season,
                adult_diet=adult_diet,
                child_diet=child_diet,
                price_tier=price_tier,
                child_age=child_age,
                days=days,
            )
        except ValidationError as exc:
            error_resp = _validation_error_response(
                exc,
                destination=destination,
                allowed_fields=[
                    "destination",
                    "season",
                    "adult_diet",
                    "child_diet",
                    "price_tier",
                ],
            )
            error_resp["valid_options"]["days"] = ["1", "2", "3", "4", "5", "6", "7"]
            return error_resp

        weather = _find_weather(request.destination, request.season)
        city_venues, dining_options = _filter_restaurants(
            destination=request.destination,
            adult_diet=request.adult_diet,
            child_diet=request.child_diet,
            price_tier=request.price_tier,
        )

        if weather is None or not dining_options:
            available_tiers = sorted({venue.price_tier for venue in city_venues})
            return ToolErrorResponse(
                error_code="NO_MATCHING_ITINERARY",
                message=(
                    f"Could not build a full day plan in {request.destination.title()} "
                    f"for {request.season} with price_tier='{request.price_tier}' and "
                    f"diets adult='{request.adult_diet}', child='{request.child_diet}'."
                ),
                recovery_instructions=(
                    "Retry with price_tier='any' or an available price tier from "
                    "valid_options['available_price_tiers_in_city']."
                ),
                valid_options={
                    "destination": list(SUPPORTED_CITIES),
                    "season": list(SUPPORTED_SEASONS),
                    "available_price_tiers_in_city": available_tiers,
                    "price_tier": list(SUPPORTED_PRICE_TIERS),
                },
            ).model_dump()

        morning_activity, afternoon_activity = _pick_activities_for_weather(
            destination=request.destination,
            season=request.season,
            weather=weather,
        )

        return ItineraryPlanSuccess(
            destination=request.destination,
            season=request.season,
            child_age=request.child_age,
            days=request.days,
            weather=weather,
            morning_activity=morning_activity,
            afternoon_activity=afternoon_activity,
            dining_options=dining_options,
        ).model_dump()


def request_restaurant_reservation_approval(
    destination: str,
    restaurant_name: str,
    party_size: int,
    requested_date: str,
    requested_time: str,
    adult_diet: str = "vegetarian",
    child_diet: str = "non_vegetarian",
    special_notes: str = "",
    tool_context: Optional[ToolContext] = None,
) -> dict[str, Any]:
    """Stage a mock restaurant booking in persistent SQLite storage and request human approval.

    This tool NEVER confirms a reservation on its own. It validates the booking
    details strictly with Pydantic v2, verifies that the fictional restaurant
    exists in ``destination`` and supports both requested diets, persists a
    pending reservation in ``ConciergeStateStore`` under a fresh ``approval_id``,
    and invokes ``tool_context.request_confirmation(...)`` when running inside
    an ADK tool context that supports confirmation.

    Args:
        destination: Holiday city (case-insensitive): ``"lisbon"``, ``"rome"``,
            or ``"edinburgh"``.
        restaurant_name: Name of a fictional restaurant in ``destination``.
        party_size: Total number of diners (integer from 1 to 12).
        requested_date: Desired reservation date (for example ``"2027-04-12"``).
        requested_time: Desired reservation time (for example ``"18:00"``).
        adult_diet: Adult dietary preference to check against the venue.
            Defaults to ``"vegetarian"``.
        child_diet: Child dietary preference to check against the venue.
            Defaults to ``"non_vegetarian"``.
        special_notes: Optional non-sensitive dining note (such as high chair
            needed). Never include payment card or passport details.
        tool_context: Optional ADK ``ToolContext`` injected automatically at
            runtime (not provided by the model).

    Returns:
        dict[str, Any]: On success, returns ``status == "pending_confirmation"``
        with ``approval_id``, ``confirmation_requested_via_adk``, ``message``,
        ``next_step``, and ``reservation``. On validation failure or dietary
        mismatch, returns a guided ``ToolErrorResponse`` dictionary.
    """
    with start_span(
        "tool.request_restaurant_reservation_approval",
        attributes={
            "destination": destination,
            "restaurant_name": restaurant_name,
            "party_size": party_size,
            "requested_date": requested_date,
            "requested_time": requested_time,
        },
    ):
        try:
            request = ReservationApprovalRequest(
                destination=destination,
                restaurant_name=restaurant_name,
                party_size=party_size,
                requested_date=requested_date,
                requested_time=requested_time,
                adult_diet=adult_diet,
                child_diet=child_diet,
                special_notes=special_notes,
            )
        except ValidationError as exc:
            return _validation_error_response(
                exc,
                destination=destination,
                allowed_fields=["destination", "adult_diet", "child_diet"],
            )

        city_venues, diet_matches = _filter_restaurants(
            destination=request.destination,
            adult_diet=request.adult_diet,
            child_diet=request.child_diet,
            price_tier="any",
        )

        matched_venue = next(
            (
                venue
                for venue in city_venues
                if venue.name.lower() == request.restaurant_name.lower()
            ),
            None,
        )
        if matched_venue is None:
            return ToolErrorResponse(
                error_code="UNKNOWN_RESTAURANT",
                message=(
                    f"'{request.restaurant_name}' was not found in our fictional "
                    f"{request.destination.title()} directory."
                ),
                recovery_instructions=(
                    "Pick one of the fictional restaurants in "
                    "valid_options['matching_restaurants'] and retry staging the booking."
                ),
                valid_options={
                    "destination": list(SUPPORTED_CITIES),
                    "matching_restaurants": [venue.name for venue in diet_matches],
                },
            ).model_dump()

        if matched_venue not in diet_matches:
            return ToolErrorResponse(
                error_code="DIET_MISMATCH",
                message=(
                    f"'{matched_venue.name}' in {request.destination.title()} does not "
                    f"support both adult_diet='{request.adult_diet}' and "
                    f"child_diet='{request.child_diet}'."
                ),
                recovery_instructions=(
                    "Offer one of the dual-diet venues in "
                    "valid_options['matching_restaurants'] instead."
                ),
                valid_options={
                    "matching_restaurants": [venue.name for venue in diet_matches],
                },
            ).model_dump()

        approval_id = f"RES-{uuid.uuid4().hex[:8].upper()}"
        reservation = PendingReservation(
            approval_id=approval_id,
            status="pending_confirmation",
            destination=request.destination,
            restaurant_name=matched_venue.name,
            party_size=request.party_size,
            requested_date=request.requested_date,
            requested_time=request.requested_time,
            adult_diet=request.adult_diet,
            child_diet=request.child_diet,
            special_notes=request.special_notes,
        )
        saved_reservation = get_state_store().save_reservation_approval(reservation)

        confirmation_requested = False
        if tool_context is not None and hasattr(tool_context, "request_confirmation"):
            try:
                if getattr(tool_context, "function_call_id", None):
                    tool_context.request_confirmation(
                        hint=(
                            f"Approve mock booking {approval_id} at {matched_venue.name} "
                            f"({request.destination.title()}) for {request.party_size} "
                            f"guests on {request.requested_date} at {request.requested_time}?"
                        ),
                        payload=saved_reservation.model_dump(),
                    )
                    confirmation_requested = True
            except ValueError:
                confirmation_requested = False

        return ReservationApprovalStaged(
            approval_id=approval_id,
            confirmation_requested_via_adk=confirmation_requested,
            message=(
                f"Staged mock booking {approval_id} at {matched_venue.name} "
                f"({request.destination.title()}) for {request.party_size} guests on "
                f"{request.requested_date} at {request.requested_time}. "
                "It is NOT confirmed yet and requires explicit human approval."
            ),
            next_step=(
                "Present the full summary and approval_id to the user, ask for an "
                "explicit yes/no decision, and only then call "
                "confirm_restaurant_reservation(approval_id=..., human_approved=...)."
            ),
            reservation=saved_reservation,
        ).model_dump()


def confirm_restaurant_reservation(
    approval_id: str,
    human_approved: bool,
) -> dict[str, Any]:
    """Confirm or cancel a persisted mock restaurant booking after explicit human input.

    Only confirms when ``human_approved`` is strictly ``True`` for an existing
    ``pending_confirmation`` booking stored in ``ConciergeStateStore``. Cancels
    cleanly when ``human_approved`` is ``False``, and rejects unknown or
    already-processed approval IDs so a booking cannot be replayed.

    Args:
        approval_id: The unique ID returned by
            ``request_restaurant_reservation_approval`` (for example
            ``"RES-1A2B3C4D"``).
        human_approved: Strict boolean reflecting the user's explicit decision.
            Pass ``True`` only after the human explicitly confirms; pass
            ``False`` to cancel the staged booking.

    Returns:
        dict[str, Any]: On success, returns ``status`` (``"confirmed"`` or
        ``"cancelled"``), ``approval_id``, ``message``, and the updated
        ``reservation``. If validation fails, the ``approval_id`` is unknown,
        or the approval was already processed (replay), returns a guided
        ``ToolErrorResponse`` dictionary.
    """
    with start_span(
        "tool.confirm_restaurant_reservation",
        attributes={"approval_id": approval_id, "human_approved": human_approved},
    ):
        try:
            request = ReservationConfirmationRequest(
                approval_id=approval_id,
                human_approved=human_approved,
            )
        except ValidationError as exc:
            return _validation_error_response(exc, allowed_fields=[])

        store = get_state_store()
        existing = store.get_reservation_approval(request.approval_id)
        if existing is None:
            return ToolErrorResponse(
                error_code="UNKNOWN_APPROVAL_ID",
                message=f"No staged reservation was found with approval_id '{request.approval_id}'.",
                recovery_instructions=(
                    "Stage a booking first with request_restaurant_reservation_approval "
                    "or verify the exact approval_id with the user."
                ),
                valid_options={"pending_approval_ids": store.list_pending_approval_ids()},
            ).model_dump()

        if existing.status != "pending_confirmation":
            return ToolErrorResponse(
                error_code="APPROVAL_ALREADY_PROCESSED",
                message=(
                    f"Approval ID '{request.approval_id}' has already been "
                    f"{existing.status} and cannot be replayed."
                ),
                recovery_instructions=(
                    "Inform the user that this approval ID was already finalised. "
                    "Start a new reservation request if they want a fresh booking."
                ),
                valid_options={"current_status": [existing.status]},
            ).model_dump()

        new_status = "confirmed" if request.human_approved else "cancelled"
        updated = store.update_reservation_status(request.approval_id, new_status)
        assert updated is not None

        if new_status == "confirmed":
            message = (
                f"Mock reservation {request.approval_id} at {updated.restaurant_name} "
                f"({updated.destination.title()}) for {updated.party_size} guests on "
                f"{updated.requested_date} at {updated.requested_time} is now confirmed."
            )
        else:
            message = (
                f"Mock reservation {request.approval_id} at {updated.restaurant_name} "
                "has been cancelled as requested."
            )

        return ReservationConfirmationResult(
            status=new_status,
            approval_id=request.approval_id,
            message=message,
            reservation=updated,
        ).model_dump()


def save_traveller_dietary_profile(
    user_id: str,
    adult_diet: str,
    child_diet: str,
    allergies: Optional[list[str]] = None,
    pace: str = "balanced",
    favourite_cuisines: Optional[list[str]] = None,
) -> dict[str, Any]:
    """Save a pseudonymous family dietary and travel-pace profile to SQLite.

    Stores reusable family preferences across sessions without storing personal
    contact details. Rejects email addresses or spaces in ``user_id`` with a
    guided error response.

    Args:
        user_id: Pseudonymous family identifier with no emails or spaces (for
            example ``"family-01"``).
        adult_diet: Adult dietary preference: ``"vegetarian"``, ``"vegan"``,
            ``"non_vegetarian"``, or ``"any"``.
        child_diet: Child dietary preference: ``"vegetarian"``, ``"vegan"``,
            ``"non_vegetarian"``, or ``"any"``.
        allergies: Optional list of allergies to note (for example
            ``["peanuts"]``). Defaults to an empty list.
        pace: Preferred family travel pace: ``"relaxed"``, ``"balanced"``, or
            ``"active"``. Defaults to ``"balanced"``.
        favourite_cuisines: Optional list of favourite cuisines (for example
            ``["italian", "portuguese"]``). Defaults to an empty list.

    Returns:
        dict[str, Any]: On success (``status == "ok"``), returns ``message`` and
        the persisted ``profile``. If ``user_id`` is an email/contains spaces or
        any preference is invalid, returns a guided ``ToolErrorResponse`` dict.
    """
    with start_span(
        "tool.save_traveller_dietary_profile",
        attributes={"user_id": user_id, "pace": pace},
    ):
        try:
            profile = TravellerDietaryProfile(
                user_id=user_id,
                adult_diet=adult_diet,
                child_diet=child_diet,
                allergies=[] if allergies is None else allergies,
                pace=pace,
                favourite_cuisines=(
                    [] if favourite_cuisines is None else favourite_cuisines
                ),
            )
        except ValidationError as exc:
            return _validation_error_response(
                exc,
                allowed_fields=["adult_diet", "child_diet", "pace"],
            )

        saved = get_state_store().save_traveller_profile(profile)
        return TravellerProfileResponse(
            message=f"Saved dietary profile for pseudonymous family ID '{saved.user_id}'.",
            profile=saved,
        ).model_dump()


def get_traveller_dietary_profile(
    user_id: str,
) -> dict[str, Any]:
    """Retrieve a saved pseudonymous family dietary profile from SQLite.

    Validates ``user_id`` strictly (rejecting emails or spaces) and returns the
    saved profile, or a guided ``PROFILE_NOT_FOUND`` error if none has been
    saved yet.

    Args:
        user_id: Pseudonymous family identifier without emails or spaces (for
            example ``"family-01"``).

    Returns:
        dict[str, Any]: On success (``status == "ok"``), returns ``message`` and
        the saved ``profile``. If ``user_id`` is invalid or no profile exists,
        returns a guided ``ToolErrorResponse`` dictionary (``INVALID_USER_ID``
        or ``PROFILE_NOT_FOUND``).
    """
    with start_span(
        "tool.get_traveller_dietary_profile",
        attributes={"user_id": user_id},
    ):
        try:
            request = TravellerProfileLookupRequest(user_id=user_id)
        except ValidationError as exc:
            return _validation_error_response(exc, allowed_fields=[])

        profile = get_state_store().get_traveller_profile(request.user_id)
        if profile is None:
            return ToolErrorResponse(
                error_code="PROFILE_NOT_FOUND",
                message=f"No saved dietary profile was found for '{request.user_id}'.",
                recovery_instructions=(
                    "Ask the user for their adult diet, child diet, allergies, travel "
                    "pace, and favourite cuisines, then call save_traveller_dietary_profile."
                ),
                valid_options={
                    "adult_diet": list(SUPPORTED_DIETS),
                    "child_diet": list(SUPPORTED_DIETS),
                    "pace": list(SUPPORTED_PACES),
                },
            ).model_dump()

        return TravellerProfileResponse(
            message=f"Loaded saved dietary profile for '{profile.user_id}'.",
            profile=profile,
        ).model_dump()
