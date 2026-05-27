"""
Quality scoring for structured submissions.

The scorer is intentionally deterministic so it can run quickly without an
external AI dependency and produce stable feedback in tests.
"""

from __future__ import annotations

import ast
import json
import re
from dataclasses import dataclass
from enum import Enum
from typing import Any


class SubmissionFormat(str, Enum):
    JSON = "json"
    MARKDOWN = "markdown"
    CODE = "code"
    TEXT = "text"


DIMENSION_WEIGHTS = {
    "completeness": 0.30,
    "format_compliance": 0.20,
    "coverage": 0.25,
    "clarity": 0.15,
    "validity": 0.10,
}

QUALITY_RATINGS = (
    (0.85, "excellent"),
    (0.70, "good"),
    (0.50, "fair"),
    (0.0, "needs_improvement"),
)

DEFAULT_RUBRIC = {
    "required_fields": [],
    "required_keywords": [],
    "min_words": 20,
    "expected_format": None,
    "pass_threshold": 0.70,
}


@dataclass(frozen=True)
class SubmissionProfile:
    raw_text: str
    detected_format: SubmissionFormat
    parsed_json: Any | None
    word_count: int
    line_count: int
    headings_count: int
    bullet_count: int
    code_signal_count: int


def score_submission(submission: Any, rubric: dict[str, Any] | None = None) -> dict[str, Any]:
    """Score a submission against a rubric and return a weighted 0-1 result."""
    merged_rubric = _normalize_rubric(rubric)
    profile = _profile_submission(submission)

    scores = {
        "completeness": _score_completeness(profile, merged_rubric),
        "format_compliance": _score_format_compliance(profile, merged_rubric),
        "coverage": _score_coverage(profile, merged_rubric),
        "clarity": _score_clarity(profile),
        "validity": _score_validity(profile),
    }
    weighted_score = round(
        sum(scores[dimension] * weight for dimension, weight in DIMENSION_WEIGHTS.items()),
        4,
    )

    return {
        "weighted_score": weighted_score,
        "quality_rating": _quality_rating(weighted_score),
        "scores": scores,
        "feedback": _build_feedback(profile, merged_rubric, scores),
        "pass_threshold": weighted_score >= merged_rubric["pass_threshold"],
        "detected_format": profile.detected_format.value,
    }


def _normalize_rubric(rubric: dict[str, Any] | None) -> dict[str, Any]:
    normalized = {**DEFAULT_RUBRIC, **(rubric or {})}
    normalized["required_fields"] = _as_lower_list(normalized.get("required_fields", []))
    normalized["required_keywords"] = _as_lower_list(normalized.get("required_keywords", []))
    normalized["min_words"] = max(1, int(normalized.get("min_words") or DEFAULT_RUBRIC["min_words"]))
    normalized["pass_threshold"] = float(normalized.get("pass_threshold") or DEFAULT_RUBRIC["pass_threshold"])

    expected_format = normalized.get("expected_format")
    if expected_format:
        normalized["expected_format"] = str(expected_format).lower()

    return normalized


def _as_lower_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [value.lower()]
    return [str(item).lower() for item in value]


def _profile_submission(submission: Any) -> SubmissionProfile:
    parsed_json = submission if isinstance(submission, (dict, list)) else None
    raw_text = json.dumps(submission, sort_keys=True) if parsed_json is not None else str(submission or "")

    if parsed_json is None:
        try:
            parsed_json = json.loads(raw_text)
        except (TypeError, json.JSONDecodeError):
            parsed_json = None

    detected_format = _detect_format(raw_text, parsed_json)
    words = re.findall(r"[A-Za-z0-9_'-]+", raw_text)
    lines = [line for line in raw_text.splitlines() if line.strip()]

    return SubmissionProfile(
        raw_text=raw_text,
        detected_format=detected_format,
        parsed_json=parsed_json,
        word_count=len(words),
        line_count=len(lines),
        headings_count=len(re.findall(r"^\s{0,3}#{1,6}\s+", raw_text, re.MULTILINE)),
        bullet_count=len(re.findall(r"^\s*[-*+]\s+", raw_text, re.MULTILINE)),
        code_signal_count=len(re.findall(r"\b(def|class|function|const|let|var|import|return)\b|[{};]", raw_text)),
    )


def _detect_format(raw_text: str, parsed_json: Any | None) -> SubmissionFormat:
    if parsed_json is not None:
        return SubmissionFormat.JSON

    stripped = raw_text.strip()
    if not stripped:
        return SubmissionFormat.TEXT

    markdown_signals = [
        bool(re.search(r"^\s{0,3}#{1,6}\s+", raw_text, re.MULTILINE)),
        bool(re.search(r"^\s*[-*+]\s+", raw_text, re.MULTILINE)),
        "```" in raw_text,
        bool(re.search(r"\[[^\]]+\]\([^)]+\)", raw_text)),
    ]
    if sum(markdown_signals) >= 2:
        return SubmissionFormat.MARKDOWN

    try:
        ast.parse(raw_text)
        if re.search(r"\b(def|class|import|return)\b", raw_text):
            return SubmissionFormat.CODE
    except SyntaxError:
        pass

    if re.search(r"\b(function|const|let|var|return)\b", raw_text) and re.search(r"[{};]", raw_text):
        return SubmissionFormat.CODE

    return SubmissionFormat.TEXT


def _score_completeness(profile: SubmissionProfile, rubric: dict[str, Any]) -> float:
    required_fields = rubric["required_fields"]
    if required_fields:
        if isinstance(profile.parsed_json, dict):
            present = sum(1 for field in required_fields if field in _flatten_json_keys(profile.parsed_json))
        else:
            lower_text = profile.raw_text.lower()
            present = sum(1 for field in required_fields if field in lower_text)
        field_score = present / len(required_fields)
    else:
        field_score = 1.0

    length_score = min(1.0, profile.word_count / rubric["min_words"])
    return round((field_score * 0.7) + (length_score * 0.3), 4)


def _score_format_compliance(profile: SubmissionProfile, rubric: dict[str, Any]) -> float:
    expected_format = rubric.get("expected_format")
    if expected_format:
        return 1.0 if profile.detected_format.value == expected_format else 0.25

    if profile.detected_format == SubmissionFormat.JSON:
        return 1.0 if profile.parsed_json is not None else 0.0
    if profile.detected_format == SubmissionFormat.MARKDOWN:
        return min(1.0, 0.45 + profile.headings_count * 0.25 + profile.bullet_count * 0.05)
    if profile.detected_format == SubmissionFormat.CODE:
        return 0.9 if _is_parseable_python(profile.raw_text) else 0.75
    return 0.85 if profile.word_count >= 10 else 0.45


def _score_coverage(profile: SubmissionProfile, rubric: dict[str, Any]) -> float:
    keywords = rubric["required_keywords"]
    if not keywords:
        return 1.0

    lower_text = profile.raw_text.lower()
    matched = sum(1 for keyword in keywords if keyword in lower_text)
    return round(matched / len(keywords), 4)


def _score_clarity(profile: SubmissionProfile) -> float:
    if profile.word_count == 0:
        return 0.0

    avg_words_per_line = profile.word_count / max(1, profile.line_count)
    structure_bonus = min(0.25, (profile.headings_count * 0.08) + (profile.bullet_count * 0.03))

    if avg_words_per_line <= 25:
        readability = 0.75
    elif avg_words_per_line <= 40:
        readability = 0.60
    else:
        readability = 0.45

    return round(min(1.0, readability + structure_bonus), 4)


def _score_validity(profile: SubmissionProfile) -> float:
    if not profile.raw_text.strip():
        return 0.0
    if profile.detected_format == SubmissionFormat.JSON:
        return 1.0 if profile.parsed_json is not None else 0.0
    if profile.detected_format == SubmissionFormat.CODE:
        return 0.95 if _is_parseable_python(profile.raw_text) else 0.75
    return 0.9


def _flatten_json_keys(value: Any, prefix: str = "") -> set[str]:
    keys: set[str] = set()
    if isinstance(value, dict):
        for key, child in value.items():
            normalized_key = str(key).lower()
            dotted = f"{prefix}.{normalized_key}" if prefix else normalized_key
            keys.add(normalized_key)
            keys.add(dotted)
            keys.update(_flatten_json_keys(child, dotted))
    elif isinstance(value, list):
        for item in value:
            keys.update(_flatten_json_keys(item, prefix))
    return keys


def _is_parseable_python(raw_text: str) -> bool:
    try:
        ast.parse(raw_text)
    except SyntaxError:
        return False
    return True


def _quality_rating(weighted_score: float) -> str:
    for threshold, rating in QUALITY_RATINGS:
        if weighted_score >= threshold:
            return rating
    return "needs_improvement"


def _build_feedback(profile: SubmissionProfile, rubric: dict[str, Any], scores: dict[str, float]) -> list[str]:
    feedback: list[str] = [f"Detected submission format: {profile.detected_format.value}."]

    if scores["completeness"] < 0.7:
        feedback.append("Completeness is low; add the required fields and enough detail to satisfy the rubric.")
    else:
        feedback.append("Completeness is strong against the configured rubric.")

    if scores["coverage"] < 1.0 and rubric["required_keywords"]:
        lower_text = profile.raw_text.lower()
        missing = [keyword for keyword in rubric["required_keywords"] if keyword not in lower_text]
        feedback.append(f"Missing required coverage keywords: {', '.join(missing)}.")

    expected_format = rubric.get("expected_format")
    if expected_format and profile.detected_format.value != expected_format:
        feedback.append(f"Expected {expected_format} but detected {profile.detected_format.value}.")

    if scores["clarity"] < 0.65:
        feedback.append("Clarity can improve with shorter lines, headings, or bullet points.")

    if scores["validity"] < 0.8:
        feedback.append("Validity is weak; check syntax and structural correctness.")

    return feedback
