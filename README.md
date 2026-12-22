# Family Holiday Concierge (v1)

A small, friendly Google ADK demo agent that helps families find restaurants catering to both an adult's and a child's dietary preferences (for example, a vegetarian adult and a non-vegetarian child).

All venues, neighbourhoods, and dishes in v1 are **100% fictional demo data** across three cities: **Lisbon**, **Rome**, and **Edinburgh**.

## Project Layout

- `holiday_concierge/data.py` — Fictional restaurants in Lisbon, Rome, and Edinburgh (including one meat-only venue in Lisbon to verify vegetarian filtering).
- `holiday_concierge/schemas.py` — Strict Pydantic v2 models (`extra="forbid"`) for search inputs, restaurant records, and guided error responses.
- `holiday_concierge/tools.py` — The `search_dual_diet_restaurants` tool with validation and guided error handling.
- `holiday_concierge/agent.py` — The `root_agent` built with ADK `LlmAgent`, `gemini-3.5-flash`, and British English system instructions.
- `holiday_concierge/__init__.py` — Exports `root_agent` for ADK discovery.
- `requirements.txt` — Python dependencies (`google-adk`, `google-genai`, `pydantic`).
- `.env.example` — Placeholder environment variables (copy to `.env` locally; never commit real keys).

## Quick Setup

1. Create a virtual environment and install dependencies:

   ```bash
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   ```

2. Create your local `.env` file from the template and add your own `GEMINI_API_KEY`:

   ```bash
   cp .env.example .env
   ```

3. Run a quick offline tool check (no API key required):

   ```bash
   .venv/bin/python -c "from holiday_concierge.tools import search_dual_diet_restaurants; print(search_dual_diet_restaurants('Lisbon', 'vegetarian', 'non-vegetarian'))"
   ```

4. When you are ready to chat with the agent locally via ADK:

   ```bash
   .venv/bin/adk run holiday_concierge
   ```
