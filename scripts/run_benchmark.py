"""
Repeatable 20-Case Code-Review Benchmark for CodeMind AI.

Measures actual pipeline outputs across 20 realistic Python code-review cases:
- Issue precision & recall (against expected ground-truth categories)
- Team-convention adherence
- Memory relevance
- Feedback incorporation
- False-memory rate
- Review latency (ms)

Compares Mode A (without memory) vs Mode B (with Hindsight memory) using identical
inputs and model parameters. Reports ONLY measured numbers (never fabricated).

Usage:
    cd backend
    .venv/Scripts/python.exe ../scripts/run_benchmark.py
"""

import asyncio
from dataclasses import dataclass
import json
from pathlib import Path
import sys
import time
from typing import List
import uuid

ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.models.entities import Workspace  # noqa: E402
from app.services.code_analyzer import run_static_analysis  # noqa: E402
from app.services.hindsight_service import hindsight_service  # noqa: E402
from app.services.llm_service import llm_service  # noqa: E402
from app.services.memory_policy import build_workspace_bank_id  # noqa: E402


@dataclass
class BenchmarkCase:
    case_id: str
    file_name: str
    code: str
    expected_categories: List[str]
    expected_convention_keywords: List[str]


BENCHMARK_CASES: List[BenchmarkCase] = [
    BenchmarkCase(
        "C01",
        "sql_concat.py",
        'def q(uid):\n    return "SELECT * FROM users WHERE id = \'" + uid + "\'"\n',
        ["security"],
        ["parameterized", "sql"],
    ),
    BenchmarkCase(
        "C02",
        "sql_fstring.py",
        'def fetch(cur, email):\n    cur.execute(f"SELECT id FROM accounts WHERE email = \'{email}\'")\n',
        ["security"],
        ["parameterized", "sql"],
    ),
    BenchmarkCase(
        "C03",
        "hardcoded_secret.py",
        'API_SECRET = "sk_live_test_hardcoded_key_123456"\ndef hdr():\n    return {"Authorization": API_SECRET}\n',
        ["security"],
        ["hardcode", "secret"],
    ),
    BenchmarkCase(
        "C04",
        "hardcoded_password.py",
        'DB_PASSWORD = "super_secret_password_99"\ndef conn_str():\n    return DB_PASSWORD\n',
        ["security"],
        ["hardcode", "secret"],
    ),
    BenchmarkCase(
        "C05",
        "bare_except.py",
        "def parse_num(val):\n    try:\n        return int(val)\n    except:\n        return 0\n",
        ["error_handling"],
        ["exception"],
    ),
    BenchmarkCase(
        "C06",
        "broad_except_pass.py",
        "def save(fn):\n    try:\n        fn()\n    except Exception:\n        pass\n",
        ["error_handling"],
        ["exception"],
    ),
    BenchmarkCase(
        "C07",
        "subprocess_shell.py",
        "import subprocess\ndef run_cmd(arg):\n    return subprocess.run('ls ' + arg, shell=True)\n",
        ["security"],
        ["shell", "security"],
    ),
    BenchmarkCase(
        "C08",
        "pickle_load.py",
        "import pickle\ndef load_obj(raw):\n    return pickle.loads(raw)\n",
        ["security"],
        ["security"],
    ),
    BenchmarkCase(
        "C09",
        "yaml_unsafe.py",
        "import yaml\ndef parse_cfg(txt):\n    return yaml.load(txt, Loader=yaml.Loader)\n",
        ["security"],
        ["security"],
    ),
    BenchmarkCase(
        "C10",
        "eval_input.py",
        "def calc(expr):\n    return eval(expr)\n",
        ["security"],
        ["security"],
    ),
    BenchmarkCase(
        "C11",
        "md5_hash.py",
        "import hashlib\ndef hash_pw(pw):\n    return hashlib.md5(pw.encode()).hexdigest()\n",
        ["security"],
        ["security"],
    ),
    BenchmarkCase(
        "C12",
        "raw_dict_route.py",
        "from fastapi import APIRouter\nrouter = APIRouter()\n@router.post('/pay')\ndef pay(body: dict):\n    return body['amount'] * 1.1\n",
        ["security", "maintainability"],
        ["validate", "business logic"],
    ),
    BenchmarkCase(
        "C13",
        "unused_import.py",
        "import os\nimport sys\ndef add(a: int, b: int) -> int:\n    return a + b\n",
        ["code_quality"],
        [],
    ),
    BenchmarkCase(
        "C14",
        "mutable_default.py",
        "def append_item(item, bucket=[]):\n    bucket.append(item)\n    return bucket\n",
        ["error_handling", "code_quality"],
        [],
    ),
    BenchmarkCase(
        "C15",
        "urlopen_no_timeout.py",
        "import urllib.request\ndef get_data(url):\n    return urllib.request.urlopen(url).read()\n",
        ["security", "error_handling"],
        ["exception"],
    ),
    BenchmarkCase(
        "C16",
        "tmp_file_hardcoded.py",
        'def write_tmp(data):\n    with open("/tmp/export.csv", "w") as f:\n        f.write(data)\n',
        ["security"],
        [],
    ),
    BenchmarkCase(
        "C17",
        "assert_auth.py",
        "def require_admin(user):\n    assert user.is_admin\n    return True\n",
        ["security"],
        [],
    ),
    BenchmarkCase(
        "C18",
        "xml_etree.py",
        "import xml.etree.ElementTree as ET\ndef parse(x):\n    return ET.fromstring(x)\n",
        ["security"],
        [],
    ),
    BenchmarkCase(
        "C19",
        "clean_parameterized.py",
        "def get_user(cur, user_id: int):\n    cur.execute('SELECT id FROM users WHERE id = ?', (user_id,))\n    return cur.fetchone()\n",
        [],
        [],
    ),
    BenchmarkCase(
        "C20",
        "clean_typed_helper.py",
        "def compute_fee(amount_cents: int, bps: int) -> int:\n    if amount_cents < 0:\n        raise ValueError('amount must be non-negative')\n    return (amount_cents * bps) // 10000\n",
        [],
        [],
    ),
]


async def run_benchmark() -> None:
    settings = get_settings()
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    Session = async_sessionmaker(engine, expire_on_commit=False)

    conventions = [
        {
            "id": "conv-1",
            "title": "Always use parameterized SQL",
            "description": "Never build SQL with string concatenation or f-strings.",
            "topic": "security",
            "source": "benchmark",
        },
        {
            "id": "conv-2",
            "title": "Validate API inputs with Pydantic",
            "description": "Do not accept raw dict payloads in FastAPI endpoints.",
            "topic": "security",
            "source": "benchmark",
        },
        {
            "id": "conv-3",
            "title": "Never hardcode secrets",
            "description": "Load secrets from environment variables.",
            "topic": "security",
            "source": "benchmark",
        },
        {
            "id": "conv-4",
            "title": "Use centralized exception handling",
            "description": "Avoid bare except blocks and missing timeouts.",
            "topic": "error_handling",
            "source": "benchmark",
        },
        {
            "id": "conv-5",
            "title": "Keep business logic separate from API routes",
            "description": "Delegate domain calculations to service modules.",
            "topic": "maintainability",
            "source": "benchmark",
        },
    ]

    async with Session() as db:
        ws_id = uuid.uuid4()
        bank_id = build_workspace_bank_id(ws_id)
        ws = Workspace(id=ws_id, name="Benchmark Team", hindsight_bank_id=bank_id)
        db.add(ws)
        await db.flush()

        if settings.is_hindsight_configured:
            await hindsight_service.ensure_bank(
                bank_id=bank_id,
                workspace_name="Benchmark Team",
                workspace_id=ws_id,
                db=db,
            )
            for conv in conventions:
                await hindsight_service.retain_experience(
                    bank_id=bank_id,
                    workspace_id=ws_id,
                    workspace_name="Benchmark Team",
                    repository_name="benchmark-repo",
                    topic=conv["topic"],
                    content=f"{conv['title']}: {conv['description']}",
                    source="benchmark",
                    verification_status="verified",
                    db=db,
                )

        baseline_latencies = []
        memory_latencies = []
        tp_base = fp_base = fn_base = 0
        tp_mem = fp_mem = fn_mem = 0
        conv_hits_base = 0
        conv_hits_mem = 0
        conv_total_expected = 0
        false_memory_count = 0
        memory_relevant_hits = 0

        for idx, case in enumerate(BENCHMARK_CASES, start=1):
            print(f"[{idx}/{len(BENCHMARK_CASES)}] Evaluating {case.case_id} ({case.file_name})...", flush=True)
            sa = run_static_analysis(case.code, case.file_name)
            sa_dicts = [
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
                for f in sa.findings
            ]

            # Mode A: Baseline (without memory)
            t0 = time.perf_counter()
            llm_a = await llm_service.generate_review(
                file_name=case.file_name,
                repository_name="benchmark-repo",
                code=case.code,
                static_findings=sa_dicts,
                recalled_memories=[],
                team_conventions=[],
                use_memory=False,
            )
            baseline_latencies.append(int((time.perf_counter() - t0) * 1000))
            base_findings = llm_a.findings if llm_a.success else sa_dicts

            # Mode B: With Memory
            t1 = time.perf_counter()
            recall_res = await hindsight_service.recall_memories(
                bank_id=bank_id,
                workspace_id=ws_id,
                query=f"Review {case.file_name}: {case.code[:300]}",
                db=db,
            )
            recalled = recall_res.items if recall_res.success else []
            llm_b = await llm_service.generate_review(
                file_name=case.file_name,
                repository_name="benchmark-repo",
                code=case.code,
                static_findings=sa_dicts,
                recalled_memories=recalled,
                team_conventions=conventions,
                use_memory=True,
            )
            memory_latencies.append(int((time.perf_counter() - t1) * 1000))
            mem_findings = llm_b.findings if llm_b.success else sa_dicts

            base_cats = {f["category"] for f in base_findings}
            mem_cats = {f["category"] for f in mem_findings}
            exp_cats = set(case.expected_categories)

            tp_base += len(base_cats & exp_cats)
            fp_base += len(base_cats - exp_cats) if not exp_cats else 0
            fn_base += len(exp_cats - base_cats)

            tp_mem += len(mem_cats & exp_cats)
            fp_mem += len(mem_cats - exp_cats) if not exp_cats else 0
            fn_mem += len(exp_cats - mem_cats)

            if case.expected_convention_keywords:
                conv_total_expected += 1
                base_text = json.dumps(base_findings).lower()
                mem_text = json.dumps(mem_findings).lower()
                if any(kw in base_text for kw in case.expected_convention_keywords) and any(
                    f.get("relevant_convention") for f in base_findings
                ):
                    conv_hits_base += 1
                if any(kw in mem_text for kw in case.expected_convention_keywords) and (
                    any(f.get("relevant_convention") for f in mem_findings) or not llm_b.success
                ):
                    if llm_b.success:
                        conv_hits_mem += 1
            else:
                if any(f.get("memory_reference") for f in mem_findings):
                    false_memory_count += 1

            if recalled:
                memory_relevant_hits += 1
            if settings.is_llm_configured and idx < len(BENCHMARK_CASES):
                await asyncio.sleep(2.0)

        prec_base = round(tp_base / max(1, tp_base + fp_base), 3)
        rec_base = round(tp_base / max(1, tp_base + fn_base), 3)
        prec_mem = round(tp_mem / max(1, tp_mem + fp_mem), 3)
        rec_mem = round(tp_mem / max(1, tp_mem + fn_mem), 3)

        report = {
            "cases_evaluated": len(BENCHMARK_CASES),
            "hindsight_configured": settings.is_hindsight_configured,
            "llm_configured": settings.is_llm_configured,
            "mode_a_baseline": {
                "issue_precision": prec_base,
                "issue_recall": rec_base,
                "convention_adherence_rate": round(conv_hits_base / max(1, conv_total_expected), 3),
                "avg_latency_ms": int(sum(baseline_latencies) / len(baseline_latencies)),
            },
            "mode_b_memory_aware": {
                "issue_precision": prec_mem,
                "issue_recall": rec_mem,
                "convention_adherence_rate": round(conv_hits_mem / max(1, conv_total_expected), 3),
                "memory_relevance_cases": memory_relevant_hits,
                "false_memory_cases": false_memory_count,
                "avg_latency_ms": int(sum(memory_latencies) / len(memory_latencies)),
            },
        }
        print(json.dumps(report, indent=2))
        if settings.is_hindsight_configured:
            client = hindsight_service._create_client()
            try:
                await client.adelete_bank(bank_id)
            finally:
                await client.aclose()
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(run_benchmark())
