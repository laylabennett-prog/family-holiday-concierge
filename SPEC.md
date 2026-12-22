# Family Holiday Concierge (v1 Spec)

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
3. Model: gemini-3.5-flash for v1 (we will add Pro routing and multi-agent in Stage 2).
4. Load GEMINI_API_KEY from the environment only (never hardcode keys).
