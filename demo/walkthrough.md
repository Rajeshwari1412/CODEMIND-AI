# CodeMind AI — Live Judging Demo Walkthrough (5 Minutes)

## 1. Prerequisites & Environment Check

Ensure `.env` at the repository root contains:
- `DATABASE_URL` and `DATABASE_URL_SYNC` pointing to your running PostgreSQL 16 database
- `HINDSIGHT_API_KEY` (for Hindsight Cloud `https://api.hindsight.vectorize.io`) or a running self-hosted Hindsight server URL
- `GROQ_API_KEY` (for `llama-3.3-70b-versatile`)

## 2. Launch Commands

```bash
# Terminal 1: Database Migration, Demo Seed & Backend API
cd backend
.venv\Scripts\activate
alembic upgrade head
python ../scripts/seed_demo.py
uvicorn app.main:app --host 0.0.0.0 --port 8000

# Terminal 2: Frontend App
cd frontend
npm run dev
```

Verify health before judging starts:
```bash
curl http://localhost:8000/api/health
```
Confirm `database_connected: true`, `hindsight_configured: true`, and `llm_configured: true`.

## 3. Demo Accounts (Seeded Demo Data)

| Role | Email | Password |
|---|---|---|
| Admin | `admin@payments-demo.com` | `DemoPass123!` |
| Reviewer | `reviewer@payments-demo.com` | `DemoPass123!` |
| Developer | `dev@payments-demo.com` | `DemoPass123!` |

Workspace: **Payments Engineering Team**  
Repository: **payments-api**

## 4. Five-Minute Step-by-Step Walkthrough

1. **Dashboard (`/dashboard`)**: Point out real PostgreSQL KPIs, severity breakdown, and Hindsight memory activity.
2. **Code Review (`/review`)**: Paste `sample_data/payments_sql_concat.py` or `sample_data/payments_hardcoded_config.py`, enable **Recall Hindsight Team Memory**, and submit.
3. **Review Results & Feedback (`/reviews/:id`)**: Inspect Ruff/Bandit evidence, recalled Hindsight memories, and click **Accept & Retain** (or **Correct Guidance**).
4. **Memory Explorer (`/memory-explorer`)**: Verify the live `RETAIN` event, run a `Recall` query, and click **Run Reflect** to synthesize team insights.
5. **Memory Replay Lab (`/replay-lab`)**: Run **Replay Comparison** on `payments_missing_validation.py` to demonstrate Mode A (stateless) vs Mode B (Hindsight memory-aware) side by side.
6. **Team DNA & Conflict Detector (`/team-dna`, `/conflicts`)**: Show versioned conventions and human-confirmed conflict resolution.

## 5. Troubleshooting & Backup Local Setup

- **PostgreSQL Connection Error**: Verify PostgreSQL 16 is running and `DATABASE_URL` password matches `.env`, or run `docker compose up -d postgres`.
- **Hindsight Outage During Live Demo**: CodeMind AI automatically displays a clear warning banner and falls back to memory-free review without crashing or faking memory.
- **Groq Rate Limit / Offline Backup**: CodeMind AI surfaces verified Ruff + Bandit findings with `llm_status="error"` and a transparent warning banner.
