import pytest

from app.core.logging_config import redact_secrets
from app.services.code_analyzer import run_static_analysis
from app.services.diff_parser import parse_code_submission, validate_submission_content
from app.services.llm_service import LLMReviewPayload, _extract_json_block
from app.services.memory_policy import (
    build_retain_payload,
    build_workspace_bank_id,
    can_rejection_override_static_security,
)
import uuid


def test_secret_redaction():
    raw = "token=gsk_1234567890abcdef and postgresql+asyncpg://postgres:mysecretpass@localhost:5432/db"
    redacted = redact_secrets(raw)
    assert "gsk_1234567890abcdef" not in redacted
    assert "mysecretpass" not in redacted
    assert "[REDACTED_SECRET]" in redacted


def test_validate_submission_rejects_non_python_upload():
    with pytest.raises(ValueError, match="Only Python"):
        validate_submission_content("print('hi')", "malware.exe", "upload")


def test_validate_submission_rejects_empty():
    with pytest.raises(ValueError, match="empty"):
        validate_submission_content("   \n  ", "app.py", "snippet")


def test_diff_parser_extracts_added_lines():
    diff = """diff --git a/routes/pay.py b/routes/pay.py
--- a/routes/pay.py
+++ b/routes/pay.py
@@ -1,2 +1,3 @@
 def calc(a):
-    return a
+    import os
+    return eval(a)
"""
    parsed = parse_code_submission(diff, "fallback.py", "diff")
    assert parsed.file_name == "routes/pay.py"
    assert "eval(a)" in parsed.analyzable_code
    assert len(parsed.changed_lines) >= 2


def test_ruff_and_bandit_static_analysis():
    code = (
        "import os\n"
        "def run_q(user_id):\n"
        "    sql = \"SELECT * FROM accounts WHERE id = '\" + user_id + \"'\"\n"
        "    return sql\n"
    )
    report = run_static_analysis(code, "accounts.py")
    assert report.ruff_status == "ok"
    assert report.bandit_status == "ok"
    tools = {f.tool for f in report.findings}
    rules = {f.rule_id for f in report.findings}
    assert "ruff" in tools
    assert "bandit" in tools
    assert "F401" in rules or "S608" in rules
    assert "B608" in rules


def test_llm_structured_json_extraction_and_validation():
    raw = """```json
    {
      "summary": "Found SQL injection risk.",
      "findings": [
        {
          "title": "Parameterized SQL required",
          "severity": "high",
          "category": "security",
          "file_name": "app.py",
          "line_number": 3,
          "explanation": "String concatenation enables SQL injection.",
          "suggested_fix": "Use ? placeholders.",
          "evidence": "bandit[B608]",
          "relevant_convention": "Always use parameterized SQL",
          "memory_reference": "mem-1",
          "source_type": "hybrid",
          "confidence": 0.91,
          "is_static_verified": true
        }
      ]
    }
    ```"""
    extracted = _extract_json_block(raw)
    parsed = LLMReviewPayload.model_validate_json(extracted)
    assert len(parsed.findings) == 1
    assert parsed.findings[0].severity == "high"


def test_memory_policy_and_security_rejection_guard():
    ws_id = uuid.uuid4()
    bank_id = build_workspace_bank_id(ws_id)
    assert bank_id.startswith("codemind-ws-")

    payload = build_retain_payload(
        workspace_id=ws_id,
        workspace_name="Payments",
        repository_name="payments-api",
        topic="security",
        content="Use parameterized SQL with token gsk_secret1234567890123",
        source="developer_accepted",
        verification_status="verified",
        feedback_decision="accepted",
    )
    assert "gsk_secret1234567890123" not in payload["content"]
    assert all(isinstance(v, str) for v in payload["metadata"].values())

    assert can_rejection_override_static_security(True, "security", "high") is False
    assert can_rejection_override_static_security(False, "readability", "low") is True
