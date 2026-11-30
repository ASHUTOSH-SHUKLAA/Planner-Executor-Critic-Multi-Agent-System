# Synora: Multi-Agent Architecture & Engineering Reference

> **An Autonomous Five-Agent DAG Research Platform**  
> Built with Next.js 16, FastAPI, Python `asyncio`, Google Gemini (`google-genai`), ReportLab, and dual PostgreSQL / SQLite persistence.

---

## 1. System Entry Points

| Layer | Entry File | Protocol / Port | Purpose |
| :--- | :--- | :--- | :--- |
| **Backend API** | `src/api/main.py` | HTTP / Port `8000` | FastAPI bootstrap, hardened CORS, `/api/health`, `/api/info`, and router mounting (`auth`, `workflows`, `admin`). |
| **Orchestration Engine** | `src/orchestrator/engine.py` | Python (`asyncio`) | `OrchestrationEngine`: sequential (`run`) and parallel wave (`run_parallel_async`) DAG execution with bounded recovery. |
| **Workflow SSE & Export** | `src/api/routes/workflows.py` | HTTP / SSE | `POST /api/workflows/run-stream`, `POST /api/workflows/follow-up-stream`, `GET /api/workflows/{workflow_id}/download`. |
| **Authentication & RBAC** | `src/api/auth.py` | HTTP / JWT | Password auth (`bcrypt`), 6-digit email OTP, Google OAuth 2.0 (`ID token` & `auth code`), and role-based access control. |
| **Dual Database Layer** | `src/api/database.py` | Postgres 16 / SQLite | Threaded PostgreSQL connection pool when `DATABASE_URL` is set; automatic SQLite (`app.db`) fallback locally. |
| **Queue & Worker (Optional)** | `src/queue/manager.py`, `src/queue/worker.py` | Redis / PubSub | Enqueues jobs to Redis when `REDIS_URL` is connected; falls back to in-process SSE execution otherwise. |
| **PDF Export Engine** | `src/tools/pdf_generator.py` | ReportLab (In-Memory) | Publication-style PDF builder with parallel `httpx` image prefetching, `[src_...]` citation links, and 64-entry LRU cache. |
| **Frontend Web** | `frontend/src/app/page.tsx` | HTTP / Port `3000` | Next.js 16 App Router landing view, research composer, and live SSE workspace (`research-workspace.tsx`). |
| **History & Admin Views** | `frontend/src/app/history/page.tsx`, `frontend/src/app/admin/page.tsx` | Browser Views | Researcher workflow archive (`.PDF` export & delete) and Admin governance console (`AnswerBody` inspection, users, audit logs). |

---

## 2. Directory Layout & Module Map

```text
OJTProject/
├── README.md                                        # Project overview, quickstart, verified test & limitation summary
├── ARCHITECTURE.md                                  # Engineering architecture reference (this document)
├── Enterprise_MultiAgent_Orchestrator_PRD_v2.0.md   # Product Requirements Document
├── requirements.txt                                 # Python dependencies (FastAPI, google-genai, psycopg2-binary, redis, reportlab)
├── Dockerfile                                       # Production container image
├── render.yaml                                      # Render Blueprint (Web Service, Background Worker, Redis, Postgres 16)
├── pytest.ini                                       # Pytest configuration
├── .env.example                                     # Environment variable template
├── .github/workflows/ci-cd.yml                      # CI/CD (pytest, frontend checks/build, Docker Buildx)
│
├── benchmarks/                                      # Benchmark Suite
│   ├── run_benchmarks.py                            # CLI runner supporting --mode parallel and --mode sequential
│   ├── tasks.json                                   # 20 benchmark tasks across 5 categories
│   └── results.md                                   # Historical single-task baseline (TASK-001)
│
├── logs/                                            # Audit Logging Output
│   ├── user_activity.log                            # Human-readable security & activity audit trail
│   └── user_workflows.jsonl                         # Structured JSONL activity log
│
├── src/
│   ├── agents/                                      # Five Core Agents + Auxiliary Modules
│   │   ├── planner.py                               # PlannerAgent: goal -> Plan DAG
│   │   ├── executor.py                              # ExecutorAgent: scoped context + WebSearchTool -> StepOutput
│   │   ├── critic.py                                # CriticAgent: 3-axis audit (pass_threshold = 0.60)
│   │   ├── replanner.py                             # ReplannerAgent: restructures failed steps while preserving PASSED steps
│   │   ├── synthesizer.py                           # SynthesizerAgent: compiles approved deliverables + live-searched images
│   │   ├── domain_classifier.py                     # Domain & geography classification heuristics
│   │   └── follow_up_agent.py                       # Multi-turn follow-up SSE handler
│   │
│   ├── orchestrator/
│   │   └── engine.py                                # OrchestrationEngine (wave scheduler, asyncio.gather, bounded recovery)
│   │
│   ├── llm/
│   │   ├── base.py                                  # BaseLLMProvider & LLMResponse
│   │   ├── client.py                                # LLMGateway abstraction
│   │   └── gemini_provider.py                       # GeminiProvider (google-genai v1beta, instant model failover)
│   │
│   ├── models/
│   │   └── schemas.py                               # Plan (with Kahn's cycle check), PlanStep, StepOutput, CriticReview, WorkflowState
│   │
│   ├── tools/
│   │   ├── base.py                                  # BaseTool & ToolResult
│   │   ├── registry.py                              # ToolRegistry
│   │   ├── search.py                                # WebSearchTool (Serper primary + DuckDuckGo Lite/HTML fallback)
│   │   ├── scraper.py                               # Web page text extraction
│   │   ├── image_search.py                          # ProductImageSearchTool (Serper/E-commerce/DDG/Wikimedia/Openverse)
│   │   └── pdf_generator.py                         # ReportLab PDF generator
│   │
│   ├── queue/
│   │   ├── manager.py                               # QueueManager (Redis queue/pubsub with local fallback)
│   │   └── worker.py                                # Background worker entrypoint
│   │
│   └── api/
│       ├── main.py                                  # FastAPI app, CORS, /api/health, /api/info
│       ├── auth.py                                  # Password, 6-digit OTP, Google OAuth 2.0, JWT, RBAC
│       ├── database.py                              # Dual PostgreSQL 16 / SQLite data access layer
│       ├── audit_logger.py                          # Audit log writer
│       ├── email_service.py                         # SMTP / Resend OTP dispatch
│       └── routes/
│           ├── workflows.py                         # /api/workflows/* (SSE streaming, CRUD, /download?format=pdf|md|txt)
│           └── admin.py                             # /api/admin/* (stats, users, all workflows, server-logs)
│
├── frontend/                                        # Next.js 16 + React 19 + Tailwind CSS v4
│   ├── scripts/                                     # test-home-refinement.mjs, test-pipeline-stage.mjs, test-research-view-model.mjs, test-typography.mjs
│   └── src/
│       ├── app/                                     # page.tsx, history/page.tsx, admin/page.tsx, login/page.tsx, signup/page.tsx, dashboard/page.tsx
│       ├── components/                              # navbar.tsx, research-sidebar.tsx, research-workspace.tsx, research/* (AnswerBody, SourcesPanel, etc.)
│       └── lib/                                     # api.ts, auth-context.tsx, research-view-model.ts, typography-config.ts
│
└── tests/                                           # 13 Pytest Modules (66 offline passed + 4 live Gemini tests)
```

---

## 3. Five-Agent Responsibilities & Contracts (`src/models/schemas.py`)

| Agent | File & Class | Input | Output Schema | Behavior & Error Handling |
| :--- | :--- | :--- | :--- | :--- |
| **1. Planner** | `src/agents/planner.py` (`PlannerAgent`) | `task: str`, optional `context` | `LLMResponse[Plan]` | Uses `generate_structured` (`temp=0.1`, `max_tokens=2500`). `Plan.validate_plan_dag` enforces unique `step_id`s, valid dependencies, no self-loops, and acyclicity via Kahn's topological sort. |
| **2. Executor** | `src/agents/executor.py` (`ExecutorAgent`) | `PlanStep`, `WorkflowState`, `critic_feedback` | `LLMResponse[StepOutput]` | Uses `build_dependency_context()` to inject only declared `step.dependencies`, runs `WebSearchTool` (`max_results=6`), attaches `SourceCitation`s, and calls `generate_structured` (`temp=0.2`, `max_tokens=4096`). |
| **3. Critic** | `src/agents/critic.py` (`CriticAgent`) | `PlanStep`, `StepOutput`, `task_objective`, `dependency_context` | `LLMResponse[CriticReview]` | Evaluates `correctness_score`, `completeness_score`, and `relevance_score` (`0.0–1.0`, `temp=0.1`, `max_tokens=600`). Enforces deterministic gate: forces `REJECT` if `min(scores) < 0.60` (`pass_threshold = 0.60`). |
| **4. Dynamic Re-Planner** | `src/agents/replanner.py` (`ReplannerAgent`) | `WorkflowState`, `failed_step_id` | `LLMResponse[Plan]` | Archives prior `plan_id` in `replan_history`, analyzes Critic rejection history, generates revised `Plan` (`temp=0.1`), and restores `StepStatus.PASSED` for steps already in `state.step_outputs`. |
| **5. Synthesizer** | `src/agents/synthesizer.py` (`SynthesizerAgent`) | `WorkflowState` | `WorkflowState` (`final_result`) | Excludes `FAILED`/`SKIPPED`/obsolete steps when `state.plan` is present, compiles Markdown (`temp=0.3`, `max_tokens=6144`), strips preambles/`[Image: ...]` placeholders, and embeds live-searched contender images. Falls back to step concatenation on error. |

---

## 4. DAG Execution, Concurrency & Bounded Recovery (`src/orchestrator/engine.py`)

```mermaid
flowchart TD
    Intake["TASK_RECEIVED"] --> Plan["PLANNING -> PLAN_READY\n(PlannerAgent + Plan.validate_plan_dag)"]
    Plan --> Wave{"get_executable_steps_batch()\nAll dependencies in completed_steps?"}
    Wave -->|"No ready steps & PENDING remain"| Deadlock["RuntimeError: Workflow deadlock -> FAILED"]
    Wave -->|"Ready batch >= 1"| Exec["EXECUTING\nasyncio.gather + asyncio.to_thread\n(ExecutorAgent + WebSearchTool)"]
    Exec --> Critic["CRITIC_REVIEW\n(CriticAgent, pass_threshold = 0.60)"]
    Critic -->|"PASS"| MarkPass["Step PASSED -> add to completed_steps"]
    Critic -->|"REJECT & retry < max_step_retries (1)"| Retry["RETRYING\nInject critique + suggested_fixes"] --> Exec
    Critic -->|"REJECT & retries exhausted"| ReplanCheck{"len(replan_history) < max_workflow_replans (1)?"}
    ReplanCheck -->|"Yes"| Replan["REPLANNING\n(ReplannerAgent preserves PASSED steps)"] --> Wave
    ReplanCheck -->|"No"| Fail["WorkflowStatus.FAILED"]
    MarkPass --> Done{"len(completed_steps) == len(plan.steps)?"}
    Done -->|"No"| Wave
    Done -->|"Yes"| Synth["SYNTHESIZING -> COMPLETED\n(SynthesizerAgent)"]
```

- **Parallel Wave Scheduling**: `OrchestrationEngine.run_parallel_async()` invokes `asyncio.gather(*(self._execute_and_audit_step_async(...) for step in batch))` and offloads synchronous LLM/search calls via `asyncio.to_thread()`.
- **Concurrency Safety**: All shared `WorkflowState` mutations (`step_outputs`, deduplicated `sources`, `critic_reviews`, `retry_counts`, `total_tokens`, `estimated_cost_usd`) are serialized with `asyncio.Lock()`.
- **Bounded Recovery**: `OrchestrationEngine.__init__` defaults to **`max_step_retries = 1`** and **`max_workflow_replans = 1`**.
- **Live SSE Wave Streaming**: `POST /api/workflows/run-stream` (`src/api/routes/workflows.py`) runs an equivalent `asyncio.gather` wave loop pushing `activity`, `step_completed`, `critic_audit_started`, `step_retry`, `replan_triggered`, `synthesis_ready`, and `workflow_completed` events to `EventSourceResponse`.

---

## 5. Gemini LLM Integration & Failover (`src/llm/`)

- `LLMGateway` (`src/llm/client.py`) normalizes requested model names and dispatches to `GeminiProvider` (`src/llm/gemini_provider.py`).
- `GeminiProvider` uses `google-genai` (`v1beta`, `timeout=25000` ms) with `SUPPORTED_GEMINI_MODELS = ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-3-flash-preview"]`.
- `_call_with_retry()` performs instant failover across candidate models on `429`/`503`/`500`/`404`/timeout errors, notifies `_MODEL_SWITCH_LISTENERS` (forwarded to SSE `model_switch` events), and falls back from `response_schema` to raw `application/json` on `400`/schema errors.

---

## 6. Authentication, RBAC & Persistence (`src/api/`)

### Supported Authentication Methods (`src/api/auth.py`)
1. **Password Registration & Login**: `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/token` using `bcrypt` password hashing.
2. **Email OTP Verification**: `POST /api/auth/send-code` and `POST /api/auth/verify-code` generating 6-digit `secrets` OTPs (10-minute expiration, 5-attempt lockout, single-use deletion, disposable mail domain rejection).
3. **Google OAuth 2.0**: `GET /api/auth/google/config`, `POST /api/auth/google` (ID token), and `POST /api/auth/google/code` (authorization code exchange) with automatic user provisioning.
4. **JWT & RBAC**: Stateless `HS256` JWT tokens (`JWT_SECRET` env var; production must override the dev fallback). **Researchers** (`user`) execute workflows and access only their own records; **Administrators** (`admin`) receive `403 Forbidden` on `POST /api/workflows/run-stream` and govern users, workflows, and `logs/user_activity.log` via `/api/admin/*`.

### Dual Database Schema (`src/api/database.py`)
`init_db()` initializes identical logical schemas on **PostgreSQL 16** (when `DATABASE_URL` is set, via `ThreadedConnectionPool(1, 10)`) and **SQLite** (`app.db` fallback for local dev/tests):

- **`users`**: `id` (`SERIAL`/`INTEGER PRIMARY KEY`), `email` (`UNIQUE NOT NULL`), `name`, `password_hash`, `role` (`'user'` | `'admin'`), `created_at`.
- **`workflows`**: `workflow_id` (`PRIMARY KEY`), `user_id` (`FOREIGN KEY -> users(id)`), `task`, `status`, `total_tokens`, `estimated_cost_usd`, `state_json`, `created_at`.
- **`verification_codes`**: `email` (`PRIMARY KEY`), `code`, `expires_at`, `attempts`, `created_at`.

---

## 7. PDF Export & Frontend Rendering

- **PDF Export (`GET /api/workflows/{workflow_id}/download?format=pdf|md|txt`)**: `src/tools/pdf_generator.py` generates ReportLab PDFs in memory with parallel `httpx` image prefetching (`2.5s` per-image timeout), `[src_...]` citation-to-index link mapping, HTML entity unescaping, single unified `Verified Sources & Evidence Citations` appendix, and a 64-entry LRU `_REPORT_PDF_CACHE` (`OrderedDict`) in `src/api/routes/workflows.py`.
- **Frontend (`frontend/`)**: Next.js 16 App Router with `research-workspace.tsx`, `AnswerBody.tsx` (interactive citation hover cards + `/api/image-proxy`), `SourcesTabContent.tsx`, `history/page.tsx` (`.PDF` export & delete), and `admin/page.tsx` (`AnswerBody` modal inspection without follow-up elements).

---

## 8. Verified Testing & Benchmark Scope

- **Backend (`python -m pytest -v -k "not live"`)**: **66 passed, 0 failed, 4 deselected** (`test_live_*` require live Gemini API access) across 13 modules.
- **Frontend (`npm --prefix frontend test`)**: **123 checks passed** across 4 Node scripts.
- **Benchmarks (`benchmarks/`)**: `benchmarks/tasks.json` defines **20 tasks across 5 categories**; `benchmarks/results.md` currently records **1 historical baseline run (`TASK-001`, `443.72s`)**. Full multi-task sequential-vs-parallel timing runs remain future work.
