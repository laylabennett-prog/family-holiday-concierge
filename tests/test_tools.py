"""Offline unit tests for all validated Family Holiday Concierge tools."""

from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from holiday_concierge.schemas import (
    ItineraryPlanRequest,
    RestaurantSearchRequest,
    ToolErrorResponse,
    TravellerDietaryProfile,
)
from holiday_concierge.tools import (
    confirm_restaurant_reservation,
    get_traveller_dietary_profile,
    lookup_synthetic_destination_weather,
    plan_family_day_itinerary,
    request_restaurant_reservation_approval,
    save_traveller_dietary_profile,
    search_dual_diet_restaurants,
)


def test_lisbon_dual_diet_excludes_meat_only() -> None:
    result = search_dual_diet_restaurants("Lisbon", "vegetarian", "non-vegetarian")
    assert result["status"] == "ok"
    names = [venue["name"] for venue in result["restaurants"]]
    assert names == ["Tilework Bistro", "Tramline Terraces"]
    assert "The Brass Spit Grillhouse" not in names


def test_rome_and_edinburgh_filtering() -> None:
    rome = search_dual_diet_restaurants("Rome", "vegetarian", "non-vegetarian", "upscale")
    assert [v["name"] for v in rome["restaurants"]] == ["Velvet Arch Dining Room"]

    edinburgh = search_dual_diet_restaurants("Edinburgh", "vegan", "non-vegetarian")
    assert [v["name"] for v in edinburgh["restaurants"]] == ["Thistle & Steam Kitchen"]


def test_unsupported_city_and_no_match_guided_errors() -> None:
    atlantis = search_dual_diet_restaurants("atlantis", "vegetarian", "non-vegetarian")
    assert atlantis["status"] == "error"
    assert atlantis["error_code"] == "UNSUPPORTED_CITY"
    assert atlantis["valid_options"]["destination"] == ["lisbon", "rome", "edinburgh"]

    no_match = search_dual_diet_restaurants("Lisbon", "vegetarian", "non-vegetarian", "upscale")
    assert no_match["status"] == "error"
    assert no_match["error_code"] == "NO_MATCHING_RESTAURANTS"
    assert "available_price_tiers_in_city" in no_match["valid_options"]


def test_weather_and_winter_indoor_itinerary_plus_invalid_days() -> None:
    weather = lookup_synthetic_destination_weather("Lisbon", "spring")
    assert weather["status"] == "ok"
    assert weather["weather"]["city"] == "lisbon"

    bad_weather = lookup_synthetic_destination_weather("atlantis", "spring")
    assert bad_weather["error_code"] == "UNSUPPORTED_CITY"

    itinerary = plan_family_day_itinerary(
        "Edinburgh",
        "winter",
        "vegetarian",
        "non-vegetarian",
        child_age=7,
        days=2,
    )
    assert itinerary["status"] == "ok"
    assert itinerary["days"] == 2
    assert itinerary["morning_activity"]["setting"] == "indoor"
    assert itinerary["afternoon_activity"]["setting"] == "indoor"

    invalid_days = plan_family_day_itinerary(
        "Lisbon",
        "spring",
        "vegetarian",
        "non-vegetarian",
        days=0,
    )
    assert invalid_days["status"] == "error"
    assert invalid_days["error_code"] == "INVALID_INPUT"
    assert invalid_days["recovery_instructions"]


def test_hitl_booking_stage_confirm_cancel_and_replay(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CONCIERGE_DB_PATH", str(tmp_path / "hitl.db"))

    confirmation_calls: list[dict[str, object]] = []
    mock_ctx = SimpleNamespace(
        function_call_id="fc-hitl-1",
        request_confirmation=lambda **kwargs: confirmation_calls.append(kwargs),
    )

    staged = request_restaurant_reservation_approval(
        destination="Lisbon",
        restaurant_name="Tilework Bistro",
        party_size=2,
        requested_date="2027-04-12",
        requested_time="18:00",
        adult_diet="vegetarian",
        child_diet="non-vegetarian",
        tool_context=mock_ctx,
    )
    assert staged["status"] == "pending_confirmation"
    assert staged["confirmation_requested_via_adk"] is True
    assert len(confirmation_calls) == 1

    approval_id = staged["approval_id"]
    confirmed = confirm_restaurant_reservation(approval_id, True)
    assert confirmed["status"] == "confirmed"

    replayed = confirm_restaurant_reservation(approval_id, True)
    assert replayed["status"] == "error"
    assert replayed["error_code"] == "APPROVAL_ALREADY_PROCESSED"

    staged_cancel = request_restaurant_reservation_approval(
        destination="Rome",
        restaurant_name="Piazza Pebble Trattoria",
        party_size=3,
        requested_date="2027-05-03",
        requested_time="18:30",
    )
    cancelled = confirm_restaurant_reservation(staged_cancel["approval_id"], False)
    assert cancelled["status"] == "cancelled"

    unknown = confirm_restaurant_reservation("RES-NOTFOUND", True)
    assert unknown["error_code"] == "UNKNOWN_APPROVAL_ID"

    meat_reject = request_restaurant_reservation_approval(
        destination="Lisbon",
        restaurant_name="The Brass Spit Grillhouse",
        party_size=2,
        requested_date="2027-04-12",
        requested_time="18:00",
        adult_diet="vegetarian",
        child_diet="non-vegetarian",
    )
    assert meat_reject["error_code"] == "DIET_MISMATCH"


def test_traveller_profile_tools_and_strict_extra_forbid(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CONCIERGE_DB_PATH", str(tmp_path / "profiles.db"))

    saved = save_traveller_dietary_profile(
        user_id="family-01",
        adult_diet="vegetarian",
        child_diet="non-vegetarian",
        allergies=["peanuts"],
        pace="relaxed",
        favourite_cuisines=["italian"],
    )
    assert saved["status"] == "ok"

    loaded = get_traveller_dietary_profile("family-01")
    assert loaded["status"] == "ok"
    assert loaded["profile"]["pace"] == "relaxed"

    missing = get_traveller_dietary_profile("family-99")
    assert missing["error_code"] == "PROFILE_NOT_FOUND"

    email_err = save_traveller_dietary_profile("parent@example.com", "vegetarian", "non-vegetarian")
    assert email_err["error_code"] == "INVALID_USER_ID"

    space_err = get_traveller_dietary_profile("family 01")
    assert space_err["error_code"] == "INVALID_USER_ID"

    with pytest.raises(ValidationError):
        RestaurantSearchRequest(
            destination="lisbon",
            adult_diet="vegetarian",
            child_diet="non_vegetarian",
            unexpected="boom",
        )
    with pytest.raises(ValidationError):
        ItineraryPlanRequest(
            destination="lisbon",
            season="spring",
            adult_diet="vegetarian",
            child_diet="non_vegetarian",
            unexpected="boom",
        )
    with pytest.raises(ValidationError):
        TravellerDietaryProfile(
            user_id="family-01",
            adult_diet="vegetarian",
            child_diet="non_vegetarian",
            unexpected="boom",
        )
    with pytest.raises(ValidationError):
        ToolErrorResponse(
            error_code="E",
            message="m",
            recovery_instructions="r",
            valid_options={},
            unexpected="boom",
        )
