#!/usr/bin/env python3
"""
Multi-Dimensional Quality Scorer for Structured Outputs.

Scores structured submissions (JSON, markdown, code, text) against a rubric,
returning a 0–1 weighted score with per-dimension feedback.

Dimensions & weights:
    Completeness     0.30
    Format Compliance 0.20
    Coverage         0.25
    Clarity          0.15
    Validity         0.10

Usage:
    from scorer import QualityScorer
    scorer = QualityScorer()
    result = scorer.score(submission, rubric)
"""

from __future__ import annotations

import json
import math
import re
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Optional


# ── Constants ───────────────────────────────────────────────────────────────

DIMENSION_WEIGHTS = {
    "completeness": 0.30,
    "format_compliance": 0.20,
    "coverage": 0.25,
    "clarity": 0.15,
    "validity": 0.10,
}

QUALITY_THRESHOLDS = {
    "excellent": 0.90,
    "good": 0.75,
    "acceptable": 0.60,
    "poor": 0.40,
    "failing": 0.0,
}

DEFAULT_PASS_THRESHOLD = 0.60


# ── Format Detection ───────────────────────────────────────────────────────

class ContentFormat(str, Enum):
    JSON = "json"
    MARKDOWN = "markdown"
    CODE = "code"
    TEXT = "text"


_CODE_INDICATORS = re.compile(
    r"(def |class |import |from .+ import |function |const |let |var |"
    r"public |private |#include|package |func |fn |\{[\s\S]*\})",
    re.MULTILINE,
)

_MARKDOWN_INDICATORS = re.compile(
    r"(^#{1,6}\s|^\*\s|^-\s|^\d+\.\s|```|\*\*.*\*\*|\[.*\]\(.*\))",
    re.MULTILINE,
)


def detect_format(content: str) -> ContentFormat:
    """Auto-detect the format of a submission."""
    stripped = content.strip()

    # JSON detection
    if stripped.startswith(("{", "[")):
        try:
            json.loads(stripped)
            return ContentFormat.JSON
        except (json.JSONDecodeError, ValueError):
            pass

    # Markdown detection
    md_matches = len(_MARKDOWN_INDICATORS.findall(stripped))
    if md_matches >= 2:
        return ContentFormat.MARKDOWN

    # Code detection
    code_matches = len(_CODE_INDICATORS.findall(stripped))
    lines = stripped.split("\n")
    if code_matches >= 2 or (len(lines) > 3 and any(l.startswith("    ") or l.startswith("\t") for l in lines[1:])):
        return ContentFormat.CODE

    return ContentFormat.TEXT


# ── Data Models ─────────────────────────────────────────────────────────────

@dataclass
class Rubric:
    """Defines expectations for a submission."""
    required_fields: list[str] = field(default_factory=list)
    expected_format: Optional[str] = None  # json, markdown, code, text or None for auto
    required_sections: list[str] = field(default_factory=list)
    min_length: int = 0
    max_length: int = 0
    keywords: list[str] = field(default_factory=list)
    schema: Optional[dict[str, Any]] = None  # JSON schema for validation
    custom_rules: list[str] = field(default_factory=list)
    pass_threshold: float = DEFAULT_PASS_THRESHOLD

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Rubric:
        return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})


@dataclass
class ScoringResult:
    """Output of the quality scoring process."""
    weighted_score: float
    quality_rating: str
    scores: dict[str, float]
    feedback: list[str]
    pass_threshold: bool
    detected_format: str
    scoring_time_ms: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "weighted_score": round(self.weighted_score, 4),
            "quality_rating": self.quality_rating,
            "scores": {k: round(v, 4) for k, v in self.scores.items()},
            "feedback": self.feedback,
            "pass_threshold": self.pass_threshold,
            "detected_format": self.detected_format,
            "scoring_time_ms": round(self.scoring_time_ms, 2),
        }


# ── Dimension Scorers ──────────────────────────────────────────────────────

def _score_completeness(content: str, fmt: ContentFormat, rubric: Rubric) -> tuple[float, list[str]]:
    """Score how complete the submission is relative to the rubric."""
    score = 1.0
    feedback: list[str] = []

    # Check minimum length
    if rubric.min_length > 0 and len(content) < rubric.min_length:
        ratio = len(content) / rubric.min_length
        score *= ratio
        feedback.append(f"Content length ({len(content)}) below minimum ({rubric.min_length}).")

    # Check required fields (JSON)
    if rubric.required_fields and fmt == ContentFormat.JSON:
        try:
            data = json.loads(content)
            if isinstance(data, dict):
                present = sum(1 for f in rubric.required_fields if f in data)
                total = len(rubric.required_fields)
                field_ratio = present / total if total else 1.0
                score *= field_ratio
                missing = [f for f in rubric.required_fields if f not in data]
                if missing:
                    feedback.append(f"Missing required fields: {', '.join(missing)}.")
            elif isinstance(data, list):
                if len(data) == 0:
                    score *= 0.3
                    feedback.append("JSON array is empty.")
        except (json.JSONDecodeError, ValueError):
            score *= 0.5
            feedback.append("Could not parse JSON to check required fields.")

    # Check required sections (markdown / text)
    if rubric.required_sections and fmt in (ContentFormat.MARKDOWN, ContentFormat.TEXT):
        content_lower = content.lower()
        present = sum(1 for s in rubric.required_sections if s.lower() in content_lower)
        total = len(rubric.required_sections)
        section_ratio = present / total if total else 1.0
        score *= section_ratio
        missing = [s for s in rubric.required_sections if s.lower() not in content_lower]
        if missing:
            feedback.append(f"Missing required sections: {', '.join(missing)}.")

    # Non-empty check
    stripped = content.strip()
    if not stripped:
        return 0.0, ["Submission is empty."]
    if len(stripped) < 20:
        score *= 0.15
        feedback.append("Submission is too short to be meaningful.")

    if not feedback:
        feedback.append("Completeness: all required elements present.")

    return max(0.0, min(1.0, score)), feedback


def _score_format_compliance(content: str, fmt: ContentFormat, rubric: Rubric) -> tuple[float, list[str]]:
    """Score whether the submission matches the expected format."""
    score = 1.0
    feedback: list[str] = []

    # Empty/very short content penalized
    if len(content.strip()) < 20:
        score *= 0.3
        feedback.append("Content too short for meaningful format assessment.")

    # Check expected format match
    if rubric.expected_format:
        expected = rubric.expected_format.lower()
        if expected != fmt.value:
            score *= 0.4
            feedback.append(f"Expected format '{expected}' but detected '{fmt.value}'.")

    # Format-specific quality checks
    if fmt == ContentFormat.JSON:
        try:
            parsed = json.loads(content)
            # Check for well-structured JSON
            if isinstance(parsed, dict) and len(parsed) == 0:
                score *= 0.5
                feedback.append("JSON object is empty.")
            elif isinstance(parsed, list) and len(parsed) == 0:
                score *= 0.5
                feedback.append("JSON array is empty.")
        except (json.JSONDecodeError, ValueError):
            score *= 0.1
            feedback.append("Invalid JSON syntax.")

    elif fmt == ContentFormat.MARKDOWN:
        # Check for proper heading hierarchy
        headings = re.findall(r"^(#{1,6})\s", content, re.MULTILINE)
        if headings and not headings[0] in ("#", "##"):
            score *= 0.9
            feedback.append("Markdown should start with a top-level heading (# or ##).")
        # Check for consistent list formatting
        if not headings and len(content) > 200:
            score *= 0.85
            feedback.append("Long markdown content lacks heading structure.")

    elif fmt == ContentFormat.CODE:
        lines = content.strip().split("\n")
        # Check for consistent indentation
        indents = set()
        for line in lines:
            if line and not line.isspace():
                leading = len(line) - len(line.lstrip())
                if leading > 0:
                    indents.add(leading)
        if len(indents) > 5:
            score *= 0.85
            feedback.append("Inconsistent indentation detected in code.")

    # Max length check
    if rubric.max_length > 0 and len(content) > rubric.max_length:
        score *= 0.8
        feedback.append(f"Content exceeds maximum length ({len(content)} > {rubric.max_length}).")

    if not feedback:
        feedback.append("Format compliance: submission matches expected format.")

    return max(0.0, min(1.0, score)), feedback


def _score_coverage(content: str, fmt: ContentFormat, rubric: Rubric) -> tuple[float, list[str]]:
    """Score how well the submission covers expected topics/keywords."""
    score = 1.0
    feedback: list[str] = []

    # Empty/very short content
    words = content.split()
    if len(words) < 3:
        return 0.05, ["Content too short for meaningful coverage assessment."]

    if rubric.keywords:
        content_lower = content.lower()
        found = [kw for kw in rubric.keywords if kw.lower() in content_lower]
        total = len(rubric.keywords)
        coverage_ratio = len(found) / total if total else 1.0
        score *= coverage_ratio
        missing = [kw for kw in rubric.keywords if kw.lower() not in content_lower]
        if missing:
            feedback.append(f"Missing keywords/topics: {', '.join(missing[:5])}{'...' if len(missing) > 5 else ''}.")
        if coverage_ratio >= 0.8:
            feedback.append(f"Good topic coverage: {len(found)}/{total} keywords found.")
    else:
        # Heuristic: check content richness
        words = content.split()
        unique_words = set(w.lower().strip(".,!?;:\"'()[]{}") for w in words)
        if len(words) > 0:
            diversity = len(unique_words) / len(words)
            # Typical diversity: 0.4-0.7 for good content
            if diversity < 0.2:
                score *= 0.7
                feedback.append("Low vocabulary diversity suggests repetitive content.")
            elif diversity > 0.3:
                feedback.append("Good vocabulary diversity.")
        else:
            score *= 0.1
            feedback.append("No words found in submission.")

    # Check for depth via paragraph/section count
    paragraphs = [p.strip() for p in content.split("\n\n") if p.strip()]
    if len(paragraphs) == 1 and len(content) > 500:
        score *= 0.85
        feedback.append("Content lacks structural depth (single block of text).")

    if not feedback:
        feedback.append("Coverage: adequate topic coverage.")

    return max(0.0, min(1.0, score)), feedback


def _score_clarity(content: str, fmt: ContentFormat, rubric: Rubric) -> tuple[float, list[str]]:
    """Score readability and clarity of the submission."""
    score = 1.0
    feedback: list[str] = []

    lines = content.split("\n")
    words = content.split()
    sentences = re.split(r"[.!?]+", content)
    sentences = [s.strip() for s in sentences if s.strip()]

    # Short content penalty
    if len(words) < 5:
        score *= 0.4
        feedback.append("Too few words for meaningful clarity assessment.")

    # Average sentence length (proxy for readability)
    if sentences:
        avg_sentence_len = len(words) / len(sentences)
        if avg_sentence_len > 40:
            score *= 0.75
            feedback.append(f"Sentences are very long (avg {avg_sentence_len:.0f} words). Consider breaking them up.")
        elif avg_sentence_len > 25:
            score *= 0.9
            feedback.append(f"Some sentences are long (avg {avg_sentence_len:.0f} words).")
        elif avg_sentence_len < 3 and fmt == ContentFormat.TEXT:
            score *= 0.8
            feedback.append("Sentences are very short, may lack detail.")

    # Check for excessive repetition
    if len(words) > 20:
        word_freq: dict[str, int] = {}
        for w in words:
            w_lower = w.lower().strip(".,!?;:\"'()[]{}").strip()
            if len(w_lower) > 3:
                word_freq[w_lower] = word_freq.get(w_lower, 0) + 1
        if word_freq:
            max_freq = max(word_freq.values())
            if max_freq > len(words) * 0.15:
                most_repeated = max(word_freq, key=word_freq.get)  # type: ignore[arg-type]
                score *= 0.8
                feedback.append(f"Excessive repetition of '{most_repeated}' ({max_freq} times).")

    # Check for very long lines (readability)
    long_lines = sum(1 for l in lines if len(l) > 200)
    if long_lines > len(lines) * 0.5 and len(lines) > 2:
        score *= 0.9
        feedback.append("Many lines exceed 200 characters; consider adding line breaks.")

    # JSON clarity: check nesting depth
    if fmt == ContentFormat.JSON:
        try:
            parsed = json.loads(content)
            depth = _json_depth(parsed)
            if depth > 6:
                score *= 0.85
                feedback.append(f"Deeply nested JSON (depth {depth}). Consider flattening.")
        except (json.JSONDecodeError, ValueError):
            pass

    if not feedback:
        feedback.append("Clarity: content is well-structured and readable.")

    return max(0.0, min(1.0, score)), feedback


def _json_depth(obj: Any, current: int = 0) -> int:
    """Calculate the nesting depth of a JSON object."""
    if isinstance(obj, dict):
        if not obj:
            return current + 1
        return max(_json_depth(v, current + 1) for v in obj.values())
    elif isinstance(obj, list):
        if not obj:
            return current + 1
        return max(_json_depth(v, current + 1) for v in obj)
    return current


def _score_validity(content: str, fmt: ContentFormat, rubric: Rubric) -> tuple[float, list[str]]:
    """Score structural validity and correctness."""
    score = 1.0
    feedback: list[str] = []

    if fmt == ContentFormat.JSON:
        try:
            parsed = json.loads(content)
            # Schema validation (lightweight)
            if rubric.schema and isinstance(parsed, dict):
                schema_props = rubric.schema.get("properties", {})
                schema_required = rubric.schema.get("required", [])
                for req_field in schema_required:
                    if req_field not in parsed:
                        score *= 0.8
                        feedback.append(f"Schema violation: missing required field '{req_field}'.")
                for prop_name, prop_def in schema_props.items():
                    if prop_name in parsed:
                        expected_type = prop_def.get("type")
                        if expected_type and not _check_json_type(parsed[prop_name], expected_type):
                            score *= 0.85
                            feedback.append(
                                f"Schema violation: '{prop_name}' should be {expected_type}."
                            )
            feedback.append("Valid JSON structure.") if score == 1.0 else None
        except (json.JSONDecodeError, ValueError) as e:
            score = 0.1
            feedback.append(f"Invalid JSON: {str(e)[:80]}.")
    elif rubric.expected_format and rubric.expected_format.lower() == "json" and fmt != ContentFormat.JSON:
        # Rubric expected JSON but content didn't parse as JSON
        try:
            json.loads(content)
        except (json.JSONDecodeError, ValueError) as e:
            score *= 0.2
            feedback.append(f"Expected JSON but content is invalid: {str(e)[:80]}.")

    elif fmt == ContentFormat.MARKDOWN:
        # Check for unclosed code blocks
        code_fences = content.count("```")
        if code_fences % 2 != 0:
            score *= 0.8
            feedback.append("Unclosed code block (``` count is odd).")
        # Check for broken links
        links = re.findall(r"\[([^\]]*)\]\(([^)]*)\)", content)
        empty_links = [text for text, url in links if not url.strip()]
        if empty_links:
            score *= 0.9
            feedback.append(f"Found {len(empty_links)} link(s) with empty URLs.")

    elif fmt == ContentFormat.CODE:
        # Check bracket balance
        openers = sum(content.count(c) for c in "({[")
        closers = sum(content.count(c) for c in ")}]")
        if openers != closers:
            diff = abs(openers - closers)
            score *= max(0.5, 1.0 - diff * 0.1)
            feedback.append(f"Unbalanced brackets/parentheses (diff: {diff}).")
        # Check for syntax-like patterns
        if "def " in content or "class " in content:
            # Python-like: check for colons after def/class
            defs = re.findall(r"(def |class )\w+.*", content)
            missing_colon = [d for d in defs if not d.strip().endswith(":") and ":" not in d]
            if len(missing_colon) > len(defs) * 0.5 and defs:
                score *= 0.85
                feedback.append("Some function/class definitions may be missing colons.")

    # Universal: check for placeholder/lorem content
    placeholders = ["lorem ipsum", "todo", "fixme", "placeholder", "xxx", "tbd"]
    content_lower = content.lower()
    found_placeholders = [p for p in placeholders if p in content_lower]
    if found_placeholders:
        score *= 0.85
        feedback.append(f"Contains placeholder text: {', '.join(found_placeholders)}.")

    if not feedback:
        feedback.append("Validity: content is structurally sound.")

    # Filter out None values from conditional appends
    feedback = [f for f in feedback if f is not None]

    return max(0.0, min(1.0, score)), feedback


def _check_json_type(value: Any, expected: str) -> bool:
    """Check if a value matches a JSON schema type."""
    type_map = {
        "string": str,
        "number": (int, float),
        "integer": int,
        "boolean": bool,
        "array": list,
        "object": dict,
    }
    expected_type = type_map.get(expected)
    if expected_type is None:
        return True
    return isinstance(value, expected_type)


# ── Quality Rating ──────────────────────────────────────────────────────────

def _get_quality_rating(score: float) -> str:
    """Map a weighted score to a quality rating label."""
    for label, threshold in QUALITY_THRESHOLDS.items():
        if score >= threshold:
            return label
    return "failing"


# ── NLP Feedback Generation (Bonus) ────────────────────────────────────────

def generate_nlp_feedback(scores: dict[str, float], fmt: ContentFormat) -> str:
    """Generate a natural-language summary of the scoring results."""
    parts: list[str] = []

    strongest = max(scores, key=scores.get)  # type: ignore[arg-type]
    weakest = min(scores, key=scores.get)  # type: ignore[arg-type]

    dim_labels = {
        "completeness": "completeness",
        "format_compliance": "format compliance",
        "coverage": "topic coverage",
        "clarity": "clarity and readability",
        "validity": "structural validity",
    }

    parts.append(
        f"This {fmt.value} submission scores strongest in "
        f"{dim_labels.get(strongest, strongest)} ({scores[strongest]:.0%}) "
        f"and weakest in {dim_labels.get(weakest, weakest)} ({scores[weakest]:.0%})."
    )

    low_dims = [d for d, s in scores.items() if s < 0.6]
    if low_dims:
        labels = [dim_labels.get(d, d) for d in low_dims]
        parts.append(f"Priority improvements needed in: {', '.join(labels)}.")
    else:
        parts.append("All dimensions meet acceptable thresholds.")

    return " ".join(parts)


# ── Main Scorer Class ──────────────────────────────────────────────────────

_DIMENSION_SCORERS = {
    "completeness": _score_completeness,
    "format_compliance": _score_format_compliance,
    "coverage": _score_coverage,
    "clarity": _score_clarity,
    "validity": _score_validity,
}


class QualityScorer:
    """Multi-dimensional quality scorer for structured outputs."""

    def __init__(
        self,
        weights: Optional[dict[str, float]] = None,
        pass_threshold: float = DEFAULT_PASS_THRESHOLD,
    ):
        self.weights = weights or DIMENSION_WEIGHTS.copy()
        self.pass_threshold = pass_threshold

        # Validate weights sum to ~1.0
        total = sum(self.weights.values())
        if not (0.99 <= total <= 1.01):
            raise ValueError(f"Dimension weights must sum to 1.0, got {total:.4f}")

    def score(
        self,
        submission: str,
        rubric: Optional[Rubric | dict[str, Any]] = None,
    ) -> ScoringResult:
        """Score a single submission against a rubric."""
        t0 = time.perf_counter()

        # Normalize rubric
        if rubric is None:
            rubric_obj = Rubric()
        elif isinstance(rubric, dict):
            rubric_obj = Rubric.from_dict(rubric)
        else:
            rubric_obj = rubric

        # Detect format
        fmt = detect_format(submission)

        # Override pass threshold from rubric if set
        threshold = rubric_obj.pass_threshold or self.pass_threshold

        # Score each dimension
        all_scores: dict[str, float] = {}
        all_feedback: list[str] = []

        for dim_name, scorer_fn in _DIMENSION_SCORERS.items():
            dim_score, dim_feedback = scorer_fn(submission, fmt, rubric_obj)
            all_scores[dim_name] = dim_score
            all_feedback.extend(dim_feedback)

        # Calculate weighted score
        weighted = sum(
            all_scores[dim] * self.weights[dim] for dim in self.weights
        )

        # NLP summary
        nlp_summary = generate_nlp_feedback(all_scores, fmt)
        all_feedback.append(nlp_summary)

        elapsed_ms = (time.perf_counter() - t0) * 1000

        return ScoringResult(
            weighted_score=weighted,
            quality_rating=_get_quality_rating(weighted),
            scores=all_scores,
            feedback=all_feedback,
            pass_threshold=weighted >= threshold,
            detected_format=fmt.value,
            scoring_time_ms=elapsed_ms,
        )

    def score_batch(
        self,
        submissions: list[tuple[str, Optional[Rubric | dict[str, Any]]]],
    ) -> list[ScoringResult]:
        """Score multiple submissions. Designed for 100 submissions < 10s."""
        return [self.score(sub, rubric) for sub, rubric in submissions]
