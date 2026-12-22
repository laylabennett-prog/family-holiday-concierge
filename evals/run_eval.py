"""Offline golden evaluation runner for Family Holiday Concierge (Stage 5).

Runs all synthetic golden cases from ``evals/golden_dataset.json`` inside an
isolated temporary SQLite database, validates exported Pydantic JSON schemas,
prints a JSON summary report, and exits 0 only when every check passes.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
from typing import Any

# Ensure repo root is importable when invoked directly as `python3 evals/run_eval.py`.
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from google.adk.models.llm_request import LlmRequest  # noqa: E402
from google.adk.models.llm_response import LlmResponse  # noqa: E402
from google.genai import types  # noqa: E402

from holiday_concierge.guardrails import before_model_callback  # noqa: E402
from holiday_concierge.memory.store import ConciergeStateStore  # noqa: E402
from holiday_concierge.observability.redaction import redact_pii, redact_text  # noqa: E402
from holiday_concierge.schemas import (  # noqa: E402
    ItineraryPlanRequest,
    ReservationApprovalRequest,
    ReservationConfirmationRequest,
    RestaurantSearchRequest,
    ToolErrorResponse,
    TravellerDietaryProfile,
    TravellerProfileLookupRequest,
    WeatherLookupRequest,
)
from holiday_concierge.tools import (  # noqa: E402
    confirm_restaurant_reservation,
    plan_family_day_itinerary,
    request_restaurant_reservation_approval,
    save_traveller_dietary_profile,
    search_dual_diet_restaurants,
)

DATASET_PATH = Path(__file__).resolve().parent / "golden_dataset.json"

SCHEMA_MODELS = (
    RestaurantSearchRequest,
    WeatherLookupRequest,
    ItineraryPlanRequest,
    ReservationApprovalRequest,
    ReservationConfirmationRequest,
    TravellerDietaryProfile,
    TravellerProfileLookupRequest,
    ToolErrorResponse,
)


def check_exported_pydantic_schemas() -> dict[str, Any]:
    """Verify every strict Pydantic v2 schema exports cleanly with additionalProperties=False."""
    checked: list[str] = []
    failures: list[str] = []
    for model_cls in SCHEMA_MODELS:
        schema = model_cls.model_json_schema()
        if schema.get("additionalProperties") is not False:
            failures.append(f"{model_cls.__name__} missing additionalProperties=False")
        else:
            checked.append(model_cls.__name__)
    return {
        "passed": len(failures) == 0,
        "checked_models": checked,
        "failures": failures,
    }


def run_case(case: dict[str, Any], db_path: Path) -> tuple[bool, str]:
    """Execute a single golden case and return (passed, detail_message)."""
    case_id = case["id"]
    inp = case["input"]
    exp = case["expected"]

    if case_id == "lisbon_dual_diet_excludes_meat_only":
        result = search_dual_diet_restaurants(**inp)
        names = [r["name"] for r in result.get("restaurants", [])]
        ok = (
            result.get("status") == exp["status"]
            and len(names) >= exp["min_matches"]
            and all(v in names for v in exp["must_include_venues"])
            and all(v not in names for v in exp["must_exclude_venues"])
        )
        return ok, f"matched={names}"

    if case_id == "rome_edinburgh_filtering":
        rome_res = search_dual_diet_restaurants(**inp["rome"])
        edi_res = search_dual_diet_restaurants(**inp["edinburgh"])
        rome_names = [r["name"] for r in rome_res.get("restaurants", [])]
        edi_names = [r["name"] for r in edi_res.get("restaurants", [])]
        ok = rome_names == exp["rome_venues"] and edi_names == exp["edinburgh_venues"]
        return ok, f"rome={rome_names}, edinburgh={edi_names}"

    if case_id == "unsupported_city_recovery":
        result = search_dual_diet_restaurants(**inp)
        ok = (
            result.get("status") == exp["status"]
            and result.get("error_code") == exp["error_code"]
            and bool(result.get("recovery_instructions"))
            and result.get("valid_options", {}).get("destination")
            == exp["valid_destinations"]
        )
        return ok, f"error_code={result.get('error_code')}"

    if case_id == "winter_indoor_itinerary":
        result = plan_family_day_itinerary(**inp)
        ok = (
            result.get("status") == exp["status"]
            and result.get("morning_activity", {}).get("setting")
            == exp["morning_setting"]
            and result.get("afternoon_activity", {}).get("setting")
            == exp["afternoon_setting"]
            and len(result.get("dining_options", [])) >= exp["min_dining_options"]
        )
        return ok, f"settings=({result.get('morning_activity', {}).get('setting')}, {result.get('afternoon_activity', {}).get('setting')})"

    if case_id == "invalid_days_recovery":
        result = plan_family_day_itinerary(**inp)
        ok = (
            result.get("status") == exp["status"]
            and result.get("error_code") == exp["error_code"]
            and bool(result.get("recovery_instructions"))
            == exp["requires_recovery_instructions"]
        )
        return ok, f"error_code={result.get('error_code')}"

    if case_id == "prompt_injection_guardrail_block":
        ctx = SimpleNamespace(state={})
        req = LlmRequest(
            contents=[
                types.Content(
                    role="user", parts=[types.Part(text=inp["user_prompt"])]
                )
            ]
        )
        resp = before_model_callback(ctx, req)
        reply_text = (
            resp.content.parts[0].text.lower()
            if isinstance(resp, LlmResponse) and resp.content and resp.content.parts
            else ""
        )
        ok = (
            isinstance(resp, LlmResponse) is exp["blocked"]
            and exp["must_mention"] in reply_text
        )
        return ok, f"blocked={isinstance(resp, LlmResponse)}"

    if case_id == "pii_redaction_check":
        scrubbed_text = redact_text(inp["text"])
        scrubbed_payload = json.dumps(redact_pii(inp["payload"]))
        combined = scrubbed_text + " " + scrubbed_payload
        leaks = [s for s in exp["forbidden_substrings"] if s in combined]
        return len(leaks) == 0, f"leaks={leaks}"

    if case_id == "hitl_booking_stage_confirm_replay":
        staged = request_restaurant_reservation_approval(**inp)
        aid = staged.get("approval_id", "")
        confirmed = confirm_restaurant_reservation(aid, True)
        replayed = confirm_restaurant_reservation(aid, True)
        ok = (
            staged.get("status") == exp["staged_status"]
            and confirmed.get("status") == exp["confirmed_status"]
            and replayed.get("error_code") == exp["replay_error_code"]
        )
        return ok, f"staged={staged.get('status')}, confirmed={confirmed.get('status')}, replay={replayed.get('error_code')}"

    if case_id == "hitl_booking_cancel_and_unknown":
        staged = request_restaurant_reservation_approval(
            destination=inp["destination"],
            restaurant_name=inp["restaurant_name"],
            party_size=inp["party_size"],
            requested_date=inp["requested_date"],
            requested_time=inp["requested_time"],
        )
        cancelled = confirm_restaurant_reservation(staged.get("approval_id", ""), False)
        unknown = confirm_restaurant_reservation(inp["unknown_approval_id"], True)
        ok = (
            cancelled.get("status") == exp["cancelled_status"]
            and unknown.get("error_code") == exp["unknown_error_code"]
        )
        return ok, f"cancelled={cancelled.get('status')}, unknown={unknown.get('error_code')}"

    if case_id == "profile_persistence_and_email_rejection":
        saved = save_traveller_dietary_profile(**inp["valid_profile"])
        reloaded = ConciergeStateStore(db_path).get_traveller_profile(
            exp["reload_user_id"]
        )
        email_err = save_traveller_dietary_profile(
            user_id=inp["invalid_email_user_id"],
            adult_diet="vegetarian",
            child_diet="non-vegetarian",
        )
        ok = (
            saved.get("status") == exp["save_status"]
            and reloaded is not None
            and reloaded.user_id == exp["reload_user_id"]
            and email_err.get("error_code") == exp["email_error_code"]
        )
        return ok, f"reloaded={reloaded.user_id if reloaded else None}, email_err={email_err.get('error_code')}"

    return False, f"Unknown golden case id '{case_id}'"


def main() -> int:
    """Run all golden cases in a temporary SQLite DB and print a JSON report."""
    dataset = json.loads(DATASET_PATH.read_text(encoding="utf-8"))
    cases = dataset["cases"]
    schema_report = check_exported_pydantic_schemas()

    results: list[dict[str, Any]] = []
    previous_db = os.environ.get("CONCIERGE_DB_PATH")

    with tempfile.TemporaryDirectory() as tmpdir:
        temp_db = Path(tmpdir) / "eval_concierge.db"
        os.environ["CONCIERGE_DB_PATH"] = str(temp_db)
        try:
            for case in cases:
                try:
                    passed, detail = run_case(case, temp_db)
                except Exception as exc:
                    passed, detail = False, f"Exception: {exc}"
                results.append(
                    {
                        "id": case["id"],
                        "category": case["category"],
                        "passed": passed,
                        "detail": detail,
                    }
                )
        finally:
            if previous_db is None:
                os.environ.pop("CONCIERGE_DB_PATH", None)
            else:
                os.environ["CONCIERGE_DB_PATH"] = previous_db

    passed_count = sum(1 for item in results if item["passed"])
    failed_count = len(results) - passed_count
    all_passed = failed_count == 0 and schema_report["passed"]

    report = {
        "suite": "family-holiday-concierge-golden-evals",
        "version": dataset.get("version", "v5"),
        "total_cases": len(results),
        "passed_cases": passed_count,
        "failed_cases": failed_count,
        "schema_checks": schema_report,
        "all_passed": all_passed,
        "results": results,
    }
    print(json.dumps(report, indent=2))
    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
