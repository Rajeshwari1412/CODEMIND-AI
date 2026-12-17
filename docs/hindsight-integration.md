# Hindsight Persistent Memory Integration in CodeMind AI

## 1. Why Hindsight Is Essential to CodeMind AI

Generic AI code reviewers are stateless: every review starts from zero, ignoring team-specific coding standards, past accepted feedback, rejected false positives, and verified fixes.

**Hindsight** (by Vectorize) is the core persistent-memory engine of CodeMind AI. Rather than building a fragile DIY vector store, CodeMind AI uses the official `hindsight-client` SDK (`1.3.2`) to give each engineering workspace an isolated, structured, disposition-aware memory bank supporting **bank creation**, **retain**, **recall**, and **reflect**.

---

## 2. Architecture: Hindsight vs Application Layer

```mermaid
flowchart TB
    subgraph AppLayer["CodeMind AI Application Layer (PostgreSQL + FastAPI)"]
        Auth["Auth & RBAC (Admin/Reviewer/Developer)"]
        SA["Ruff & Bandit Static Analyzer"]
        PG["PostgreSQL (Users, Reviews, Findings, Feedback, AuditLogs, MemoryEvents)"]
        Replay["Memory Replay Lab Diff Engine"]
        Gov["Team DNA & Conflict Detector"]
    end

    subgraph HindsightLayer["Hindsight Persistent Memory Engine (hindsight-client SDK)"]
        Bank["Isolated Bank: codemind-ws-<id>"]
        Retain["aretain() — Fact & Experience Extraction"]
        Recall["arecall() — TEMPR Multi-Strategy Search"]
        Reflect["areflect() — Cross-Memory Synthesis"]
    end

    Auth --> Bank
    SA --> Recall
    Recall --> Replay
    PG --> Retain
    Bank --> Retain
    Bank --> Recall
    Bank --> Reflect
    Reflect --> Gov
```

| Responsibility | Handled By |
|---|---|
| Users, JWT auth, RBAC, repositories, audit logs, static-analysis evidence, review history | **PostgreSQL** (`backend/app/models/entities.py`) |
| Isolated team memory bank creation, semantic/keyword/graph/temporal retention, recall, and synthesis | **Hindsight** (`backend/app/services/hindsight_service.py`) |
| Memory governance rules (preventing unverified AI suggestions or security rejections from corrupting rules) | **Memory Policy** (`backend/app/services/memory_policy.py`) |

---

## 3. What CodeMind AI Remembers

Each workspace bank (`codemind-ws-<workspace_id[:16]>`) preserves:
- **Active Team Coding Conventions** (e.g., parameterized SQL, Pydantic validation, centralized exception handling).
- **Accepted Review Lessons** (with provenance `source="developer_accepted"` and verification status).
- **Rejected Recommendations** (with developer reason; never treated as a blanket override for confirmed static security issues).
- **Developer-Corrected Guidance** (preserving both original finding and corrected team pattern).
- **Superseded Rules** (marking older conventions as superseded when Team DNA evolves).

---

## 4. Exact SDK Operations Implemented

Implemented in `backend/app/services/hindsight_service.py` using `hindsight_client.Hindsight`:

### A. Memory Bank Provisioning (`acreate_bank`)
When a user creates a workspace (`POST /api/workspaces`), `HindsightService.ensure_bank()` calls:
- `client.acreate_bank(bank_id=..., name=..., mission=..., disposition_skepticism=4, disposition_literalism=4, disposition_empathy=3, enable_observations=True, retain_mission=..., reflect_mission=...)`
- High skepticism (`4/5`) and literalism (`4/5`) keep engineering rules accurate without hallucinating unconfirmed conventions.

### B. Retain (`aretain`)
Triggered by `submit_finding_feedback()` (`POST /api/feedback`), convention approval/supersession (`PATCH /api/team-dna/conventions/{id}`), or manual retain (`POST /api/memory/retain`).
- `memory_policy.build_retain_payload()` redacts secrets and builds string-only metadata (`workspace_id`, `repository`, `review_id`, `finding_id`, `topic`, `feedback_decision`, `source`, `verification_status`, `timestamp`) plus tags (`repo:...`, `topic:...`, `status:...`, `decision:...`).
- **Policy guard**: Raw unverified LLM suggestions are **never** automatically retained as team rules.

### C. Recall (`arecall`)
Before every memory-aware review (`execute_review_pipeline(..., use_memory=True)`):
- `review_orchestrator._build_recall_query()` combines the repository name, file name, Ruff/Bandit static-analysis signals, and redacted code excerpt.
- Calls `client.arecall(bank_id=..., query=..., budget="mid", max_tokens=1800)`.
- Retrieved memories are passed into the LLM prompt inside `<HINDSIGHT_RECALLED_MEMORIES>` and returned in `review.recalled_memories` so the UI clearly separates team-history findings from general AI advice.

### D. Reflect (`areflect`)
On the Memory Explorer (`POST /api/memory/reflect` and `GET /api/memory/insights`):
- Calls `client.areflect(bank_id=..., query=..., budget="low", include_facts=True)` to synthesize recurring issues, accepted conventions, rejected suggestions, and emerging patterns.
- Explicitly documented in API responses (`note: "Reflect insights complement — never replace — factual review and feedback records."`).

---

## 5. Workspace Isolation & Reliability

1. **Strict Workspace Isolation**: Bank IDs are generated server-side via `build_workspace_bank_id(workspace_id)`. Users cannot supply arbitrary `bank_id` values; every route verifies `WorkspaceMember` membership first.
2. **Graceful Degradation**: Every Hindsight call checks `settings.is_hindsight_configured` and wraps network calls in `try/except/finally: await client.aclose()`.
   - If Hindsight is unconfigured or unreachable, `MemoryEvent` logs `status="skipped"` or `"failed"`, `review.memory_status` is set to `"unavailable"`, a clear warning is surfaced in the UI, and the review continues honestly as a memory-free review.
   - CodeMind AI **never** claims memory was retrieved or retained when Hindsight fails.
3. **Security Rejection Guard**: `can_rejection_override_static_security()` ensures rejecting a confirmed Bandit/Ruff high/critical security finding records the developer's reason and sets `confirmation_requested=True`, rather than disabling security detection.

---

## 6. How Memory Replay Lab Proves Hindsight Value

In `POST /api/reviews/{review_id}/replay` (`run_memory_replay_comparison()`):
1. **Mode A (Without Memory)** runs Ruff/Bandit + LLM with `recalled_memories=[]` and `team_conventions=[]`.
2. **Mode B (With Hindsight Memory)** runs the exact same Ruff/Bandit + `hindsight_service.recall_memories()` + active Team DNA + LLM using the same model and temperature.
3. `_compute_replay_diff()` calculates real differences from the two actual JSON outputs (`recommendations_added`, `recommendations_changed`, `team_aligned_recommendations_count`, `recalled_memories_count`).

---

## 7. Verification Status (Observed in Workspace)

- Unit and integration tests in `backend/tests/integration/test_api_scenarios.py` and `backend/tests/e2e/test_analytics_and_health.py` verify the SDK wrapper boundaries, `MemoryEvent` logging, workspace isolation, and outage fallback behavior.
- Live Hindsight Cloud calls require setting a valid `HINDSIGHT_API_KEY` in `.env` (see `.env.example`) and running `scripts/seed_demo.py` to capture live retain/recall/reflect logs from your Hindsight instance.
