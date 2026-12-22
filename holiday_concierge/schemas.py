"""Strict Pydantic v2 data models for the Family Holiday Concierge (v1).

These models validate search inputs, structure our fictional restaurant data,
and produce predictable guided error responses instead of crashing.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

SupportedCity = Literal["lisbon", "rome", "edinburgh"]
DietPreference = Literal["vegetarian", "vegan", "non_vegetarian", "any"]
RestaurantDiet = Literal["vegetarian", "vegan", "non_vegetarian"]
PriceTier = Literal["budget", "moderate", "upscale", "any"]
RestaurantPriceTier = Literal["budget", "moderate", "upscale"]

SUPPORTED_CITIES: tuple[str, ...] = ("lisbon", "rome", "edinburgh")
SUPPORTED_DIETS: tuple[str, ...] = ("vegetarian", "vegan", "non_vegetarian", "any")
SUPPORTED_PRICE_TIERS: tuple[str, ...] = ("budget", "moderate", "upscale", "any")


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
    def _normalise_simple_text(cls, value: object) -> object:
        """Trim whitespace and lowercase string inputs while keeping strict type checks."""
        if isinstance(value, str):
            return value.strip().lower()
        return value

    @field_validator("adult_diet", "child_diet", mode="before")
    @classmethod
    def _normalise_diet_text(cls, value: object) -> object:
        """Accept natural spacing or hyphens such as 'non-vegetarian'."""
        if isinstance(value, str):
            return value.strip().lower().replace("-", "_").replace(" ", "_")
        return value


class Restaurant(BaseModel):
    """A single fictional restaurant record in the v1 directory."""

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
