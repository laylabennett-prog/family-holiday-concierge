"""Tools exposed to the Family Holiday Concierge ADK agent."""

from typing import Any

from pydantic import ValidationError

from .data import FICTIONAL_RESTAURANTS
from .schemas import (
    SUPPORTED_CITIES,
    SUPPORTED_DIETS,
    SUPPORTED_PRICE_TIERS,
    RestaurantSearchRequest,
    RestaurantSearchSuccess,
    ToolErrorResponse,
)


def _base_valid_options() -> dict[str, list[str]]:
    """Return the standard dictionary of allowed search values."""
    return {
        "destination": list(SUPPORTED_CITIES),
        "adult_diet": list(SUPPORTED_DIETS),
        "child_diet": list(SUPPORTED_DIETS),
        "price_tier": list(SUPPORTED_PRICE_TIERS),
    }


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
        successful search or a guided error:

        - On success (``status == "ok"``):
            - ``status`` (str): Always ``"ok"``.
            - ``destination`` (str): Normalised city name.
            - ``adult_diet`` (str): Normalised adult dietary filter.
            - ``child_diet`` (str): Normalised child dietary filter.
            - ``price_tier`` (str): Normalised price tier filter.
            - ``total_matches`` (int): Number of matching fictional venues.
            - ``restaurants`` (list[dict]): Matching venues, each containing
              ``name``, ``city``, ``neighbourhood``, ``price_tier``,
              ``supported_diets``, ``vegetarian_dishes``, ``vegan_dishes``,
              ``non_vegetarian_dishes``, and ``kid_friendly_notes``.

        - On guided error (``status == "error"``):
            - ``status`` (str): Always ``"error"``.
            - ``error_code`` (str): ``"UNSUPPORTED_CITY"``,
              ``"INVALID_INPUT"``, or ``"NO_MATCHING_RESTAURANTS"``.
            - ``message`` (str): Plain-English explanation of the issue.
            - ``recovery_instructions`` (str): Clear guidance on how to retry
              or explain available options to the user.
            - ``valid_options`` (dict[str, list[str]]): Allowed values for each
              parameter (and, when relevant, options available in that city).
    """
    try:
        request = RestaurantSearchRequest(
            destination=destination,
            adult_diet=adult_diet,
            child_diet=child_diet,
            price_tier=price_tier,
        )
    except ValidationError as exc:
        failed_fields = {
            str(error["loc"][0]) for error in exc.errors() if error.get("loc")
        }

        if "destination" in failed_fields:
            error_response = ToolErrorResponse(
                error_code="UNSUPPORTED_CITY",
                message=(
                    f"Sorry, '{destination}' is not a supported city in our v1 directory."
                ),
                recovery_instructions=(
                    "Let the user know which fictional cities are supported in v1, "
                    "or retry the search using one of the cities in "
                    "valid_options['destination']."
                ),
                valid_options=_base_valid_options(),
            )
            return error_response.model_dump()

        field_list = ", ".join(sorted(failed_fields)) or "search parameters"
        error_response = ToolErrorResponse(
            error_code="INVALID_INPUT",
            message=f"Invalid value supplied for: {field_list}.",
            recovery_instructions=(
                "Check valid_options and retry the search with supported values "
                "for destination, adult_diet, child_diet, and price_tier."
            ),
            valid_options=_base_valid_options(),
        )
        return error_response.model_dump()

    city_venues = [
        venue for venue in FICTIONAL_RESTAURANTS if venue.city == request.destination
    ]

    matches = []
    for venue in city_venues:
        if request.adult_diet != "any" and request.adult_diet not in venue.supported_diets:
            continue
        if request.child_diet != "any" and request.child_diet not in venue.supported_diets:
            continue
        if request.price_tier != "any" and venue.price_tier != request.price_tier:
            continue
        matches.append(venue)

    if not matches:
        available_tiers = sorted({venue.price_tier for venue in city_venues})
        available_diets = sorted(
            {diet for venue in city_venues for diet in venue.supported_diets}
        )
        valid_options = _base_valid_options()
        valid_options["available_price_tiers_in_city"] = available_tiers
        valid_options["available_diets_in_city"] = available_diets

        error_response = ToolErrorResponse(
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
        )
        return error_response.model_dump()

    success_response = RestaurantSearchSuccess(
        destination=request.destination,
        adult_diet=request.adult_diet,
        child_diet=request.child_diet,
        price_tier=request.price_tier,
        total_matches=len(matches),
        restaurants=matches,
    )
    return success_response.model_dump()
