# CodeMind AI System Architecture

![CodeMind AI System Architecture](assets/codemind-architecture.svg)

## Mermaid Component Flow

```mermaid
flowchart TD
    FE["React + TypeScript Frontend<br/>(Code Review, Replay Lab, Team DNA, Memory Explorer, Admin Users)"]
    API["FastAPI Backend + 4-Role RBAC<br/>(Auth, Reviews, Feedback, Team DNA, Memory, Analytics, Admin)"]
    ORCH["Review Orchestrator & Replay Harness<br/>(Mode A Baseline vs Mode B Memory-Aware)"]
    SA["Ruff & Bandit Static Analysis<br/>(Non-executing TempDir, shell=False)"]
    GROQ["Groq LLM<br/>(openai/gpt-oss-120b, JSON Schema)"]
    HS["Hindsight Memory System<br/>(acreate_bank, aretain, arecall, areflect)"]
    PG[("PostgreSQL Database<br/>(21 Tables via Alembic)")]

    FE -->|"HTTPS /api/* + Cookie/CSRF"| API
    API -->|"auth, RBAC & audit_logs"| PG
    API --> ORCH
    ORCH -->|"static findings"| SA
    ORCH -->|"arecall(bank_id, query)"| HS
    ORCH -->|"compact prompt"| GROQ
    API -->|"human-gated feedback / conventions"| HS
    ORCH -->|"reviews, findings, comparisons, memory_events"| PG
```

## Source-of-Truth Mapping

| Layer | Implementation Files | Responsibility |
| --- | --- | --- |
| Frontend | `frontend/src/App.tsx`, `frontend/src/layouts/DashboardLayout.tsx`, `frontend/src/pages/*` | Protected routes, role-aware UI controls, Monaco review editor, Replay Lab diff views |
| API & Auth | `backend/app/main.py`, `backend/app/api/deps.py`, `backend/app/api/routes/*`, `backend/app/services/rbac_service.py` | Cookie/Bearer auth, CSRF checks, rate limiting, 4-role RBAC (`admin`, `team_lead`, `developer`, `viewer`) |
| Orchestration | `backend/app/services/review_orchestrator.py`, `diff_parser.py`, `feedback_processor.py`, `convention_service.py` | Intake, diff hunk line mapping, Mode A/B replay, static coverage repair, conflict checks |
| Static Analysis | `backend/app/services/code_analyzer.py` | Isolated temporary directory execution of Ruff (`E,F,W,B,S,BLE`) and Bandit (`-f json -q`) |
| LLM Synthesis | `backend/app/services/llm_service.py`, `backend/app/prompts/review_prompt.py` | Groq `AsyncGroq` JSON generation with prompt compaction (`10` items / `320` chars) |
| Agent Memory | `backend/app/services/hindsight_service.py`, `backend/app/services/memory_policy.py` | Workspace-isolated banks (`codemind-ws-*`), secret redaction, human-only retain policy, outage fallback |
| Database | `backend/app/models/entities.py`, `backend/migrations/versions/*` | 21 PostgreSQL tables covering relational audit truth, token hashes, reviews, comparisons, and `memory_events` |
