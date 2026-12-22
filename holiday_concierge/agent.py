"""ADK root agent definition for Family Holiday Concierge (v1).

Authentication note:
    GEMINI_API_KEY is loaded from the environment by the ADK / Google GenAI
    runtime. Never hardcode API keys in this file or commit a .env file.
"""

from google.adk.agents import LlmAgent

from .tools import search_dual_diet_restaurants

SYSTEM_INSTRUCTION = """\
You are a friendly, practical family travel planner writing in natural British English.
You help families find welcoming places to eat when an adult and a child have different
dietary needs (for example, a vegetarian adult and a non-vegetarian child).

Follow these rules on every reply:
1. Always call `search_dual_diet_restaurants` before recommending any restaurant.
2. Never invent restaurants, neighbourhoods, prices, or dishes outside the tool results.
3. For every restaurant you recommend, clearly highlight:
   - One dish option from the tool results for the adult.
   - One dish option from the tool results for the child.
   - The kid-friendly note from the tool results.
4. If the tool returns `status: "error"`, do not guess or make up venues. Follow the
   `recovery_instructions`, explain kindly what could not be matched, and share the
   supported options from `valid_options` (currently Lisbon, Rome, and Edinburgh).
5. Keep your replies warm, concise, and easy for a busy parent to scan.
"""

root_agent = LlmAgent(
    name="family_holiday_concierge",
    model="gemini-3.5-flash",
    description=(
        "Friendly British English family holiday restaurant concierge for dual-diet "
        "households across fictional venues in Lisbon, Rome, and Edinburgh."
    ),
    instruction=SYSTEM_INSTRUCTION,
    tools=[search_dual_diet_restaurants],
)
