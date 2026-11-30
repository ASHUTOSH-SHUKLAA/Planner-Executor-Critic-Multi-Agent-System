# Synora: Autonomous Multi-Agent Deep Research Platform

> **An Observable, DAG-Scheduled Five-Agent Research Platform**  
> Decomposes complex research objectives into Directed Acyclic Graphs (DAGs), gathers live web evidence with citations, enforces 3-axis Critic quality gating with bounded recovery, and synthesizes structured reports with on-the-fly PDF export.

[![Next.js 16](https://img.shields.io/badge/Frontend-Next.js_16-black?style=for-the-badge&logo=next.js&logoColor=white)](frontend/)
[![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](src/api/main.py)
[![Google Gemini](https://img.shields.io/badge/LLM-Google_Gemini-4285F4?style=for-the-badge&logo=google&logoColor=white)](src/llm/gemini_provider.py)
[![PostgreSQL / SQLite](https://img.shields.io/badge/Database-Postgres_16_%2F_SQLite-336791?style=for-the-badge&logo=postgresql&logoColor=white)](src/api/database.py)
[![Backend Tests](https://img.shields.io/badge/Pytest-65_Offline_Passed_%2B_4_Live-brightgreen?style=for-the-badge&logo=pytest&logoColor=white)](tests/)
[![Frontend Checks](https://img.shields.io/badge/Frontend_Checks-123_Passed-brightgreen?style=for-the-badge&logo=node.js&logoColor=white)](frontend/scripts/)

---

## Problem Statement

Single-prompt LLM research workflows suffer from context window saturation, hallucinated citations, linear execution bottlenecks, and lack of intermediate verification. **Synora** addresses these failure modes by coordinating five specialized agents over a shared `WorkflowState` DAG with live search grounding, bounded Critic/Replanner recovery, and real-time Server-Sent Events (SSE) observability.

---

## Five-Agent Architecture

Synora coordinates five core agents implemented in `src/agents/` (supported by `domain_classifier.py` and `follow_up_agent.py`):

1. **Planner Agent (`src/agents/planner.py`)**: Decomposes the user's natural-language objective into a `Plan` of `PlanStep` nodes with `dependencies`, `requires_research`, and `search_query` fields.
2. **Executor Agent (`src/agents/executor.py`)**: Executes each step with scoped ancestor dependency context (`build_dependency_context()`), queries live web search (`WebSearchTool`), extracts `SourceCitation` records, and produces a structured `StepOutput`.
3. **Critic Agent (`src/agents/critic.py`)**: Audits each `StepOutput` across three `0.0–1.0` dimensions—**Correctness**, **Completeness**, and **Relevance**—and deterministically forces `REJECT` if `min(scores) < 0.60` (`pass_threshold = 0.60`).
4. **Dynamic Replanner Agent (`src/agents/replanner.py`)**: Restructures the remaining DAG when a step exhausts its retry budget (`max_step_retries = 1`, `max_workflow_replans = 1`), preserving already `PASSED` step outputs.
5. **Synthesizer Agent (`src/agents/synthesizer.py`)**: Compiles step deliverables and verified sources into a structured Markdown report and enriches numbered contenders with live-searched imagery (`src/tools/image_search.py`).

---

## Architecture Diagram

```mermaid
flowchart TD
    UI["Next.js 16 Frontend\n(Research Workspace, History, Admin)"] -->|JWT / HTTPS| API["FastAPI Backend\n(/api/workflows/run-stream SSE)"]
    API --> Planner["1. PlannerAgent\n(Plan & PlanStep DAG)"]
    Planner --> Wave["Topological Wave Scheduler\n(get_executable_steps_batch)"]
    Wave -->|asyncio.gather + asyncio.to_thread| Executor["2. ExecutorAgent\n(Serper / DuckDuckGo Search)"]
    Executor --> Critic["3. CriticAgent\n(Correctness, Completeness, Relevance >= 0.60)"]
    Critic -->|PASS| Wave
    Critic -->|REJECT, retry < 1| Executor
    Critic -->|REJECT, retries exhausted & replans < 1| Replanner["4. ReplannerAgent\n(Preserves PASSED steps)"]
    Replanner --> Wave
    Wave -->|All Steps PASSED| Synthesizer["5. SynthesizerAgent\n(Report + Verified Citations + Images)"]
    Synthesizer --> DB[("PostgreSQL 16 / SQLite")]
    API --> PDF["ReportLab PDF Generator\n(/api/workflows/{id}/download?format=pdf)"]
    API -.->|Optional| Redis["Redis Queue & Pub/Sub\n(src/queue/)"]
```

---

## Key Platform Capabilities

- **DAG Wave Concurrency**: `OrchestrationEngine.run_parallel_async()` (`src/orchestrator/engine.py`) identifies ready steps via `get_executable_steps_batch()` and runs independent steps concurrently with `asyncio.gather()`, offloading blocking I/O via `asyncio.to_thread()` and guarding shared `WorkflowState` writes with `asyncio.Lock()`.
- **Gemini Model Failover**: `GeminiProvider` (`src/llm/gemini_provider.py`) integrates with `google-genai` (`v1beta`, `25s` timeout) and automatically fails over across `gemini-3.5-flash-lite`, `gemini-3.5-flash`, and `gemini-3-flash-preview` on `429`/`503`/`500`/`404`/timeout errors, plus schema-mode fallback on `400` errors.
- **Web Search & Citations**: `WebSearchTool` (`src/tools/search.py`) queries Serper (`SERPER_API_KEY`, `gl="in"`) as primary when configured and falls back to DuckDuckGo Lite / HTML. Inline `[src_...]` tokens resolve to interactive citation popovers in `AnswerBody.tsx` and clickable numbered references in PDFs.
- **Auth & Role Governance**: `src/api/auth.py` supports password login (`bcrypt`), 6-digit email OTP verification, and Google OAuth 2.0 (`JWT` via PyJWT), enforcing role separation between **Researchers** (`user`) and **Administrators** (`admin`).
- **On-the-Fly PDF Export**: `src/tools/pdf_generator.py` builds publication-style PDFs in memory using ReportLab with parallel image prefetching, table formatting, and verified source appendices.
- **Dual Persistence & Optional Queueing**: Uses PostgreSQL (`DATABASE_URL`) in production with automatic SQLite (`app.db`) fallback locally (`src/api/database.py`), and optional Redis job dispatch (`src/queue/manager.py`, `src/queue/worker.py`).

---

## Repository Structure

```text
OJTProject/
├── README.md
├── ARCHITECTURE.md
├── Enterprise_MultiAgent_Orchestrator_PRD_v2.0.md
├── requirements.txt
├── Dockerfile
├── render.yaml
├── pytest.ini
├── .env.example
├── .github/workflows/ci-cd.yml
├── src/
│   ├── agents/          # planner.py, executor.py, critic.py, replanner.py, synthesizer.py, domain_classifier.py, follow_up_agent.py
│   ├── orchestrator/    # engine.py (OrchestrationEngine)
│   ├── llm/             # base.py, client.py (LLMGateway), gemini_provider.py (GeminiProvider)
│   ├── models/          # schemas.py (Plan, PlanStep, StepOutput, CriticReview, WorkflowState)
│   ├── tools/           # search.py, image_search.py, pdf_generator.py, scraper.py, registry.py, base.py
│   ├── queue/           # manager.py, worker.py (optional Redis queue & worker)
│   └── api/             # main.py, auth.py, database.py, audit_logger.py, email_service.py, routes/{workflows.py,admin.py}
├── frontend/            # Next.js 16 + React 19 + Tailwind CSS v4 (src/app/, src/components/, src/lib/, scripts/)
├── tests/               # 13 pytest modules (69 collected tests)
└── benchmarks/          # run_benchmarks.py, tasks.json (20 tasks across 5 categories), results.md
```

---

## Installation & Execution

### Prerequisites
- Python 3.11+
- Node.js 18+ and `npm`
- `GEMINI_API_KEY` (and optional `SERPER_API_KEY`, `DATABASE_URL`, `REDIS_URL`, `GOOGLE_CLIENT_ID`, `JWT_SECRET`)

### Backend
```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
# Copy .env.example to .env and configure GEMINI_API_KEY and JWT_SECRET
uvicorn src.api.main:app --host 0.0.0.0 --port 8000 --reload
```
API docs: `http://localhost:8000/docs` | Health check: `http://localhost:8000/api/health`

### Frontend
```powershell
npm --prefix frontend install
npm --prefix frontend run dev
```
Web UI: `http://localhost:3000`

---

## Automated Testing

- **Backend (Offline Suite)**:
  ```powershell
  python -m pytest -v -k "not live"
  ```
  Verified result: **65 passed, 0 failed, 4 deselected** (`test_live_*` tests require outbound Gemini API access) across 13 test modules in `tests/`.
- **Frontend Verification Scripts**:
  ```powershell
  npm --prefix frontend test
  ```
  Verified result: **123 checks passed** (`test-home-refinement.mjs`: 33, `test-pipeline-stage.mjs`: 33, `test-research-view-model.mjs`: 24, `test-typography.mjs`: 33).

---

## Known Limitations & Future Scope

- **DAG Cycle Detection**: `Plan.validate_plan_dag` checks duplicate IDs, unknown dependencies, and self-loops; multi-node cycles are caught at runtime via deadlock detection rather than schema validation. Adding topological/DFS validation in `Plan.validate_plan_dag` is planned.
- **Benchmark Coverage**: `benchmarks/tasks.json` defines 20 tasks across 5 categories, while `benchmarks/results.md` currently records only `TASK-001` (`443.72s`). Full sequential-vs-parallel multi-task benchmarking remains future work.
- **PDF Cache Bounding**: `_REPORT_PDF_CACHE` in `src/api/routes/workflows.py` is an unbounded in-memory dictionary; adding an LRU limit or Redis-backed cache is planned.
- **Synthesizer Step Filtering**: Filtering `state.step_outputs` strictly to `PASSED` step IDs in `state.plan.steps` after replanning is planned.
