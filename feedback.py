"""NLP-based feedback generation for quality scoring dimensions.

Generates human-readable feedback strings per dimension based on scores
and content analysis. Uses heuristics and templates — no ML dependencies.
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional


# ---------------------------------------------------------------------------
# Feedback templates per dimension and score band
# ---------------------------------------------------------------------------

_TEMPLATES: Dict[str, Dict[str, List[str]]] = {
    "completeness": {
        "high": [
            "All required fields/sections are present.",
            "Submission is fully complete with all expected components.",
        ],
        "mid": [
            "Some required fields/sections are missing ({missing}).",
            "Partially complete — {found}/{total} required elements found.",
        ],
        "low": [
            "Most required fields/sections are absent ({missing}).",
            "Submission is largely incomplete — only {found}/{total} elements present.",
        ],
        "zero": [
            "No required fields or sections were found.",
            "Submission appears empty or entirely off-rubric.",
        ],
    },
    "format_compliance": {
        "high": [
            "Content is well-structured and follows the expected {fmt} format.",
            "Format compliance is excellent — proper {fmt} structure throughout.",
        ],
        "mid": [
            "Format is mostly correct but has some structural issues.",
            "Content partially follows {fmt} conventions; some improvements needed.",
        ],
        "low": [
            "Significant format issues detected — content does not follow {fmt} conventions well.",
            "Structure is weak; consider reformatting as proper {fmt}.",
        ],
        "zero": [
            "Content does not conform to any recognisable structured format.",
            "No format compliance detected.",
        ],
    },
    "coverage": {
        "high": [
            "Excellent topic coverage — {covered}/{total} key topics addressed.",
            "Content thoroughly covers the expected subject matter.",
        ],
        "mid": [
            "Moderate coverage — {covered}/{total} topics addressed. Missing: {missing}.",
            "Some key topics are covered but gaps remain.",
        ],
        "low": [
            "Low coverage — only {covered}/{total} expected topics found. Missing: {missing}.",
            "Most expected topics are not addressed.",
        ],
        "zero": [
            "None of the expected topics or keywords were found.",
            "Content does not appear to address the rubric topics.",
        ],
    },
    "clarity": {
        "high": [
            "Writing is clear and readable (avg sentence length: {avg_sent_len} words).",
            "Content is well-written with good readability.",
        ],
        "mid": [
            "Readability is acceptable but could be improved (avg sentence length: {avg_sent_len} words).",
            "Some sentences are overly complex; consider simplifying.",
        ],
        "low": [
            "Readability is poor — sentences are too long or vocabulary is inconsistent.",
            "Content is difficult to read (avg sentence length: {avg_sent_len} words).",
        ],
        "zero": [
            "Content is unreadable or too short to assess clarity.",
            "No meaningful text to evaluate for clarity.",
        ],
    },
    "validity": {
        "high": [
            "All data values are valid and consistent.",
            "No validity issues detected — types and ranges are correct.",
        ],
        "mid": [
            "Some validity issues found: {issues}.",
            "Most data is valid but {issue_count} issue(s) detected.",
        ],
        "low": [
            "Multiple validity problems: {issues}.",
            "Significant data quality issues — {issue_count} problems found.",
        ],
        "zero": [
            "Data is entirely invalid or could not be checked.",
            "No valid data found in submission.",
        ],
    },
}


def _score_band(score: float) -> str:
    """Map a 0-1 score to a feedback band."""
    if score >= 0.85:
        return "high"
    if score >= 0.50:
        return "mid"
    if score > 0.0:
        return "low"
    return "zero"


def generate_feedback(
    dimension: str,
    score: float,
    context: Optional[Dict] = None,
) -> str:
    """Generate a human-readable feedback string for a single dimension.

    Args:
        dimension: One of the five scoring dimensions.
        score: The 0-1 score for this dimension.
        context: Optional dict with extra info for template interpolation.
            Supported keys vary by dimension (e.g. ``missing``, ``found``,
            ``total``, ``fmt``, ``covered``, ``avg_sent_len``, ``issues``,
            ``issue_count``).

    Returns:
        A feedback string.
    """
    ctx = context or {}
    band = _score_band(score)
    templates = _TEMPLATES.get(dimension, _TEMPLATES["completeness"])
    template_list = templates.get(band, templates.get("mid", ["Score: {score:.2f}"]))

    # Pick first template (deterministic)
    template = template_list[0]

    # Safe format — ignore missing keys
    try:
        return template.format(score=score, **ctx)
    except KeyError:
        # Fallback: strip unresolved placeholders
        return re.sub(r"\{[^}]+\}", "N/A", template)


def generate_all_feedback(
    scores: Dict[str, float],
    contexts: Optional[Dict[str, Dict]] = None,
) -> List[str]:
    """Generate feedback strings for all dimensions.

    Args:
        scores: Dimension name -> score mapping.
        contexts: Optional per-dimension context dicts.

    Returns:
        List of feedback strings, one per dimension.
    """
    contexts = contexts or {}
    feedback: List[str] = []
    for dim in ["completeness", "format_compliance", "coverage", "clarity", "validity"]:
        s = scores.get(dim, 0.0)
        ctx = contexts.get(dim, {})
        fb = generate_feedback(dim, s, ctx)
        feedback.append(f"[{dim}] {fb}")
    return feedback
