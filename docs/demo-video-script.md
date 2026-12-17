# CodeMind AI — Demo Video Production Package

**Title**: CodeMind AI — Every Code Review Makes the Next One Smarter  
**Target Duration**: 3–5 minutes  
**Recording Checklist**:
- [ ] `.env` populated with valid `DATABASE_URL`, `HINDSIGHT_API_KEY`, and `GROQ_API_KEY`
- [ ] `alembic upgrade head` executed against PostgreSQL
- [ ] `python ../scripts/seed_demo.py` executed to populate **Payments Engineering Team**
- [ ] Backend running on `http://localhost:8000` (`/api/health` shows Database + Hindsight + LLM green)
- [ ] Frontend running on `http://localhost:5173` in 1920x1080 dark mode browser window
- [ ] Clean browser session (no unrelated tabs or credentials visible)

---

## Scene-by-Scene Storyboard & Narration

### Scene 1: The Problem (0:00 – 0:35)
- **Visual**: Landing Page (`/`) showing the CodeMind AI hero and architecture strip.
- **Narration**: *"Every engineering team fights the same battle: developers repeat corrected mistakes, senior reviewers explain the same conventions over and over, and generic AI code reviewers start from zero on every pull request. Most AI code reviewers can inspect your code. CodeMind AI remembers what your team learned and uses that knowledge to make future reviews smarter."*
- **Transition**: Click **Open Demo Console** -> sign in as `reviewer@payments-demo.com`.

### Scene 2: Workspace Dashboard & Isolated Hindsight Bank (0:35 – 1:10)
- **Visual**: Workspace Dashboard (`/dashboard`) showing live metrics for **Payments Engineering Team**, sidebar bank ID (`codemind-ws-...`), findings by severity chart, and Hindsight Memory Activity feed.
- **Narration**: *"Here is the Payments Engineering Team workspace. Every workspace provisions an isolated Hindsight memory bank, alongside Ruff and Bandit static analysis and PostgreSQL audit tracking."*

### Scene 3: First Code Review (1:10 – 1:55)
- **Visual**: Navigate to **Code Review** (`/review`), select `payments-api`, paste `payments_sql_concat.py` into Monaco Editor, keep **Recall Hindsight Team Memory** checked, and click **Start Intelligent Review**.
- **Narration**: *"Let's submit a Python endpoint with SQL string concatenation. CodeMind AI validates the input without executing it, runs Ruff and Bandit in a temporary sandbox, recalls relevant Hindsight memories, and returns structured findings with exact line numbers and static-analysis evidence."*

### Scene 4: Developer Feedback & Hindsight Retain (1:55 – 2:35)
- **Visual**: On **Review Results** (`/reviews/:id`), click **Accept & Retain** on the SQL finding, enter a confirmation note, check **Promote to Team DNA**, and submit. Switch briefly to **Memory Explorer** (`/memory-explorer`) showing the `RETAIN` event logged.
- **Narration**: *"When a developer accepts or corrects a finding, CodeMind AI does not just log a row in Postgres—it retains a structured engineering experience in Hindsight with repository, topic, and verification provenance."*

### Scene 5: Fresh Review & Hindsight Recall (2:35 – 3:15)
- **Visual**: Submit a fresh snippet (`payments_missing_validation.py`) in **Code Review** (`/review`). Show the **Retrieved Hindsight Memories** panel on the results page.
- **Narration**: *"Now when a new endpoint is submitted without Pydantic validation, CodeMind AI recalls the team's stored SQL and validation conventions from Hindsight before generating the review—distinguishing team-specific rules from general AI advice."*

### Scene 6: Signature Innovation — Memory Replay Lab (3:15 – 4:10)
- **Visual**: Open **Memory Replay Lab** (`/replay-lab`), select the review, and click **Run Replay Comparison**. Scroll through Mode A (Without Memory) vs Mode B (With Hindsight Memory) side-by-side and highlight the **Measured Difference Analysis**.
- **Narration**: *"To prove Hindsight's impact objectively, Memory Replay Lab runs the exact same code and static analysis through two paths using the same LLM settings: Mode A without memory, and Mode B with Hindsight memory. You can see exactly which recommendations were added, which changed, and which retrieved memories caused the improvement."*

### Scene 7: Team DNA, Conflict Detector & Real-World Value (4:10 – 4:50)
- **Visual**: Quick tour of **Team DNA** (`/team-dna`), **Conflict Detector** (`/conflicts`), **Decision Graph** (`/decision-graph`), and **Review Risk Radar** (`/risk-radar`).
- **Narration**: *"Team DNA governs rule versions, Conflict Detector catches contradictory team rules before they confuse developers, and Decision Memory Graph traces every finding back to real evidence. CodeMind AI — Every Code Review Makes the Next One Smarter."*
