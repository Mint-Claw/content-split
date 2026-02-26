"""Format detection and format-specific scoring logic.

Supports: JSON, Markdown, Code (Python/JS/etc.), plain Text.
Uses regex and heuristics — no external dependencies.
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Tuple


# ---------------------------------------------------------------------------
# Format detection
# ---------------------------------------------------------------------------

_CODE_EXTENSIONS = {
    "python", "javascript", "typescript", "java", "c", "cpp", "go", "rust",
    "ruby", "php", "swift", "kotlin", "scala", "shell", "bash",
}

_CODE_PATTERNS: List[re.Pattern] = [
    re.compile(r"^\s*(def |class |import |from |async def )", re.MULTILINE),  # Python
    re.compile(r"^\s*(function |const |let |var |=>|export )", re.MULTILINE),  # JS/TS
    re.compile(r"^\s*(public |private |protected |static |void )", re.MULTILINE),  # Java/C#
    re.compile(r"^\s*(func |package |type |struct )", re.MULTILINE),  # Go
    re.compile(r"^\s*(fn |impl |use |mod |pub )", re.MULTILINE),  # Rust
    re.compile(r"^\s*#include\s+[<\"]", re.MULTILINE),  # C/C++
    re.compile(r"^\s*(#!/)", re.MULTILINE),  # Shebang
]

_MARKDOWN_PATTERNS: List[re.Pattern] = [
    re.compile(r"^#{1,6}\s+\S", re.MULTILINE),
    re.compile(r"^\s*[-*+]\s+\S", re.MULTILINE),
    re.compile(r"\[.+?\]\(.+?\)"),
    re.compile(r"```[\s\S]*?```"),
    re.compile(r"^\s*>\s+", re.MULTILINE),
    re.compile(r"\*\*.+?\*\*"),
]


def detect_format(content: str) -> str:
    """Auto-detect the format of *content*.

    Returns one of: ``"json"``, ``"markdown"``, ``"code"``, ``"text"``.
    """
    stripped = content.strip()
    if not stripped:
        return "text"

    # --- JSON ---
    if _looks_like_json(stripped):
        return "json"

    # --- Markdown ---
    md_score = sum(1 for p in _MARKDOWN_PATTERNS if p.search(stripped))
    if md_score >= 2:
        return "markdown"

    # --- Code ---
    code_score = sum(1 for p in _CODE_PATTERNS if p.search(stripped))
    if code_score >= 1:
        return "code"

    return "text"


def _looks_like_json(s: str) -> bool:
    if (s.startswith("{") and s.endswith("}")) or (s.startswith("[") and s.endswith("]")):
        try:
            json.loads(s)
            return True
        except (json.JSONDecodeError, ValueError):
            pass
    return False


# ---------------------------------------------------------------------------
# Format-specific helpers
# ---------------------------------------------------------------------------

def parse_json_fields(content: str) -> Tuple[Optional[Any], List[str]]:
    """Parse JSON and return (parsed_obj, list_of_top_level_keys).

    Returns ``(None, [])`` on failure.
    """
    try:
        obj = json.loads(content.strip())
        if isinstance(obj, dict):
            return obj, list(obj.keys())
        return obj, []
    except (json.JSONDecodeError, ValueError):
        return None, []


def extract_markdown_sections(content: str) -> List[str]:
    """Return a list of heading texts found in *content*."""
    return re.findall(r"^#{1,6}\s+(.+)$", content, re.MULTILINE)


def extract_code_constructs(content: str) -> Dict[str, List[str]]:
    """Extract function/class names from code content."""
    constructs: Dict[str, List[str]] = {"functions": [], "classes": []}
    # Python-style
    constructs["functions"].extend(re.findall(r"(?:def|function|func|fn)\s+(\w+)", content))
    constructs["classes"].extend(re.findall(r"class\s+(\w+)", content))
    return constructs


# ---------------------------------------------------------------------------
# Format compliance scoring
# ---------------------------------------------------------------------------

def score_json_compliance(content: str) -> float:
    """Score JSON structural compliance 0-1."""
    stripped = content.strip()
    if not stripped:
        return 0.0

    # Can it parse?
    try:
        obj = json.loads(stripped)
    except (json.JSONDecodeError, ValueError):
        return 0.1  # At least they tried

    score = 0.5  # Valid JSON baseline

    # Bonus for being a dict (structured)
    if isinstance(obj, dict):
        score += 0.2
        # Bonus for having nested structure
        if any(isinstance(v, (dict, list)) for v in obj.values()):
            score += 0.15
        # Bonus for consistent value types
        if len(obj) > 1:
            score += 0.15
    elif isinstance(obj, list):
        score += 0.1
        if obj and all(isinstance(i, dict) for i in obj):
            score += 0.2
        elif obj:
            score += 0.1

    return min(score, 1.0)


def score_markdown_compliance(content: str) -> float:
    """Score markdown structural compliance 0-1."""
    if not content.strip():
        return 0.0

    score = 0.0
    checks = [
        (bool(re.search(r"^#{1,6}\s+\S", content, re.MULTILINE)), 0.25),  # Has headings
        (bool(re.search(r"^\s*[-*+]\s+\S", content, re.MULTILINE)), 0.15),  # Has lists
        (bool(re.search(r"\[.+?\]\(.+?\)", content)), 0.10),  # Has links
        (bool(re.search(r"```", content)), 0.10),  # Has code blocks
        (bool(re.search(r"\n\n", content)), 0.15),  # Has paragraph breaks
        (bool(re.search(r"\*\*.+?\*\*|__.+?__", content)), 0.10),  # Has bold
        (len(content.strip()) > 50, 0.15),  # Non-trivial length
    ]
    for passed, weight in checks:
        if passed:
            score += weight
    return min(score, 1.0)


def score_code_compliance(content: str) -> float:
    """Score code structural compliance 0-1."""
    if not content.strip():
        return 0.0

    score = 0.0
    checks = [
        (bool(re.search(r"(def |function |func |fn )\w+", content)), 0.25),  # Has functions
        (bool(re.search(r"class\s+\w+", content)), 0.10),  # Has classes
        (bool(re.search(r"#.*|//.*|/\*[\s\S]*?\*/|\"\"\"[\s\S]*?\"\"\"", content)), 0.15),  # Comments
        (bool(re.search(r"(import |from |require|include|use )", content)), 0.10),  # Imports
        (bool(re.search(r"(if |else|elif|switch|match)", content)), 0.10),  # Control flow
        (bool(re.search(r"(return |yield )", content)), 0.10),  # Returns
        (len(content.strip().splitlines()) > 5, 0.10),  # Non-trivial
        (bool(re.search(r":\s*$|{\s*$|\)\s*{", content, re.MULTILINE)), 0.10),  # Block structure
    ]
    for passed, weight in checks:
        if passed:
            score += weight
    return min(score, 1.0)


def score_text_compliance(content: str) -> float:
    """Score plain text structural compliance 0-1."""
    if not content.strip():
        return 0.0

    score = 0.0
    sentences = re.split(r"[.!?]+", content)
    sentences = [s.strip() for s in sentences if s.strip()]

    checks = [
        (len(sentences) >= 1, 0.20),  # At least one sentence
        (len(sentences) >= 3, 0.15),  # Multiple sentences
        (bool(re.search(r"\n\n", content)), 0.15),  # Paragraphs
        (len(content.strip()) > 100, 0.15),  # Reasonable length
        (len(content.strip()) > 500, 0.10),  # Substantial
        (not bool(re.search(r"(.)\1{10,}", content)), 0.10),  # No spam repetition
        (bool(re.search(r"[A-Z]", content)), 0.15),  # Has capitalisation
    ]
    for passed, weight in checks:
        if passed:
            score += weight
    return min(score, 1.0)


def score_format_compliance(content: str, fmt: str) -> float:
    """Dispatch to the appropriate format compliance scorer."""
    dispatch = {
        "json": score_json_compliance,
        "markdown": score_markdown_compliance,
        "code": score_code_compliance,
        "text": score_text_compliance,
    }
    fn = dispatch.get(fmt, score_text_compliance)
    return fn(content)
