# Synora: Multi-Agent Architecture & Engineering Reference

> **Autonomous Five-Agent DAG Research Platform**  
> Built with Next.js 16, FastAPI, Python `asyncio`, Google Gemini (`google-genai`), ReportLab, and PostgreSQL / SQLite.

---

## 1. System Entry Points

| Layer | Entry File | Protocol / Port | Purpose |
| :--- | :--- | :--- | :--- |
| **Backend API** | `src/api/main.py` | HTTP / Port `8000` | FastAPI bootstrap, CORS, `/api/health`, `/api/info`, and router mounting (`auth`, `workflows`, `admin`). |
| **Orchestration Engine** | `src/orchestrator/engine.py` | Python (`asyncio`) | `OrchestrationEngine`: sequential (`run`) and parallel wave (`run_parallel_async`) DAG execution. |
| **Workflow SSE & Export** | `src/api/routes/workflows.py` | HTTP / SSE | `POST /api/workflows/run-stream`, `POST /api/workflows/follow-up-stream`, `GET /api/workflows/{id}/download`. |
| **Authentication** | `src/api/auth.py` | HTTP / JWT | Password auth (`bcrypt`), 6-digit email OTP, Google OAuth 2.0, and RBAC (`user` vs `admin`). |
| **Database Layer** | `src/api/database.py` | Postgres 16 / SQLite | Uses `DATABASE_URL` (PostgreSQL) when set; falls back to local SQLite (`app.db`). |
| **Queue & Worker (Optional)** | `src/queue/manager.py`, `src/queue/worker.py` | Redis / PubSub | Dispatches jobs to Redis when `REDIS_URL` is connected; falls back to in-process execution. |
| **Frontend Web** | `frontend/src/app/page.tsx` | HTTP / Port `3000` | Landing page, research composer, and live SSE workspace (`research-workspace.tsx`). |
| **History & Admin** | `frontend/src/app/history/page.tsx`, `frontend/src/app/admin/page.tsx` | Browser Views | Researcher workflow archive and Admin governance/telemetry console. |

---

## 2. Five-Agent Pipeline & Contracts (`src/models/schemas.py`)

| Agent | Module | Input | Output | Key Mechanics |
| :--- | :--- | :--- | :--- | :--- |
| **Planner** | `src/agents/planner.py` | `task`, optional `context` | `Plan` (`PlanStep[]`) | Validates unique `step_id`s, known `dependencies`, and no self-loops (`Plan.validate_plan_dag`). |
| **Executor** | `src/agents/executor.py` | `PlanStep`, `WorkflowState`, `critic_feedback` | `StepOutput` + `SourceCitation[]` | Injects only declared `step.dependencies` (`build_dependency_context`); invokes `WebSearchTool`. |
| **Critic** | `src/agents/critic.py` | `PlanStep`, `StepOutput`, `task_objective`, `dependency_context` | `CriticReview` | Scores `correctness_score`, `completeness_score`, `relevance_score` (`0.0–1.0`); forces `REJECT` if `min < 0.60`. |
| **Replanner** | `src/agents/replanner.py` | `WorkflowState`, `failed_step_id` | Revised `Plan` | Archives prior `plan_id` in `replan_history`; preserves `PASSED` steps from `state.step_outputs`. |
| **Synthesizer** | `src/agents/synthesizer.py` | `WorkflowState` (`step_outputs`, `sources`) | `final_result` (Markdown) | Compiles report, sanitizes preambles/placeholders, and embeds live-searched contender images. |

Auxiliary modules: `src/agents/domain_classifier.py` (domain & geography heuristics) and `src/agents/follow_up_agent.py` (follow-up SSE stream).

---

## 3. DAG Wave Execution & Recovery Loop

```mermaid
flowchart TD
    Start["TASK_RECEIVED"] --> Plan["PLANNING -> PLAN_READY\n(PlannerAgent.plan_workflow)"]
    Plan --> Batch{"get_executable_steps_batch()\nAll dependencies in completed_steps?"}
    Batch -->|"No ready steps & PENDING remain"| Deadlock["RuntimeError: Workflow Deadlock -> FAILED"]
    Batch -->|"Ready batch >= 1"| Exec["EXECUTING\nasyncio.gather + asyncio.to_thread\n(ExecutorAgent + WebSearchTool)"]
    Exec --> Critic["CRITIC_REVIEW\n(CriticAgent, threshold = 0.60)"]
    Critic -->|"PASS"| MarkPass["Mark Step PASSED -> add to completed_steps"]
    Critic -->|"REJECT & retry < max_step_retries (1)"| Retry["RETRYING\nInject critique + suggested_fixes"] --> Exec
    Critic -->|"REJECT & retries exhausted"| ReplanCheck{"len(replan_history) < max_workflow_replans (1)?"}
    ReplanCheck -->|"Yes"| Replan["REPLANNING\n(ReplannerAgent preserves PASSED steps)"] --> Batch
    ReplanCheck -->|"No"| Fail["WorkflowStatus.FAILED"]
    MarkPass --> DoneCheck{"len(completed_steps) == len(plan.steps)?"}
    DoneCheck -->|"No"| Batch
    DoneCheck -->|"Yes"| Synth["SYNTHESIZING -> COMPLETED\n(SynthesizerAgent.synthesize_workflow)"]
```

- **Concurrency Safety**: All mutations to `WorkflowState` (`step_outputs`, `sources`, `critic_reviews`, `retry_counts`, `total_tokens`, `estimated_cost_usd`) inside `_execute_and_audit_step_async` are serialized with `asyncio.Lock()`.
- **Live Streaming Path**: `POST /api/workflows/run-stream` (`src/api/routes/workflows.py`) runs an equivalent `asyncio.gather` wave loop that pushes `activity`, `step_completed`, `critic_audit_started`, `step_retry`, `replan_triggered`, `synthesis_ready`, and `workflow_completed` events into an `asyncio.Queue` for `EventSourceResponse`.

---

## 4. LLM Gateway & Model Failover (`src/llm/`)

- `LLMGateway` (`src/llm/client.py`) normalizes model aliases and delegates to `GeminiProvider` (`src/llm/gemini_provider.py`).
- `GeminiProvider` uses `google-genai` (`v1beta`, `timeout=25000` ms) with `SUPPORTED_GEMINI_MODELS = ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-3-flash-preview"]`.
- `_call_with_retry()` performs instant model failover on `429`/`503`/`500`/`404`/timeout errors, notifies `_MODEL_SWITCH_LISTENERS` (surfaced as SSE `model_switch` events), and falls back from `response_schema` to raw `application/json` on `400`/schema errors.

---

## 5. Persistence, Authentication & RBAC

- **Database (`src/api/database.py`)**: Dual adapter supporting PostgreSQL 16 (`DATABASE_URL`) and local SQLite (`app.db`) for `users`, `workflows`, and `verification_codes`.
- **Authentication (`src/api/auth.py`)**:
  - Password registration/login (`bcrypt` hashing), 6-digit email OTP (`secrets`), and Google OAuth 2.0 (`GOOGLE_CLIENT_ID`).
  - Stateless `HS256` JWT bearer tokens (`JWT_SECRET` env var; production must override the dev fallback).
- **RBAC**:
  - Researchers (`user`) can execute workflows, view/delete their own workflows, and download reports.
  - Administrators (`admin`) are blocked (`403 Forbidden`) from `POST /api/workflows/run-stream` and instead have read access to system stats, user registry, all workflows, and `logs/user_activity.log` via `/api/admin/*`.

---

## 6. PDF Export & Frontend Rendering

- **PDF Export (`GET /api/workflows/{workflow_id}/download?format=pdf|md|txt`)**: `src/tools/pdf_generator.py` renders ReportLab PDFs with parallel `httpx` image prefetching (`prefetch_markdown_images`), `[src_...]` citation-to-index link mapping, HTML entity unescaping, and in-memory caching (`_REPORT_PDF_CACHE`) for `COMPLETED` workflows.
- **Frontend (`frontend/`)**: Next.js 16 App Router with `research-workspace.tsx`, `AnswerBody.tsx` (interactive citation popovers and proxied images via `/api/image-proxy`), `SourcesTabContent.tsx`, `history/page.tsx`, and `admin/page.tsx`.
