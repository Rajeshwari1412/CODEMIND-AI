# CodeMind AI — 3.5-Minute Technical Walkthrough Script

**Target Duration:** ~3.5 minutes (approx. 500 spoken words)  
**Setup Before Recording:** Start backend (`127.0.0.1:8000`) and frontend (`localhost:5173`), sign in with an Admin or Developer account on a workspace with active conventions and recalled memories.

---

## 0:00 – 0:35 | Hook & Problem
**Screen:** Workspace Dashboard (`/dashboard`)

> "Static analyzers like Ruff and Bandit are great at catching syntax errors and security signatures, and stateless LLMs can spot missing validation. But stateless reviewers reset to zero on every pull request—they don't know your team's API conventions or rules you rejected last week.
> 
> In CodeMind AI, I wired FastAPI, Ruff, Bandit, Groq, PostgreSQL, and Hindsight persistent memory together—and then built a replay harness so I could prove, with an actual diff, what changed when memory was turned on."

---

## 0:35 – 1:15 | Architecture & Grounded Code Review
**Screen:** Show [docs/assets/codemind-architecture.svg](docs/assets/codemind-architecture.svg), then switch to **Code Review** (`/review`) and submit a Python snippet containing SQL string concatenation (e.g., `SELECT * FROM invoices WHERE customer_id = '` + `customer_id`).

> "Everything flows through four isolated layers: a React frontend with role-based route guards, a FastAPI gateway enforcing four-role RBAC, an orchestrator running Ruff and Bandit inside a non-executing temporary directory, and separate storage in PostgreSQL and Hindsight workspace banks.
> 
> On this snippet, Ruff and Bandit catch the SQL injection deterministically before the LLM runs. Even if the model rewrites findings, post-processing verifies static coverage and keeps static-analysis evidence explicitly separate from AI or memory advice."

---

## 1:15 – 2:10 | Human-Gated Memory in Memory Explorer
**Screen:** Open **Review Results** feedback panel -> then open **Memory Explorer** (`/memory-explorer`).

> "Raw AI findings are never stored into Hindsight automatically. Memory updates only happen when an engineer accepts, corrects, or rejects a finding—and our policy layer blocks a rejection from silencing confirmed high or critical static security alerts.
> 
> Here in Memory Explorer, every workspace uses its own isolated Hindsight bank (`codemind-ws-...`). We can inspect stored experience units, run semantic `arecall` queries, synthesize patterns with `areflect`, and audit every Hindsight operation in PostgreSQL's `memory_events` table."

---

## 2:10 – 3:10 | Mode A vs. Mode B in Memory Replay Lab
**Screen:** Open **Memory Replay Lab** (`/replay-lab`), select `payments_missing_validation.py`, and show the Mode A vs. Mode B comparison.

> "To measure whether memory actually helps, Memory Replay Lab runs Mode A—memory disabled—and Mode B—Hindsight recall enabled—back-to-back on identical code, static evidence, model, and temperature.
> 
> On this FastAPI transfer handler, Ruff and Bandit report zero findings. Mode A flags missing input validation. Mode B catches the validation gap *and* flags transaction fee logic embedded inside the route handler, citing the workspace's active convention and recalled Hindsight memory ID."

---

## 3:10 – 3:35 | Lessons & Wrap-Up
**Screen:** Quick view of `review_prompt.py` (`_compact_memories_for_prompt`) or closing Dashboard view.

> "Building the replay harness forced two big fixes: compacting recalled Hindsight items to stay under Groq's 8,000 tokens-per-minute ceiling, and validating provenance tags against deterministic state rather than trusting LLM labels. Full code and write-up are linked below."
