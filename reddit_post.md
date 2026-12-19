# Reddit Post Draft

**Suggested Subreddits:** `r/ExperiencedDevs`, `r/Python`, `r/LLMDevs`

**Title:** I built a replay harness to diff whether persistent memory actually improves LLM code reviews (FastAPI + Ruff/Bandit + Hindsight + PostgreSQL)

---

**Article URL:** `[INSERT_ARTICLE_URL]`

---

When adding memory to an LLM code reviewer, the hardest part isn't integrating the memory SDK—it's proving that recalled engineering context actually changed a review for the better rather than just adding token cost or phrasing drift.

While building **CodeMind AI** (FastAPI, PostgreSQL, Ruff, Bandit, Groq, and Hindsight), I got tired of eyeballing outputs and wondering whether a better second review came from recalled team conventions, static analysis, or LLM variance.

So I built a side-by-side **Memory Replay Lab** (`review_orchestrator.py`) that freezes the parsed submission, Ruff/Bandit static findings, model (`openai/gpt-oss-120b`), and temperature (`0.1`), then runs two passes back-to-back:
- **Mode A (Without Memory):** Explicitly disables team memory and zeroes out convention/memory citations.
- **Mode B (With Hindsight Memory):** Recalls workspace-scoped memories (`arecall`) and active conventions, then diffs the two outputs structurally and persists the result in PostgreSQL.

Writing and testing that harness surfaced four concrete bugs I would have missed with unit tests alone:
1. **Prompt TPM overflow (`413` errors):** Dumping 26 raw Hindsight memory objects pushed Mode B over Groq's `8,000` TPM ceiling on the free tier (`9,092` tokens requested). Projecting recalled items down to `{id, type, text}` capped at 10 items / 320 chars fixed it.
2. **Self-reported provenance drift:** When Ruff and Bandit returned `0` findings on an unvalidated FastAPI `dict` endpoint (`payments_missing_validation.py`), the LLM still tagged Mode A's finding as `source_type="static_analysis"`. Relying on `is_static_verified` exposed that bug immediately in stored PostgreSQL JSON.
3. **Exact-title diffing vs. rewording:** Keying the replay diff on normalized titles caused slightly rephrased findings between Mode A and Mode B to appear as deleted + newly added instead of enriched.
4. **Windows Bandit cache stalls:** After moving virtualenvs, `bandit.exe` failed on stale launcher paths and `stevedore` stalled writing caches to `%LOCALAPPDATA%`. Invoking `sys.executable -m bandit` with an isolated per-scan `LOCALAPPDATA` temp directory resolved both.

If you're building memory-backed developer tools, separating human-gated retention (`aretain` only on explicit review feedback or Team Lead/Admin convention changes, with guardrails blocking rejections from hiding `high`/`critical` static security issues) from unverified generation made the biggest difference in keeping memory banks clean.

Full technical write-up with code snippets and architecture notes: `[INSERT_ARTICLE_URL]`

Curious how others here handle deterministic evaluation when pairing RAG/memory systems with static analysis.
