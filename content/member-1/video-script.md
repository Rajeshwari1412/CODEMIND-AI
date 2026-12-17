# Video Script — Member 1 (Backend & Hindsight Integration)

**Speaker**: `[Member 1 Name]`  
**Suggested Duration**: 60–90 seconds *(verify exact target length in the official organizer's Content Guide)*

---

**[0:00 – 0:15] Hook & Role**  
"Hi, I'm `[Member 1 Name]`. On CodeMind AI, I architected the FastAPI backend, PostgreSQL schema, static-analysis sandbox, and our persistent-memory integration with Hindsight."

**[0:15 – 0:40] Technical Walkthrough (Show `hindsight_service.py` & `review_orchestrator.py`)**  
"When a team creates a workspace, CodeMind AI provisions an isolated Hindsight bank via `acreate_bank`. When Python code or a Git diff is submitted, we never execute untrusted code—we run Ruff and Bandit in a temporary directory, call Hindsight `arecall` for relevant team history, and pass both to the LLM for structured JSON output."

**[0:40 – 1:05] Memory Reliability & Feedback**  
"The most important design rule we enforced in `memory_policy.py` is that raw AI guesses never become team rules automatically. Only verified developer feedback—accepts, corrections, and reasoned rejections—gets retained via `aretain`, and confirmed security findings can't be silently suppressed."

**[1:05 – 1:20] Closing**  
"The result is a code-review backend that genuinely learns from your team over time. CodeMind AI — Every Code Review Makes the Next One Smarter."
