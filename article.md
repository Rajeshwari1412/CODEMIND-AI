# I built a Hindsight replay harness to diff code reviews

When you add persistent memory to an LLM code reviewer, the hardest engineering problem is not wiring up the memory API. It is proving—with deterministic diffs instead of gut feel—that recalled memories actually changed a review for the better.

While building **CodeMind AI**, a Python code-review service backed by FastAPI, PostgreSQL, Ruff, Bandit, Groq, and [Hindsight](https://github.com/vectorize-io/hindsight), I kept running into a blind spot. I could send a Python endpoint through the pipeline, pull historical team context from a memory bank, and get sensible feedback.

Yet whenever a review looked better on a second pass, I had no reliable way to separate signal from noise. Did the improvement come from recalled engineering memory, from Ruff or Bandit static evidence, or simply from LLM phrasing variance?

To answer that directly in code, I built a replay harness inside `backend/app/services/review_orchestrator.py` and exposed it in a side-by-side comparison view (`MemoryReplayLabPage.tsx`). Given any submitted snippet, uploaded `.py` file, or unified Git diff, the harness:

- Runs Ruff and Bandit once on the parsed submission.
- Freezes the model (`openai/gpt-oss-120b` on Groq) and temperature (`0.1`).
- Executes two passes back-to-back: **Mode A** without memory and **Mode B** with Hindsight recall.
- Persists a structural diff of what actually changed.

Building that harness exposed a few bugs and design limitations I would have missed completely with standard unit tests.

## The Problem With Stateless Code Reviews

Static analyzers like Ruff and Bandit excel at universal, rule-based checks. In CodeMind AI, `run_static_analysis()` in `backend/app/services/code_analyzer.py` writes submitted Python code into an isolated `tempfile.TemporaryDirectory` and invokes Ruff (`--select E,F,W,B,S,BLE`) and Bandit (`-f json -q`) with `shell=False`.

Because submitted code is never imported or executed, the pipeline can safely catch concrete issues such as SQL string concatenation (`B608` / `S608`), hardcoded secrets (`B105` / `S105`), and unguarded `urllib.request.urlopen` calls (`S310`).

Stateless LLM reviewers go one step further by spotting missing validation or overly broad functions, but they reset to zero on every request. They do not know that your backend team forbids raw `dict` payloads in FastAPI routes, keeps fee math out of route handlers, or previously rejected a noisy refactoring suggestion for a documented reason.

On the other hand, blindly stuffing past chat logs into a prompt creates the opposite problem: the model can hallucinate team rules, repeat bad suggestions that happened to get retained, or override deterministic security alerts. As Vectorize outlines in [what agent memory is](https://vectorize.io/what-is-agent-memory), effective memory needs structured extraction, temporal context, and isolation rather than an uncurated dump of raw text.

## What I Built and How the Architecture Works

To keep relational truth separate from experiential memory, I split CodeMind AI across four layers:

1. **PostgreSQL (`backend/app/models/entities.py`, Alembic migrations)**: Stores 12 tables covering users, workspaces, RBAC memberships (`admin`, `reviewer`, `developer`), repositories, reviews, findings, developer feedback, `team_conventions` with `convention_versions`, `review_comparisons`, `audit_logs`, and a `memory_events` table logging every external memory operation (`bank_create`, `retain`, `recall`, `reflect`).
2. **Static Analysis & Diff Intake (`code_analyzer.py`, `diff_parser.py`)**: Validates submissions, parses unified Git diffs into post-patch Python with a `target_line_map` tracking hunk offsets (`@@ -old,count +new,count @@`), and runs Ruff and Bandit deterministically.
3. **Hindsight Persistent Memory (`hindsight_service.py`, `memory_policy.py`)**: Uses the official `hindsight-client` Python SDK (`1.3.2`) to isolate each workspace in its own memory bank (`codemind-ws-<workspace_id.hex[:16]>`) via `acreate_bank`, `aretain`, `arecall`, `areflect`, and `alist_memories`.
4. **Structured LLM Review (`llm_service.py`, `review_prompt.py`)**: Calls Groq via `AsyncGroq` (`openai/gpt-oss-120b`, `temperature=0.1`, `response_format={"type": "json_object"}`) and validates output against `LLMReviewPayload` in Pydantic.

A central invariant governs the prompt and post-processing: **static-analysis evidence, recalled memories, and LLM-generated advice are meant to stay explicitly labeled rather than merged into an undifferentiated blob.**

Every finding carries:

- `source_type` (`static_analysis`, `team_memory`, `hybrid`, or `general_ai`)
- `is_static_verified` (boolean)
- Explicit `evidence` and `memory_reference` fields
- `confidence_note` stating that confidence is an estimated score rather than a validated probability

If the LLM drops a Ruff or Bandit finding, `_ensure_static_coverage()` injects it back after generation.

## How the Hindsight Replay Harness Works

The replay harness lives in `run_memory_replay_comparison()` and is triggered via `POST /api/reviews/{review_id}/replay`. Rather than comparing two different reviews from different commits, it runs both paths back-to-back on the same parsed code and static-analysis output:

```python
# backend/app/services/review_orchestrator.py (excerpt)
parsed = parse_code_submission(code, file_name, review.submission_type)
static_report = run_static_analysis(parsed.analyzable_code, parsed.file_name)
static_dicts = _static_findings_to_dicts(static_report)

# MODE A: WITHOUT MEMORY
llm_a = await llm_service.generate_review(
    file_name=parsed.file_name,
    repository_name=repository.name,
    code=parsed.analyzable_code,
    static_findings=static_dicts,
    recalled_memories=[],
    team_conventions=[],
    use_memory=False,
)

# MODE B: WITH HINDSIGHT MEMORY
conventions = await _load_active_conventions(db, workspace.id, repository.id)
recall_res = await hindsight_service.recall_memories(
    bank_id=workspace.hindsight_bank_id,
    workspace_id=workspace.id,
    query=recall_query,
    review_id=review.id,
    db=db,
)
recalled_items = recall_res.items if recall_res.success else []

llm_b = await llm_service.generate_review(
    file_name=parsed.file_name,
    repository_name=repository.name,
    code=parsed.analyzable_code,
    static_findings=static_dicts,
    recalled_memories=recalled_items,
    team_conventions=conventions,
    use_memory=True,
)
```

In Mode A (`use_memory=False`), `build_review_user_prompt()` inserts `<MEMORY_MODE>DISABLED...</MEMORY_MODE>`, and `_normalize_finding()` forces `relevant_convention` and `memory_reference` to `None` so the baseline cannot fabricate team history.

In Mode B, `_build_recall_query()` combines the repository name, file name, Ruff/Bandit `{category}:{rule_id}` signals, and a secret-redacted 800-character code preview to query Hindsight before calling Groq with `<HINDSIGHT_RECALLED_MEMORIES>` and `<WORKSPACE_ACTIVE_CONVENTIONS>`.

Once both modes finish, `_compute_replay_diff()` diffs the two lists of findings by normalized title:

```python
# backend/app/services/review_orchestrator.py (excerpt)
def _compute_replay_diff(
    baseline_findings: List[Dict[str, Any]],
    memory_findings: List[Dict[str, Any]],
    recalled_memories: List[Dict[str, Any]],
    conventions: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Compute real differences between baseline (no-memory) and memory-aware review outputs."""
    baseline_titles = {f["title"].strip().lower(): f for f in baseline_findings}
    memory_titles = {f["title"].strip().lower(): f for f in memory_findings}
```

The diff classifies each finding into one of three buckets:

- **`recommendations_added`**: Findings whose title appears in Mode B but not Mode A, annotated with a `why_changed` note referencing the matched convention or Hindsight memory.
- **`recommendations_changed`**: Findings present in both passes where Mode B attached a `relevant_convention`, cited a `memory_reference`, shifted `severity`, or tailored `suggested_fix`.
- **`baseline_only`**: Findings present only in Mode A.

Everything is persisted as a `ReviewComparison` row in PostgreSQL—no improvement percentages are invented.

## A Practical Mode A vs Mode B Comparison

One of the demonstration files in `sample_data/payments_missing_validation.py` shows how Mode A and Mode B diverge in practice:

```python
from fastapi import APIRouter

router = APIRouter()


@router.post("/transfers")
def create_transfer(payload: dict):
    """DEMO SAMPLE: Unvalidated raw dict payload & business logic inside API route."""
    amount = payload["amount"]
    currency = payload.get("currency", "USD")
    recipient = payload["recipient_account"]
    fee = amount * 0.015
    return {
        "status": "queued",
        "recipient": recipient,
        "currency": currency,
        "net_amount": amount - fee,
    }
```

Ruff and Bandit report **zero** findings on this snippet (`ruff_raw_count: 0`, `bandit_raw_count: 0`), because accepting `payload: dict` and multiplying `amount * 0.015` inside a route is syntactically valid Python with no static security signature.

When `scripts/seed_demo.py` seeded the workspace with 5 active Team DNA conventions (including `"Validate API inputs"` and `"Keep business logic separate from API routes"`), retained an accepted SQL review into Hindsight, and ran `run_memory_replay_comparison()` on `payments_missing_validation.py`, Hindsight returned 20 recalled memories.

Inspecting the resulting `review_comparisons` row in PostgreSQL showed:

- **Mode A (Without Memory)** produced **1** LLM finding:
  - `"Missing input validation for request payload"` (`severity: "high"`, `is_static_verified: false`, `evidence: "UNVALIDATED_INPUT_ACCESS at lines 9-12"`, no convention or memory reference)
- **Mode B (With Hindsight Memory)** produced **2** LLM + memory findings:
  - `"Missing request payload validation"` (`severity: "high"`, `is_static_verified: false`, `relevant_convention: "Validate API inputs"`, `memory_reference: "55f70d05-6fe6-4d7d-8999-c9311cf0f255"`)
  - `"Business logic embedded in API route"` (`severity: "medium"`, `is_static_verified: false`, `relevant_convention: "Keep business logic separate from API routes"`, `memory_reference: "15b2cfd7-998c-4e3e-925d-780bf91f0c67"`)

Mode A missed the architectural issue completely. Mode B flagged the fee calculation embedded in the route handler and linked it directly to a recalled Hindsight memory ID.

Inspecting the raw JSON in PostgreSQL also revealed a subtle attribution bug worth calling out. Even though Ruff and Bandit produced zero findings (`is_static_verified: false`), the LLM self-labeled Mode A's finding as `source_type: "static_analysis"` with an invented evidence label (`"UNVALIDATED_INPUT_ACCESS at lines 9-12"`), and labeled both Mode B findings as `source_type: "hybrid"`.

In reality, Mode A's finding originated purely from general LLM reasoning (`general_ai`), and Mode B's findings originated from LLM + Hindsight memory/conventions (`team_memory`). They kept the wrong `source_type` tags because `_normalize_finding()` in `llm_service.py` rewrites `"team_memory"` to `"general_ai"` when `use_memory=False`, but never cross-checks `"static_analysis"` or `"hybrid"` against `is_static_verified` or the actual static-analysis report.

## Interesting Implementation Challenges and Findings

Running the replay harness and inspecting live database records surfaced four real engineering issues:

1. **Exact title matching vs. LLM rewording in `_compute_replay_diff()`**: Look closely at the `payments_missing_validation.py` output above. Mode A titled its finding `"Missing input validation for request payload"`, while Mode B titled the same issue `"Missing request payload validation"`. Because `_compute_replay_diff()` keys by `f["title"].strip().lower()`, those two strings did not match. As a result, `comparison_summary` recorded `recommendations_added_count: 2`, `recommendations_changed_count: 0`, and `baseline_only: [{"title": "Missing input validation for request payload", "severity": "high"}]`. Exact title matching is transparent and debuggable, but aligning findings by `(file_name, line_number, category)` or text similarity is needed so rephrased findings are classified as tailored rather than deleted-and-added.
2. **Groq model transitions and the `8000 TPM` ceiling**: Earlier configuration and documentation targeted `llama-3.3-70b-versatile` before switching `.env.example` and `config.py` to `openai/gpt-oss-120b`. Under Groq's on-demand free tier, `openai/gpt-oss-120b` enforces an `8000` tokens-per-minute limit—a constraint directly visible in a second persisted `review_comparisons` row (`payments_hardcoded_config.py`), where Mode B's prompt with 26 recalled memories hit an HTTP `413` (`Limit 8000, Requested 9092`) and fell back cleanly to static findings plus convention matching. That same `8000 TPM` ceiling makes running the full 20-case benchmark (`scripts/run_benchmark.py`, which executes 40 sequential Mode A / Mode B LLM calls with 2-second pauses) impractical on the free tier without larger delays or a higher-quota tier.
3. **Alembic URL interpolation and Hindsight client cleanup**: Passing a database URL directly through `config.set_main_option()` triggers `configparser` `%` interpolation errors whenever a URL-encoded password contains `%` (such as `%23` for `#`). To avoid that trap, `backend/migrations/env.py` passes `settings.DATABASE_URL_SYNC` straight to `create_engine()`. Likewise, `hindsight_client.Hindsight` exposes `aclose()` rather than async context-manager hooks (`__aenter__`/`__aexit__`), so every call in `hindsight_service.py` wraps client creation in `try ... finally: await client.aclose()`.
4. **False convention conflicts**: In `backend/app/services/convention_service.py`, `_detect_rule_contradiction()` compares convention pairs using opposing directive word sets (`OPPOSING_PAIRS`). On the 5 seeded demo conventions, requiring at least 1 overlapping non-stop-word token still flagged **3** false-positive pairs (and removing the overlap guard flagged **6**). Adding `STOP_DIRECTIVE_WORDS` filtering and requiring at least two overlapping domain tokens (`len(overlap) < 2`) cut conflicts on the demo workspace down to **1** remaining pair (`"Keep business logic separate from API routes"` vs. `"Validate API inputs"`, which still overlap on `"api"` and `"inputs"`).

## How I Integrated Hindsight Into the Application

Guided by the [Hindsight documentation](https://hindsight.vectorize.io/), I built `HindsightService` around four primitives—**bank creation, retain, recall, and reflect**—alongside `list_memories()` for the Memory Explorer UI:

- **Workspace-scoped banks (`acreate_bank`)**: Every workspace provisions `codemind-ws-<workspace_id.hex[:16]>` with `disposition_skepticism=4`, `disposition_literalism=4`, `disposition_empathy=3`, `enable_observations=True`, and custom `retain_mission` and `reflect_mission` prompts.
- **Policy-gated retention (`aretain`)**: Raw AI findings are never retained automatically. Only human feedback (`accepted`, `corrected`, `rejected` with reason) or approved/superseded conventions call `aretain()`.
- **Multi-strategy retrieval (`arecall`)**: Queries run with `budget="mid"` and `max_tokens=1800` before every memory-aware review and Mode B replay.
- **Synthesis (`areflect`) and listing (`alist_memories`)**: Power `/api/memory/insights` and `/api/memory/list` in the Memory Explorer, explicitly annotated so synthesized reflections complement rather than replace factual PostgreSQL feedback records.

`backend/app/services/memory_policy.py` enforces the guardrails around what gets retained and what a rejection can override:

```python
# backend/app/services/memory_policy.py (excerpt)
def can_rejection_override_static_security(
    is_static_verified: bool,
    category: str,
    severity: str,
) -> bool:
    """
    A developer rejection preserves the reason, but must not automatically invalidate
    an objectively confirmed static-analysis security vulnerability (high/critical).
    """
    if is_static_verified and category == "security" and severity in ("critical", "high"):
        return False
    return True
```

Before any text reaches `aretain()`, `build_retain_payload()` runs `redact_secrets()` to strip API keys, bearer tokens, and database passwords. It also attaches string-valued metadata (`workspace_id`, `workspace_name`, `repository`, `topic`, `source`, `verification_status`, `timestamp`, plus `feedback_decision`, `review_id`, and `finding_id` when present) alongside repository, topic, status, and decision tags.

If Hindsight or Groq is unreachable or unconfigured, `HindsightService` logs a `MemoryEvent` with `status="skipped"` or `"failed"`, marks the review `completed_degraded`, surfaces a clear warning, and falls back to Ruff and Bandit static findings without faking memory recall.

## Engineering Lessons

1. **Structural diffing beats eyeball demos, even when your diff heuristic is imperfect.** Seeing `_compute_replay_diff()` split a rephrased validation finding into `baseline_only` and `recommendations_added`—and seeing the database expose a misattributed `source_type`—immediately proved why inspecting persisted outputs matters.
2. **Validate LLM provenance tags against deterministic state.** `_normalize_finding()` stripped memory fields in Mode A, yet trusted the model's `source_type` claim. Any finding where `is_static_verified` is `False` should never survive post-processing labeled as `static_analysis`.
3. **Anchor memory-augmented reviews with deterministic static tools.** Running Ruff and Bandit before and after the LLM pass guarantees security rules survive prompt shifts and makes Mode A vs. Mode B comparisons honest.
4. **Separate generation from retention.** Keeping unverified AI findings out of `aretain()` and blocking developer rejections from suppressing `high`/`critical` static security findings prevents memory poisoning over time.
5. **Test against real provider and environment quirks early.** Fast mocked checks in the 12-test `pytest` suite and 3-test `vitest` suite cover workspace isolation, diff line mapping, and outage fallbacks quickly, while live runs caught the `8000 TPM` rate limit, Alembic's `%` interpolation trap, and environment-specific Bandit subprocess issues.

## Conclusion

Persistent memory only earns trust when you can inspect how it changed an output. Pairing Ruff and Bandit for grounded evidence, PostgreSQL for auditability, Hindsight for workspace recall and retention, and a replay harness running Mode A and Mode B over identical inputs turns "our reviewer remembers conventions" into a concrete diff.

The implementation still has clear room to grow: enforcing `is_static_verified` consistency in `_normalize_finding()`, replacing exact-title matching in `_compute_replay_diff()` with line-and-semantic matching, and pacing multi-case benchmarks under low-TPM LLM quotas. Even with those limitations, building the replay harness early made every design decision—and every remaining bug—concrete and verifiable.
