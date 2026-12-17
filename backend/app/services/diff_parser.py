from dataclasses import dataclass, field
import hashlib
import re
from typing import Dict, List, Set

DIFF_HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")
DIFF_FILE_RE = re.compile(r"^\+\+\+ (?:b/)?(.+)$")


@dataclass
class ParsedSubmission:
    file_name: str
    submission_type: str
    analyzable_code: str
    changed_lines: Set[int] = field(default_factory=set)
    target_line_map: Dict[int, int] = field(default_factory=dict)
    code_hash: str = ""
    raw_input: str = ""


def validate_submission_content(
    code: str,
    file_name: str,
    submission_type: str,
    max_chars: int = 60000,
) -> None:
    """Validate submitted code or diff without executing it."""
    if not code or not code.strip():
        raise ValueError("Submitted code cannot be empty.")
    if "\x00" in code:
        raise ValueError("Binary or null-byte content is not permitted.")
    if len(code) > max_chars:
        raise ValueError(f"Submitted code exceeds maximum length of {max_chars} characters.")

    lower_name = file_name.strip().lower()
    if submission_type == "upload":
        if not (
            lower_name.endswith(".py")
            or lower_name.endswith(".diff")
            or lower_name.endswith(".patch")
        ):
            raise ValueError("Only Python (.py) or diff (.diff/.patch) files are supported.")


def parse_code_submission(code: str, file_name: str, submission_type: str) -> ParsedSubmission:
    """Extract analyzable Python source, changed lines, and target line numbers."""
    code_hash = hashlib.sha256(code.encode("utf-8")).hexdigest()

    is_diff = submission_type == "diff" or (
        ("diff --git " in code or code.lstrip().startswith("--- ")) and "@@ " in code
    )

    if not is_diff:
        line_count = len(code.splitlines())
        line_map = {i: i for i in range(1, line_count + 1)}
        return ParsedSubmission(
            file_name=file_name,
            submission_type=submission_type,
            analyzable_code=code,
            changed_lines=set(range(1, line_count + 1)),
            target_line_map=line_map,
            code_hash=code_hash,
            raw_input=code,
        )

    extracted_lines: List[str] = []
    changed_lines: Set[int] = set()
    target_line_map: Dict[int, int] = {}
    detected_file = file_name
    current_new_line = 0
    in_hunk = False

    for raw_line in code.splitlines():
        file_match = DIFF_FILE_RE.match(raw_line)
        if file_match:
            candidate = file_match.group(1).strip()
            if candidate != "/dev/null":
                detected_file = candidate
            continue

        hunk_match = DIFF_HUNK_RE.match(raw_line)
        if hunk_match:
            current_new_line = int(hunk_match.group(1))
            in_hunk = True
            continue

        if not in_hunk:
            continue

        if raw_line.startswith("+") and not raw_line.startswith("+++"):
            extracted_lines.append(raw_line[1:])
            extracted_idx = len(extracted_lines)
            target_line_map[extracted_idx] = current_new_line
            changed_lines.add(current_new_line)
            current_new_line += 1
        elif raw_line.startswith(" "):
            extracted_lines.append(raw_line[1:])
            extracted_idx = len(extracted_lines)
            target_line_map[extracted_idx] = current_new_line
            current_new_line += 1
        elif raw_line.startswith("-") and not raw_line.startswith("---"):
            # Deleted lines are excluded from the post-patch Python snapshot
            continue

    analyzable = "\n".join(extracted_lines) if extracted_lines else code
    if not target_line_map:
        line_count = len(analyzable.splitlines())
        target_line_map = {i: i for i in range(1, line_count + 1)}

    return ParsedSubmission(
        file_name=detected_file,
        submission_type="diff",
        analyzable_code=analyzable,
        changed_lines=changed_lines,
        target_line_map=target_line_map,
        code_hash=code_hash,
        raw_input=code,
    )
