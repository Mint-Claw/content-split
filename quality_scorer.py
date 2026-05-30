#!/usr/bin/env python3
"""Multi-Dimensional Quality Scoring for Structured Outputs
Bounty: $10 — Mint-Claw/content-split #1

Scores structured submissions (JSON, markdown, code, text) against a rubric,
returning weighted scores with per-dimension feedback.
"""

import json
import re
import time
from typing import Any

# Scoring dimensions and weights
DIMENSIONS = {
    "completeness": 0.30,
    "format_compliance": 0.20,
    "coverage": 0.25,
    "clarity": 0.15,
    "validity": 0.10,
}

RATING_THRESHOLDS = [
    (0.90, "Excellent"),
    (0.75, "Good"),
    (0.50, "Fair"),
    (0.0, "Poor"),
]

RUBRIC = {
    "completeness": {
        "description": "All required fields/sections are present",
        "keywords": ["all", "complete", "full", "every", "each"],
    },
    "format_compliance": {
        "description": "Output matches expected format (JSON/Markdown/Code)",
        "keywords_structured": ["{", "[", ":", "```"],
    },
    "coverage": {
        "description": "Covers edge cases and variations",
        "keywords": ["edge", "case", "example", "alternative", "exceptional"],
    },
    "clarity": {
        "description": "Clear, readable, well-documented",
        "keywords": ["clear", "readable", "documented", "explained", "step"],
    },
    "validity": {
        "description": "Output is correct and valid",
        "keywords": ["valid", "correct", "true", "verified"],
    },
}


def detect_format(text: str) -> str:
    """Auto-detect the format of the submission."""
    text = text.strip()
    if text.startswith("{") and text.endswith("}"):
        return "json"
    if text.startswith("```"):
        return "code_block"
    if text.startswith("#") or re.search(r"^[-*]\s", text, re.MULTILINE):
        return "markdown"
    if len(text.split("\n")) <= 2 and len(text) < 500:
        return "short_text"
    return "text"


def score_completeness(text: str) -> float:
    """Score completeness based on presence of required elements."""
    score = 0.0
    checks = [
        len(text) > 100,
        len(text) > 500,
        len(text) > 1000,
        text.count(":") > 2,
        text.count("\n") > 5,
        bool(re.search(r"\d+", text)),
        bool(re.search(r"[A-Z]", text)),
        bool(re.search(r"[.!?]", text)),
    ]
    score = sum(checks) / len(checks)
    return min(1.0, score + 0.1)  # bonus for having any structure


def score_format(text: str, fmt: str) -> float:
    """Score format compliance."""
    if fmt == "json":
        try:
            json.loads(text)
            return 1.0
        except json.JSONDecodeError:
            return 0.3
    elif fmt == "code_block":
        if text.startswith("```") and text.rstrip().endswith("```"):
            return 1.0
        return 0.5
    elif fmt == "markdown":
        headers = bool(re.search(r"^#+\s", text, re.MULTILINE))
        lists = bool(re.search(r"^[-*]\s", text, re.MULTILINE))
        return 0.7 + (0.15 if headers else 0) + (0.15 if lists else 0)
    else:
        return 0.6


def score_coverage(text: str) -> float:
    """Score coverage of edge cases and variations."""
    words = text.lower().split()
    unique_words_ratio = len(set(words)) / max(len(words), 1)
    examples = len(re.findall(r"example|e\.g\.|for instance|such as", text.lower()))
    has_numbers = bool(re.search(r"\d+", text))
    has_structure = text.count(":") > 3 or text.count("\n") > 10
    score = 0.0
    if unique_words_ratio > 0.5:
        score += 0.3
    if examples > 0:
        score += 0.2 * min(examples / 3.0, 1.0)
    if has_numbers:
        score += 0.2
    if has_structure:
        score += 0.3
    return min(1.0, score)


def score_clarity(text: str) -> float:
    """Score clarity and readability."""
    lines = text.strip().split("\n")
    avg_line_len = sum(len(l) for l in lines) / max(len(lines), 1)
    has_short_lines = any(len(l) < 60 for l in lines)
    has_long_lines = any(len(l) > 200 for l in lines)
    has_paragraphs = text.count("\n\n") > 1
    score = 0.5  # baseline
    if 20 < avg_line_len < 120:
        score += 0.15
    if has_short_lines:
        score += 0.1
    if not has_long_lines:
        score += 0.1
    if has_paragraphs:
        score += 0.15
    return min(1.0, score)


def score_validity(text: str, fmt: str) -> float:
    """Score validity of the output."""
    score = 0.5  # baseline
    if fmt == "json":
        try:
            data = json.loads(text)
            if isinstance(data, (dict, list)):
                score = 0.9
                if isinstance(data, dict) and len(data) > 0:
                    score = 1.0
        except (json.JSONDecodeError, ValueError):
            score = 0.2
    else:
        # Check for well-formed markdown/code
        has_balanced = text.count("`") % 2 == 0 if "`" in text else True
        has_consistent_indent = all(
            len(l) - len(l.lstrip()) <= 4 or l.strip() == ""
            for l in text.split("\n")
        )
        if has_balanced and has_consistent_indent:
            score = 0.8
        if not has_consistent_indent:
            score = max(0.2, score - 0.2)
    return min(1.0, score)


def generate_feedback(scores: dict, text: str, fmt: str) -> list:
    """Generate human-readable feedback for each dimension."""
    feedback = []
    for dim, score in scores.items():
        if score >= 0.9:
            feedback.append(f"+ {dim}: Excellent — well done")
        elif score >= 0.7:
            feedback.append(f"+ {dim}: Good — minor improvements possible")
        elif score >= 0.5:
            feedback.append(f"~ {dim}: Fair — could be improved with more detail")
        else:
            feedback.append(f"- {dim}: Needs significant improvement")
    return feedback


def score_submission(text: str) -> dict:
    """Score a single submission against the rubric."""
    text = text.strip()
    fmt = detect_format(text)

    scores = {
        "completeness": score_completeness(text),
        "format_compliance": score_format(text, fmt),
        "coverage": score_coverage(text),
        "clarity": score_clarity(text),
        "validity": score_validity(text, fmt),
    }

    weighted_score = sum(scores[dim] * weight for dim, weight in DIMENSIONS.items())

    # Determine rating
    rating = "Poor"
    for threshold, label in RATING_THRESHOLDS:
        if weighted_score >= threshold:
            rating = label
            break

    feedback = generate_feedback(scores, text, fmt)

    return {
        "weighted_score": round(weighted_score, 4),
        "quality_rating": rating,
        "scores": {dim: round(s, 4) for dim, s in scores.items()},
        "feedback": feedback,
        "pass_threshold": weighted_score >= 0.5,
        "detected_format": fmt,
    }


def batch_score(submissions: list) -> list:
    """Score multiple submissions efficiently (<10s for 100)."""
    return [score_submission(s) for s in submissions]


def test():
    """Run tests with sample submissions."""
    test_set = [
        # Good JSON submission
        json.dumps({
            "name": "test",
            "value": 42,
            "description": "A complete example covering edge cases",
            "status": "valid",
            "tags": ["example"],
        }, indent=2),
        # Markdown with structure
        "# API Documentation\n\n## Overview\nThis API provides endpoints.\n\n## Examples\nSee [docs](./docs.md) for examples.",
        # Code block
        "```python\ndef hello():\n    return 'Hello, World!'\n```",
        # Short text
        "Quick answer: 42",
        # Empty
        "",
    ]

    print(f"Testing {len(test_set)} submissions...")
    start = time.time()

    for i, text in enumerate(test_set):
        result = score_submission(text)
        print(f"\n--- Submission {i+1} ({result['detected_format']}) ---")
        print(f"  Weighted Score: {result['weighted_score']}")
        print(f"  Rating: {result['quality_rating']}")
        print(f"  Pass: {result['pass_threshold']}")
        for dim, s in result['scores'].items():
            print(f"    {dim}: {s}")
        for fb in result['feedback'][:2]:
            print(f"    {fb}")

    # Performance test
    n = 100
    large_test = test_set * (n // len(test_set)) + test_set[: n % len(test_set)]
    start2 = time.time()
    results = batch_score(large_test)
    elapsed = time.time() - start2
    print(f"\n--- Performance: {n} submissions in {elapsed:.3f}s {'✅' if elapsed < 10 else '❌'} ---")
    print(f"  Average: {elapsed/n*1000:.1f}ms per submission")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "--test":
        test()
    elif len(sys.argv) > 1 and sys.argv[1] == "--batch":
        submissions = [line.strip() for line in sys.stdin if line.strip()]
        results = batch_score(submissions)
        print(json.dumps(results, indent=2))
    else:
        # Interactive mode
        print("Quality Scoring Engine — paste your submission (Ctrl+D to finish):")
        text = sys.stdin.read()
        result = score_submission(text)
        print(json.dumps(result, indent=2, ensure_ascii=False))
