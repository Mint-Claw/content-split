"""
Multi-Dimensional Quality Scoring for Structured Outputs.

Provides a function to score structured submissions (JSON, markdown, code, text)
against a rubric returning a weighted score with per-dimension feedback.

Dimensions:
- Completeness (0.30)
- Format Compliance (0.20)
- Coverage (0.25)
- Clarity (0.15)
- Validity (0.10)

Output:
{
  weighted_score: float,
  quality_rating: str,
  scores: {dim: float},
  feedback: [str],
  pass_threshold: bool
}
"""

import json
import re
from typing import Any, Dict, List, Tuple, Union

def score_completeness(submission: Any, rubric: Dict[str, Any]) -> Tuple[float, str]:
    """
    Score Completeness: how much of the required content is present.
    For JSON, check required keys; for text, check length ratio.
    """
    required_keys = rubric.get("required_keys", [])
    if isinstance(submission, dict):
        present = sum(1 for k in required_keys if k in submission)
        total = len(required_keys)
        score = present / total if total > 0 else 1.0
        feedback = f"Completeness: {present}/{total} required keys present."
        return score, feedback
    elif isinstance(submission, str):
        min_length = rubric.get("min_length", 0)
        length = len(submission)
        score = min(1.0, length / min_length) if min_length > 0 else 1.0
        feedback = f"Completeness: content length {length} vs minimum {min_length}."
        return score, feedback
    else:
        return 1.0, "Completeness: no specific checks applied."

def score_format_compliance(submission: Any, rubric: Dict[str, Any]) -> Tuple[float, str]:
    """
    Score Format Compliance: check if submission matches expected format.
    For JSON, check schema keys and types; for markdown, check headings.
    """
    expected_format = rubric.get("format", "json")
    if expected_format == "json" and isinstance(submission, dict):
        expected_keys = rubric.get("expected_keys", {})
        total = len(expected_keys)
        if total == 0:
            return 1.0, "Format Compliance: no expected keys specified."
        correct = 0
        for k, t in expected_keys.items():
            if k in submission:
                if t == "any" or isinstance(submission[k], t):
                    correct += 1
        score = correct / total
        feedback = f"Format Compliance: {correct}/{total} keys match expected types."
        return score, feedback
    elif expected_format == "markdown" and isinstance(submission, str):
        headings = re.findall(r"^#+\s", submission, re.MULTILINE)
        min_headings = rubric.get("min_headings", 1)
        score = min(1.0, len(headings) / min_headings) if min_headings > 0 else 1.0
        feedback = f"Format Compliance: found {len(headings)} headings, minimum {min_headings}."
        return score, feedback
    else:
        return 1.0, "Format Compliance: no specific checks applied."

def score_coverage(submission: Any, rubric: Dict[str, Any]) -> Tuple[float, str]:
    """
    Score Coverage: how well the submission covers the topics or keys.
    For JSON, check coverage of keys; for text, check keyword presence.
    """
    keywords = rubric.get("keywords", [])
    if isinstance(submission, dict):
        keys = submission.keys()
        covered = sum(1 for k in keywords if k in keys)
        total = len(keywords)
        score = covered / total if total > 0 else 1.0
        feedback = f"Coverage: {covered}/{total} keywords present."
        return score, feedback
    elif isinstance(submission, str):
        text = submission.lower()
        found = sum(1 for kw in keywords if kw.lower() in text)
        total = len(keywords)
        score = found / total if total > 0 else 1.0
        feedback = f"Coverage: {found}/{total} keywords found."
        return score, feedback
    else:
        return 1.0, "Coverage: no specific checks applied."

def score_clarity(submission: Any, rubric: Dict[str, Any]) -> Tuple[float, str]:
    """
    Score Clarity: estimate clarity by average sentence length and presence of jargon.
    """
    if not isinstance(submission, str):
        return 1.0, "Clarity: non-text submission, assumed clear."
    sentences = re.split(r"[.!?]+", submission)
    sentences = [s.strip() for s in sentences if s.strip()]
    if not sentences:
        return 0.0, "Clarity: no sentences found."
    avg_len = sum(len(s.split()) for s in sentences) / len(sentences)
    max_avg_len = rubric.get("max_avg_sentence_length", 20)
    score = max(0.0, 1.0 - (avg_len - max_avg_len) / max_avg_len) if avg_len > max_avg_len else 1.0
    jargon_terms = rubric.get("jargon_terms", [])
    jargon_count = sum(submission.lower().count(term.lower()) for term in jargon_terms)
    jargon_penalty = min(0.3, 0.05 * jargon_count)
    score = max(0.0, score - jargon_penalty)
    feedback = f"Clarity: avg sentence length {avg_len:.1f}, jargon penalty {jargon_penalty:.2f}."
    return score, feedback

def score_validity(submission: Any, rubric: Dict[str, Any]) -> Tuple[float, str]:
    """
    Score Validity: check for JSON parseability or markdown syntax.
    """
    expected_format = rubric.get("format", "json")
    if expected_format == "json":
        if isinstance(submission, dict):
            return 1.0, "Validity: valid JSON object."
        try:
            json.loads(submission) if isinstance(submission, str) else None
            return 1.0, "Validity: valid JSON string."
        except Exception:
            return 0.0, "Validity: invalid JSON."
    elif expected_format == "markdown":
        if not isinstance(submission, str):
            return 0.0, "Validity: expected markdown string."
        # Basic check: presence of at least one heading
        if re.search(r"^#+\s", submission, re.MULTILINE):
            return 1.0, "Validity: markdown headings found."
        else:
            return 0.0, "Validity: no markdown headings found."
    else:
        return 1.0, "Validity: no specific checks applied."

def quality_rating(score: float) -> str:
    """Convert weighted score to quality rating."""
    if score >= 0.9:
        return "Excellent"
    elif score >= 0.75:
        return "Good"
    elif score >= 0.5:
        return "Fair"
    else:
        return "Poor"

def score_submission(submission: Union[str, dict], rubric: Dict[str, Any]) -> Dict[str, Any]:
    """
    Score a submission against the rubric.

    Returns a dict with:
    - weighted_score: float
    - quality_rating: str
    - scores: dict of dimension scores
    - feedback: list of strings
    - pass_threshold: bool (weighted_score >= 0.6)
    """
    scores = {}
    feedback = []

    c_score, c_fb = score_completeness(submission, rubric)
    scores["completeness"] = c_score
    feedback.append(c_fb)

    f_score, f_fb = score_format_compliance(submission, rubric)
    scores["format_compliance"] = f_score
    feedback.append(f_fb)

    cov_score, cov_fb = score_coverage(submission, rubric)
    scores["coverage"] = cov_score
    feedback.append(cov_fb)

    cl_score, cl_fb = score_clarity(submission, rubric)
    scores["clarity"] = cl_score
    feedback.append(cl_fb)

    v_score, v_fb = score_validity(submission, rubric)
    scores["validity"] = v_score
    feedback.append(v_fb)

    weights = {
        "completeness": 0.30,
        "format_compliance": 0.20,
        "coverage": 0.25,
        "clarity": 0.15,
        "validity": 0.10,
    }

    weighted_score = sum(scores[dim] * weight for dim, weight in weights.items())
    rating = quality_rating(weighted_score)
    pass_threshold = weighted_score >= 0.6

    return {
        "weighted_score": round(weighted_score, 3),
        "quality_rating": rating,
        "scores": {k: round(v, 3) for k, v in scores.items()},
        "feedback": feedback,
        "pass_threshold": pass_threshold,
    }
