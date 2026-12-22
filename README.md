# Family Holiday Concierge (v5 — Production-Ready Reference)

A small, readable Google ADK multi-agent application helping families plan days out and dual-diet meals (such as a vegetarian adult and a non-vegetarian child) with strategic Flash/Pro model routing, guardrails, persistent Human-in-the-Loop (HITL) booking approval, SQLite state & compaction, async background memory, OpenTelemetry observability, PII redaction, Secret Manager integration, automated evaluations, CI/CD, and Terraform IaC.

All restaurants, dishes, weather forecasts, activities, and family profiles are **100% fictional synthetic data** across three demo cities: **Lisbon**, **Rome**, and **Edinburgh**.

## Architecture

```mermaid
flowchart TD
    user["Family User (ADK Web / API Server)"]
    cloudrun["Cloud Run v2 (Internal Only, Non-Root Container)"]
    secrets["Secret Manager (GEMINI_API_KEY via secret_key_ref)"]
    app["ADK App (EventsCompactionConfig + ConciergePolicyPlugin)"]
    root["root_agent (Coordinator - gemini-3.1-pro-preview + Profile Tools + Async Memory)"]
    workflow["holiday_planning_workflow (SequentialAgent)"]
    research["trip_research_pipeline (ParallelAgent)"]
    weather["weather_scout_agent (gemini-3.5-flash)"]
    dining["restaurant_scout_agent (gemini-3.5-flash)"]
    planner["itinerary_planner_agent (gemini-3.1-pro-preview)"]
    booking["booking_concierge_agent (gemini-3.5-flash + Persistent HITL)"]
    store["ConciergeStateStore (SQLite locally / Vertex AI Sessions & Memory Bank in prod)"]
    obs["Observability (PII Redaction + OTel Spans + JSON Logs + Intent/Outcome Audit)"]

    user --> cloudrun
    secrets --> cloudrun
    cloudrun --> app
    app --> root
    root --> workflow
    root --> booking
    workflow --> research
    research --> weather
    research --> dining
    research --> planner
    root --> store
    booking --> store
    app --> obs
```

## Quickstart (Local Development)

1. Create a virtual environment and install dependencies:

   ```bash
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt pytest ruff
   ```

2. Copy `.env.example` to `.env` and set your local `GEMINI_API_KEY` (leave `USE_SECRET_MANAGER=false` for local dev):

   ```bash
   cp .env.example .env
   ```

3. Run offline lint, tests, and golden evaluations (zero live LLM calls, isolated temporary SQLite databases):

   ```bash
   make lint
   make test
   make eval
   ```

4. Launch the interactive agent with ADK CLI:

   ```bash
   adk web --port 8000 .
   # Or run a single terminal chat session:
   adk run holiday_concierge
   ```

## Developer & Deployment Workflow

- **ADK CLI (`adk web` / `adk run` / `adk api_server`):** Use `adk web` for visual multi-agent trace inspection, `adk run holiday_concierge` for quick CLI tests, and `adk api_server` inside the slim non-root `Dockerfile` for Cloud Run.
- **Antigravity CLI (`agy`):** Build, iterate, and verify each stage incrementally from `SPEC.md` using `agy` alongside automated `pytest`, `evals/run_eval.py`, and `terraform validate` checks.
- **Agent Starter Pack & Cloud Run Workflow:** Structured to align cleanly with Google Cloud's Agent Starter Pack layout (`holiday_concierge/` package exporting `root_agent` and `app`, `evals/`, `tests/`, `infra/terraform/`, `Dockerfile`, and `.github/workflows/ci.yml`), allowing local SQLite persistence and async consolidation to swap cleanly for **Vertex AI Session Service** and **Vertex AI Memory Bank** when scaling to managed Google Cloud environments.

## Secret Manager Setup

1. Terraform creates only the empty Secret Manager container (`gemini-api-key`) — **never** store API key values in Terraform state or `.tfvars`.
2. Populate the secret value out-of-band after `terraform apply`:

   ```bash
   printf '%s' "YOUR_GEMINI_API_KEY" | gcloud secrets versions add gemini-api-key \
     --project="your-sandbox-project-id" \
     --data-file=-
   ```

3. Set `USE_SECRET_MANAGER=true` and `GOOGLE_CLOUD_PROJECT=your-sandbox-project-id` in Cloud Run (already configured in `infra/terraform/main.tf`). `holiday_concierge/secrets.py` loads the key via `google-cloud-secret-manager` without ever printing or logging secret values.

## Terraform Deployment (Cloud Run v2)

```bash
cd infra/terraform
cp terraform.tfvars.example terraform.tfvars
# Edit terraform.tfvars locally (ignored by git) with your sandbox project ID and built image URI.

terraform fmt -check -recursive
terraform init
terraform validate
terraform plan
# Review the plan carefully before applying:
# terraform apply
```

The Terraform stack provisions:
- Required Google Cloud APIs (`run`, `artifactregistry`, `secretmanager`, `cloudtrace`, `logging`, `storage`, `dlp`)
- Least-privilege runtime service account (`concierge-runtime`)
- Artifact Registry Docker repository
- Secret Manager secret container (`gemini-api-key`)
- Private GCS state bucket (`uniform_bucket_level_access = true`, `public_access_prevention = "enforced"`, versioning enabled)
- Minimal IAM bindings (`roles/secretmanager.secretAccessor`, `roles/logging.logWriter`, `roles/cloudtrace.agent`, `roles/storage.objectUser`)
- Internal-only `google_cloud_run_v2_service` (`INGRESS_TRAFFIC_INTERNAL_ONLY`) mounting `GEMINI_API_KEY` via `secret_key_ref`

## 19-Item Rubric Mapping

| # | Pillar | Capability | Implementation |
|---|---|---|---|
| 1 | Tools | Thorough Google-style tool docstrings | `holiday_concierge/tools.py` |
| 2 | Tools | Strict Pydantic v2 schemas (`extra="forbid"`, `strict=True`) | `holiday_concierge/schemas.py` |
| 3 | Tools | Guided `ToolErrorResponse` (`recovery_instructions` + `valid_options`) | `holiday_concierge/schemas.py`, `holiday_concierge/tools.py` |
| 4 | Tools | Synthetic dual-diet restaurant, weather, itinerary & profile tools | `holiday_concierge/data.py`, `holiday_concierge/tools.py` |
| 5 | Context & Memory | Persistent SQLite state (`traveller_profiles`, `session_memories`, `reservation_approvals`) | `holiday_concierge/memory/store.py` |
| 6 | Context & Memory | ADK SQLite session service factory & pseudonymous profile tools (rejects emails/spaces) | `holiday_concierge/memory/store.py`, `holiday_concierge/tools.py` |
| 7 | Context & Memory | Conversation history compaction & ADK `EventsCompactionConfig` wired into `App` + `build_runner()` | `holiday_concierge/memory/compaction.py`, `holiday_concierge/agent.py` |
| 8 | Context & Memory | Non-blocking `AsyncMemoryConsolidator` (`asyncio.Queue` + `asyncio.to_thread`) & `after_agent_callback` | `holiday_concierge/memory/async_memory.py`, `holiday_concierge/agent.py` |
| 9 | Orchestration | Multi-agent hierarchy (`Coordinator` → `SequentialAgent` → `ParallelAgent` + `itinerary_planner_agent`, plus `booking_concierge_agent`) | `holiday_concierge/agent.py` |
| 10 | Orchestration | Two-step persistent HITL reservation approval (`request_confirmation`, confirm/cancel, anti-replay) | `holiday_concierge/tools.py`, `holiday_concierge/memory/store.py` |
| 11 | Orchestration | Strategic model routing (`gemini-3.5-flash` vs `gemini-3.1-pro-preview` + 4+ constraint escalation) | `holiday_concierge/routing.py` |
| 12 | Orchestration | Guardrails (`before_model`, `after_model`, `before_tool`) & ADK `BasePlugin` (`ConciergePolicyPlugin`) | `holiday_concierge/guardrails.py` |
| 13 | Observability | PII & secret redaction (`redact_text`, recursive `redact_pii`, optional Cloud DLP) before logs/spans/SQLite | `holiday_concierge/observability/redaction.py`, `holiday_concierge/memory/` |
| 14 | Observability | OpenTelemetry distributed tracing (`configure_tracing`, `start_span`, local & optional Cloud Trace) | `holiday_concierge/observability/tracing.py`, `holiday_concierge/tools.py` |
| 15 | Observability | Structured JSON logging (`JsonLogFormatter` with `trace_id`/`span_id`, zero bare `print()`) | `holiday_concierge/observability/logging.py` |
| 16 | Observability | Paired Intent vs. Outcome tool audit (`IntentOutcomeAuditor` wired into callbacks & plugin) | `holiday_concierge/observability/audit.py`, `holiday_concierge/guardrails.py` |
| 17 | Infrastructure & Security | Secret Manager integration (`load_secret`, `ensure_gemini_api_key`, `secret_key_ref`, zero secret leaks) | `holiday_concierge/secrets.py`, `holiday_concierge/agent.py`, `infra/terraform/main.tf` |
| 18 | Evals & CI/CD | 10-case golden evaluation suite, offline `pytest` suite, `pyproject.toml`, `Makefile`, GitHub Actions CI | `evals/`, `tests/`, `pyproject.toml`, `Makefile`, `.github/workflows/ci.yml` |
| 19 | Packaging & IaC | Least-privilege Terraform IaC, slim non-root `Dockerfile`, Apache 2.0 `LICENSE`, complete docs | `infra/terraform/`, `Dockerfile`, `LICENSE`, `README.md`, `SPEC.md` |
