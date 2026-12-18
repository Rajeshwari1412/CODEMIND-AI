from dataclasses import dataclass, field
import importlib.util
import json
import logging
import os
from pathlib import Path
import subprocess  # nosec B404
import sys
import tempfile
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


@dataclass
class StaticFinding:
    tool: str
    rule_id: str
    title: str
    severity: str
    category: str
    file_name: str
    line_number: Optional[int]
    message: str
    evidence: str
    is_static_verified: bool = True


@dataclass
class StaticAnalysisReport:
    findings: List[StaticFinding] = field(default_factory=list)
    ruff_status: str = "ok"
    bandit_status: str = "ok"
    ruff_raw_count: int = 0
    bandit_raw_count: int = 0
    errors: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ruff_status": self.ruff_status,
            "bandit_status": self.bandit_status,
            "ruff_raw_count": self.ruff_raw_count,
            "bandit_raw_count": self.bandit_raw_count,
            "errors": self.errors,
            "findings": [
                {
                    "tool": f.tool,
                    "rule_id": f.rule_id,
                    "title": f.title,
                    "severity": f.severity,
                    "category": f.category,
                    "file_name": f.file_name,
                    "line_number": f.line_number,
                    "message": f.message,
                    "evidence": f.evidence,
                }
                for f in self.findings
            ],
        }


def _resolve_cli(name: str) -> str:
    scripts_dir = Path(sys.executable).parent
    for suffix in (".exe", ""):
        candidate = scripts_dir / f"{name}{suffix}"
        if candidate.exists():
            return str(candidate)
    return name


def _resolve_tool_cmd(module_name: str, cli_name: str) -> List[str]:
    """Prefer `python -m <module>` when installed so moved virtualenvs remain resilient."""
    if importlib.util.find_spec(module_name) is not None:
        return [sys.executable, "-m", module_name]
    return [_resolve_cli(cli_name)]


def _map_ruff_category_and_severity(code: str) -> tuple[str, str]:
    upper = (code or "").upper()
    if upper.startswith("S"):
        return "security", "high"
    if upper.startswith(("B", "TRY", "BLE")):
        return "error_handling", "medium"
    if upper.startswith(("PERF", "UP")):
        return "performance", "low"
    if upper.startswith(("E", "W", "I", "N")):
        return "readability", "low"
    if upper.startswith("F"):
        return "code_quality", "medium"
    return "maintainability", "low"


def _map_bandit_severity(sev: str) -> str:
    normalized = (sev or "MEDIUM").strip().lower()
    if normalized == "high":
        return "high"
    if normalized == "medium":
        return "medium"
    if normalized == "low":
        return "low"
    return "informational"


def run_static_analysis(code: str, file_name: str = "submission.py") -> StaticAnalysisReport:
    """
    Execute Ruff and Bandit statically against submitted Python code inside a temporary directory.
    Submitted code is never imported or executed.
    """
    report = StaticAnalysisReport()
    safe_base = Path(file_name).name or "submission.py"
    if not safe_base.endswith(".py"):
        safe_base = f"{safe_base}.py"

    with tempfile.TemporaryDirectory(prefix="codemind_sa_") as tmp_dir:
        target_path = Path(tmp_dir) / safe_base
        target_path.write_text(code, encoding="utf-8")

        # 1. Run Ruff
        ruff_cmd = [
            *_resolve_tool_cmd("ruff", "ruff"),
            "check",
            "--output-format",
            "json",
            "--no-cache",
            "--select",
            "E,F,W,B,S,BLE",
            str(target_path),
        ]
        try:
            proc = subprocess.run(  # nosec B603
                ruff_cmd,
                capture_output=True,
                text=True,
                timeout=15,
                check=False,
                shell=False,
            )
            stdout = proc.stdout.strip()
            if stdout:
                ruff_items = json.loads(stdout)
                report.ruff_raw_count = len(ruff_items)
                for item in ruff_items:
                    rule_code = str(item.get("code") or "RUFF")
                    message = str(item.get("message") or "Ruff rule violation")
                    loc = item.get("location") or {}
                    line_no = loc.get("row")
                    category, severity = _map_ruff_category_and_severity(rule_code)
                    report.findings.append(
                        StaticFinding(
                            tool="ruff",
                            rule_id=rule_code,
                            title=f"Ruff {rule_code}: {message[:80]}",
                            severity=severity,
                            category=category,
                            file_name=file_name,
                            line_number=int(line_no) if line_no else None,
                            message=message,
                            evidence=f"ruff[{rule_code}] at line {line_no}: {message}",
                        )
                    )
        except Exception as exc:
            report.ruff_status = "error"
            report.errors.append(f"Ruff analysis error: {exc}")
            logger.warning("Ruff failed: %s", exc)

        # 2. Run Bandit with an isolated cache directory so parallel/sandboxed runs never stall
        bandit_cmd = [
            *_resolve_tool_cmd("bandit", "bandit"),
            "-f",
            "json",
            "-q",
            str(target_path),
        ]
        bandit_env = {**os.environ, "LOCALAPPDATA": tmp_dir, "XDG_CACHE_HOME": tmp_dir}
        try:
            proc = subprocess.run(  # nosec B603
                bandit_cmd,
                capture_output=True,
                text=True,
                timeout=20,
                check=False,
                shell=False,
                env=bandit_env,
            )
            stdout = proc.stdout.strip()
            if stdout:
                data = json.loads(stdout)
                results = data.get("results") or []
                report.bandit_raw_count = len(results)
                for item in results:
                    test_id = str(item.get("test_id") or "B000")
                    test_name = str(item.get("test_name") or "security_check")
                    issue_text = str(item.get("issue_text") or "Bandit security finding")
                    line_no = item.get("line_number")
                    severity = _map_bandit_severity(item.get("issue_severity"))
                    code_snippet = str(item.get("code") or "").strip()
                    report.findings.append(
                        StaticFinding(
                            tool="bandit",
                            rule_id=test_id,
                            title=f"Bandit {test_id} ({test_name}): {issue_text[:65]}",
                            severity=severity,
                            category="security",
                            file_name=file_name,
                            line_number=int(line_no) if line_no else None,
                            message=issue_text,
                            evidence=(
                                f"bandit[{test_id}/{test_name}] severity={item.get('issue_severity')} "
                                f"confidence={item.get('issue_confidence')} line={line_no}: {code_snippet[:180]}"
                            ),
                        )
                    )
        except Exception as exc:
            report.bandit_status = "error"
            report.errors.append(f"Bandit analysis error: {exc}")
            logger.warning("Bandit failed: %s", exc)

    return report
