# Video Script — Member 3 (QA, Security & Benchmark)

**Speaker**: `[Member 3 Name]`  
**Suggested Duration**: 60–90 seconds *(verify exact target length in the official organizer's Content Guide)*

---

**[0:00 – 0:15] Intro**  
"Hi, I'm `[Member 3 Name]`, and I led testing, security hardening, benchmarking, and deployment setup for CodeMind AI."

**[0:15 – 0:45] Security & Failure-Mode Testing (Show `test_api_scenarios.py` & `/settings`)**  
"CodeMind AI enforces strict workspace isolation so one team can never query another team's repositories or Hindsight bank. Submitted Python code is never executed—only scanned by Ruff and Bandit in an isolated temp folder—and secrets are redacted before logging or retention. Even if both Hindsight and the LLM go down, our integration tests verify the app degrades gracefully and surfaces verified static findings with clear warnings."

**[0:45 – 1:10] Benchmark & Deployment (Show `run_benchmark.py` & `docker-compose.yml`)**  
"We also built a 20-case benchmark suite comparing Mode A vs Mode B on SQL injection, secret leaks, exception handling, and clean code, alongside Docker Compose and Alembic migrations for one-command deployment."

**[1:10 – 1:20] Closing**  
"Verified engineering from end to end—CodeMind AI: Every Code Review Makes the Next One Smarter."
