"""Strict Pydantic v2 data models for the Family Holiday Concierge (v1 + Stage 2).

Every model uses ``extra="forbid"`` and ``strict=True`` so unexpected fields or
wrong types are rejected cleanly and converted into guided error responses.
"""

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

SupportedCity = Literal["lisbon", "rome", "edinburgh"]
DietPreference = Literal["vegetarian", "vegan", "non_vegetarian", "any"]
RestaurantDiet = Literal["vegetarian", "vegan", "non_vegetarian"]
PriceTier = Literal["budget", "moderate", "upscale", "any"]
RestaurantPriceTier = Literal["budget", "moderate", "upscale"]
Season = Literal["spring", "summer", "autumn", "winter"]
RainChance = Literal["low", "moderate", "high"]
ActivitySetting = Literal["indoor", "outdoor", "mixed"]
ReservationStatus = Literal["pending_confirmation", "confirmed", "cancelled"]
TravelPace = Literal["relaxed", "balanced", "active"]

SUPPORTED_CITIES: tuple[str, ...] = ("lisbon", "rome", "edinburgh")
SUPPORTED_DIETS: tuple[str, ...] = ("vegetarian", "vegan", "non_vegetarian", "any")
SUPPORTED_PRICE_TIERS: tuple[str, ...] = ("budget", "moderate", "upscale", "any")
SUPPORTED_SEASONS: tuple[str, ...] = ("spring", "summer", "autumn", "winter")
SUPPORTED_PACES: tuple[str, ...] = ("relaxed", "balanced", "active")

_PSEUDONYMOUS_USER_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{1,39}$")


def _normalise_simple_text(value: object) -> object:
    """Trim whitespace and lowercase string inputs while keeping strict type checks."""
    if isinstance(value, str):
        return value.strip().lower()
    return value


def _normalise_diet_text(value: object) -> object:
    """Accept natural spacing or hyphens such as 'non-vegetarian'."""
    if isinstance(value, str):
        return value.strip().lower().replace("-", "_").replace(" ", "_")
    return value


def _strip_only(value: object) -> object:
    """Trim outer whitespace while preserving original casing."""
    if isinstance(value, str):
        return value.strip()
    return value


# --- v1 Restaurant Search Models ---


class RestaurantSearchRequest(BaseModel):
    """Validated inputs for searching dual-diet family restaurants."""

    model_config = ConfigDict(extra="forbid", strict=True)

    destination: SupportedCity = Field(
        ...,
        description="Holiday city to search: lisbon, rome, or edinburgh.",
    )
    adult_diet: DietPreference = Field(
        ...,
        description="Adult dietary preference: vegetarian, vegan, non_vegetarian, or any.",
    )
    child_diet: DietPreference = Field(
        ...,
        description="Child dietary preference: vegetarian, vegan, non_vegetarian, or any.",
    )
    price_tier: PriceTier = Field(
        default="any",
        description="Preferred price tier: budget, moderate, upscale, or any.",
    )

    @field_validator("destination", "price_tier", mode="before")
    @classmethod
    def _clean_text(cls, value: object) -> object:
        return _normalise_simple_text(value)

    @field_validator("adult_diet", "child_diet", mode="before")
    @classmethod
    def _clean_diet(cls, value: object) -> object:
        return _normalise_diet_text(value)


class Restaurant(BaseModel):
    """A single fictional restaurant record in the demo directory."""

    model_config = ConfigDict(extra="forbid", strict=True)

    name: str
    city: SupportedCity
    neighbourhood: str
    price_tier: RestaurantPriceTier
    supported_diets: list[RestaurantDiet]
    vegetarian_dishes: list[str]
    vegan_dishes: list[str]
    non_vegetarian_dishes: list[str]
    kid_friendly_notes: str


class RestaurantSearchSuccess(BaseModel):
    """Structured response returned when one or more venues match."""

    model_config = ConfigDict(extra="forbid", strict=True)

    status: Literal["ok"] = "ok"
    destination: SupportedCity
    adult_diet: DietPreference
    child_diet: DietPreference
    price_tier: PriceTier
    total_matches: int
    restaurants: list[Restaurant]


# --- Stage 2 Weather, Activity & Itinerary Models ---


class WeatherLookupRequest(BaseModel):
    """Validated inputs for looking up fictional seasonal destination weather."""

    model_config = ConfigDict(extra="forbid", strict=True)

    destination: SupportedCity = Field(
        ...,
        description="Holiday city: lisbon, rome, or edinburgh.",
    )
    season: Season = Field(
        ...,
        description="Travel season: spring, summer, autumn, or winter.",
    )

    @field_validator("destination", "season", mode="before")
    @classmethod
    def _clean_text(cls, value: object) -> object:
        return _normalise_simple_text(value)


class SeasonalWeather(BaseModel):
    """A fictional seasonal weather outlook for a supported city."""

    model_config = ConfigDict(extra="forbid", strict=True)

    city: SupportedCity
    season: Season
    avg_high_c: int
    avg_low_c: int
    rain_chance: RainChance
    summary: str
    packing_tip: str


class WeatherLookupSuccess(BaseModel):
    """Structured response returned when seasonal weather is found."""

    model_config = ConfigDict(extra="forbid", strict=True)

    status: Literal["ok"] = "ok"
    weather: SeasonalWeather


class FamilyActivity(BaseModel):
    """A fictional family-friendly activity in a supported city."""

    model_config = ConfigDict(extra="forbid", strict=True)

    name: str
    city: SupportedCity
    neighbourhood: str
    setting: ActivitySetting
    ideal_seasons: list[Season]
    recommended_ages: str
    description: str


class ItineraryPlanRequest(BaseModel):
    """Validated inputs for building a fictional family day itinerary."""

    model_config = ConfigDict(extra="forbid", strict=True)

    destination: SupportedCity = Field(
        ...,
        description="Holiday city: lisbon, rome, or edinburgh.",
    )
    season: Season = Field(
        ...,
        description="Travel season: spring, summer, autumn, or winter.",
    )
    adult_diet: DietPreference = Field(
        ...,
        description="Adult dietary preference: vegetarian, vegan, non_vegetarian, or any.",
    )
    child_diet: DietPreference = Field(
        ...,
        description="Child dietary preference: vegetarian, vegan, non_vegetarian, or any.",
    )
    price_tier: PriceTier = Field(
        default="any",
        description="Preferred restaurant price tier: budget, moderate, upscale, or any.",
    )
    child_age: int = Field(
        default=8,
        ge=1,
        le=17,
        description="Age of the child in years (1 to 17).",
    )
    days: int = Field(
        default=1,
        ge=1,
        le=7,
        description="Number of itinerary days to plan (1 to 7).",
    )

    @field_validator("destination", "season", "price_tier", mode="before")
    @classmethod
    def _clean_text(cls, value: object) -> object:
        return _normalise_simple_text(value)

    @field_validator("adult_diet", "child_diet", mode="before")
    @classmethod
    def _clean_diet(cls, value: object) -> object:
        return _normalise_diet_text(value)


class ItineraryPlanSuccess(BaseModel):
    """Structured fictional one-day family itinerary combining weather, activities, and dining."""

    model_config = ConfigDict(extra="forbid", strict=True)

    status: Literal["ok"] = "ok"
    destination: SupportedCity
    season: Season
    child_age: int
    days: int = 1
    weather: SeasonalWeather
    morning_activity: FamilyActivity
    afternoon_activity: FamilyActivity
    dining_options: list[Restaurant]


# --- Stage 2 Human-in-the-Loop (HITL) Booking Models ---


class ReservationApprovalRequest(BaseModel):
    """Validated inputs for staging a mock restaurant booking awaiting human approval."""

    model_config = ConfigDict(extra="forbid", strict=True)

    destination: SupportedCity = Field(
        ...,
        description="Holiday city: lisbon, rome, or edinburgh.",
    )
    restaurant_name: str = Field(
        ...,
        min_length=1,
        description="Exact name of a fictional restaurant in that city.",
    )
    party_size: int = Field(
        ...,
        ge=1,
        le=12,
        description="Total guests in the family party (1 to 12).",
    )
    requested_date: str = Field(
        ...,
        min_length=1,
        description="Requested booking date (for example '2027-04-12').",
    )
    requested_time: str = Field(
        ...,
        min_length=1,
        description="Requested booking time (for example '18:00').",
    )
    adult_diet: DietPreference = Field(
        default="vegetarian",
        description="Adult dietary preference to verify against the venue.",
    )
    child_diet: DietPreference = Field(
        default="non_vegetarian",
        description="Child dietary preference to verify against the venue.",
    )
    special_notes: str = Field(
        default="",
        description="Optional non-sensitive dining note (such as high chair needed).",
    )

    @field_validator("destination", mode="before")
    @classmethod
    def _clean_city(cls, value: object) -> object:
        return _normalise_simple_text(value)

    @field_validator("adult_diet", "child_diet", mode="before")
    @classmethod
    def _clean_diet(cls, value: object) -> object:
        return _normalise_diet_text(value)

    @field_validator("restaurant_name", "requested_date", "requested_time", "special_notes", mode="before")
    @classmethod
    def _clean_free_text(cls, value: object) -> object:
        return _strip_only(value)


class PendingReservation(BaseModel):
    """In-memory mock reservation record tracked by approval_id."""

    model_config = ConfigDict(extra="forbid", strict=True)

    approval_id: str
    status: ReservationStatus
    destination: SupportedCity
    restaurant_name: str
    party_size: int
    requested_date: str
    requested_time: str
    adult_diet: DietPreference
    child_diet: DietPreference
    special_notes: str


class ReservationApprovalStaged(BaseModel):
    """Structured response returned after staging a mock booking for human confirmation."""

    model_config = ConfigDict(extra="forbid", strict=True)

    status: Literal["pending_confirmation"] = "pending_confirmation"
    approval_id: str
    confirmation_requested_via_adk: bool
    message: str
    next_step: str
    reservation: PendingReservation


class ReservationConfirmationRequest(BaseModel):
    """Validated inputs for confirming or cancelling a staged mock reservation."""

    model_config = ConfigDict(extra="forbid", strict=True)

    approval_id: str = Field(
        ...,
        min_length=1,
        description="Approval ID returned by request_restaurant_reservation_approval.",
    )
    human_approved: bool = Field(
        ...,
        description="Must be True only after explicit human approval, or False to cancel.",
    )

    @field_validator("approval_id", mode="before")
    @classmethod
    def _clean_approval_id(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().upper()
        return value


class ReservationConfirmationResult(BaseModel):
    """Final status returned once a pending booking is confirmed or cancelled."""

    model_config = ConfigDict(extra="forbid", strict=True)

    status: Literal["confirmed", "cancelled"]
    approval_id: str
    message: str
    reservation: PendingReservation


# --- Stage 3 Persistent Traveller Dietary Profile Models ---


def _validate_pseudonymous_user_id(value: object) -> object:
    """Allow short pseudonymous IDs like 'family-01'; reject emails and spaces."""
    if not isinstance(value, str):
        return value
    if "@" in value or any(ch.isspace() for ch in value):
        raise ValueError(
            "user_id must be a pseudonymous ID without emails or spaces (e.g. 'family-01')."
        )
    if not _PSEUDONYMOUS_USER_ID_RE.fullmatch(value):
        raise ValueError(
            "user_id must be 2 to 40 characters using only letters, digits, hyphens, or underscores."
        )
    return value


def _normalise_tag_list(value: object) -> object:
    """Trim and deduplicate short text lists while preserving strict list[str] checks."""
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        cleaned: list[str] = []
        for item in value:
            normalised = item.strip().lower()
            if normalised and normalised not in cleaned:
                cleaned.append(normalised)
        return cleaned
    return value


class TravellerDietaryProfile(BaseModel):
    """Persistent synthetic dietary and travel-style profile for a pseudonymous family ID."""

    model_config = ConfigDict(extra="forbid", strict=True)

    user_id: str = Field(
        ...,
        description="Pseudonymous family identifier without emails or spaces (e.g. 'family-01').",
    )
    adult_diet: DietPreference = Field(
        ...,
        description="Adult dietary preference: vegetarian, vegan, non_vegetarian, or any.",
    )
    child_diet: DietPreference = Field(
        ...,
        description="Child dietary preference: vegetarian, vegan, non_vegetarian, or any.",
    )
    allergies: list[str] = Field(
        default_factory=list,
        description="Optional list of dietary allergies (for example ['peanuts']).",
    )
    pace: TravelPace = Field(
        default="balanced",
        description="Preferred family travel pace: relaxed, balanced, or active.",
    )
    favourite_cuisines: list[str] = Field(
        default_factory=list,
        description="Optional list of favourite cuisines (for example ['italian', 'portuguese']).",
    )

    @field_validator("user_id", mode="before")
    @classmethod
    def _check_user_id(cls, value: object) -> object:
        return _validate_pseudonymous_user_id(value)

    @field_validator("adult_diet", "child_diet", mode="before")
    @classmethod
    def _clean_diet(cls, value: object) -> object:
        return _normalise_diet_text(value)

    @field_validator("pace", mode="before")
    @classmethod
    def _clean_pace(cls, value: object) -> object:
        return _normalise_simple_text(value)

    @field_validator("allergies", "favourite_cuisines", mode="before")
    @classmethod
    def _clean_lists(cls, value: object) -> object:
        return _normalise_tag_list(value)


class TravellerProfileLookupRequest(BaseModel):
    """Validated input for retrieving a saved traveller dietary profile."""

    model_config = ConfigDict(extra="forbid", strict=True)

    user_id: str = Field(
        ...,
        description="Pseudonymous family identifier without emails or spaces (e.g. 'family-01').",
    )

    @field_validator("user_id", mode="before")
    @classmethod
    def _check_user_id(cls, value: object) -> object:
        return _validate_pseudonymous_user_id(value)


class TravellerProfileResponse(BaseModel):
    """Structured response returned when saving or reading a traveller profile."""

    model_config = ConfigDict(extra="forbid", strict=True)

    status: Literal["ok"] = "ok"
    message: str
    profile: TravellerDietaryProfile


# --- Shared Guided Error Model ---


class ToolErrorResponse(BaseModel):
    """Guided error response returned when inputs are invalid or nothing matches."""

    model_config = ConfigDict(extra="forbid", strict=True)

    status: Literal["error"] = "error"
    error_code: str = Field(
        ...,
        description="Short machine-readable error code.",
    )
    message: str = Field(
        ...,
        description="Plain-English explanation of what went wrong.",
    )
    recovery_instructions: str = Field(
        ...,
        description="Actionable next step for the agent or caller.",
    )
    valid_options: dict[str, list[str]] = Field(
        ...,
        description="Allowed parameter values that can be used to retry safely.",
    )
