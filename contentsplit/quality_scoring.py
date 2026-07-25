"""
Multi-Dimensional Quality Scoring for Structured Outputs.

Build an algorithm scoring structured submissions (JSON, markdown, code, text)
against a rubric returning a 0-1 weighted score with per-dimension feedback.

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

# Define dimension weights
DIMENSION_WEIGHTS = {
    "completeness": 0.30,
    "format_compliance": 0.20,
    "coverage": 0.25,
    "clarity": 0.15,
    "validity": 0.10,
}

# Quality rating thresholds
RATING_THRESHOLDS = [
    (0.9, "Excellent"),
    (0.75, "Good"),
    (0.6, "Fair"),
    (0.4, "Poor"),
    (0.0, "Fail"),
]

def score_completeness(submission: Any, rubric: Dict[str, Any]) -> Tuple[float, str]:
    """
    Score completeness by checking presence of required keys or sections.
    rubric should specify required keys or fields.
    """
    feedback = []
    required_keys = rubric.get("required_keys", [])
    if not required_keys:
        return 1.0, "No completeness requirements specified."

    found = 0
    for key in required_keys:
        if isinstance(submission, dict) and key in submission:
            found += 1
        else:
            feedback.append(f"Missing required key: '{key}'.")

    score = found / len(required_keys)
    return score, "Completeness score based on presence of required keys."

def score_format_compliance(submission: Any, rubric: Dict[str, Any]) -> Tuple[float, str]:
    """
    Score format compliance by checking if submission matches expected format.
    rubric can specify format type and regex patterns or JSON schema keys.
    """
    feedback = []
    expected_format = rubric.get("format", "").lower()
    if not expected_format:
        return 1.0, "No format compliance requirements specified."

    if expected_format == "json":
        # Check if submission is valid JSON or dict
        if isinstance(submission, dict):
            return 1.0, "Submission is valid JSON object."
        try:
            json.loads(submission)  # if string
            return 1.0, "Submission is valid JSON string."
        except Exception:
            return 0.0, "Submission is not valid JSON."

    elif expected_format == "markdown":
        # Basic check: presence of markdown headers or formatting
        if isinstance(submission, str):
            if re.search(r"^#{1,6} ", submission, re.MULTILINE):
                return 1.0, "Submission contains markdown headers."
            else:
                return 0.5, "Submission lacks markdown headers."
        else:
            return 0.0, "Submission is not a string for markdown format."

    elif expected_format == "code":
        # Check for code-like patterns (e.g. function definitions)
        if isinstance(submission, str):
            if re.search(r"\bdef\b|\bclass\b|{|}", submission):
                return 1.0, "Submission contains code-like patterns."
            else:
                return 0.3, "Submission lacks code-like patterns."
        else:
            return 0.0, "Submission is not a string for code format."

    else:
        return 0.5, f"Format compliance check not implemented for '{expected_format}'."

def score_coverage(submission: Any, rubric: Dict[str, Any]) -> Tuple[float, str]:
    """
    Score coverage by checking if submission covers required topics or keys.
    rubric should specify topics or keys expected.
    """
    required_topics = rubric.get("required_topics", [])
    if not required_topics:
        return 1.0, "No coverage requirements specified."

    found = 0
    text = ""
    if isinstance(submission, dict):
        # Flatten dict values to string
        text = json.dumps(submission).lower()
    elif isinstance(submission, str):
        text = submission.lower()
    else:
        text = str(submission).lower()

    for topic in required_topics:
        if topic.lower() in text:
            found += 1

    score = found / len(required_topics)
    return score, "Coverage score based on presence of required topics."

def score_clarity(submission: Any, rubric: Dict[str, Any]) -> Tuple[float, str]:
    """
    Score clarity by checking length, sentence structure, and readability heuristics.
    """
    text = ""
    if isinstance(submission, dict):
        text = json.dumps(submission)
    elif isinstance(submission, str):
        text = submission
    else:
        text = str(submission)

    # Simple heuristics: average sentence length, presence of complex words
    sentences = re.split(r'[.!?]+', text)
    sentences = [s.strip() for s in sentences if s.strip()]
    if not sentences:
        return 0.0, "No sentences found for clarity scoring."

    avg_sentence_len = sum(len(s.split()) for s in sentences) / len(sentences)
    if avg_sentence_len < 8:
        score = 1.0
        feedback = "Sentences are concise and clear."
    elif avg_sentence_len < 15:
        score = 0.75
        feedback = "Sentences are moderately clear."
    else:
        score = 0.4
        feedback = "Sentences are long and may reduce clarity."

    return score, feedback

def score_validity(submission: Any, rubric: Dict[str, Any]) -> Tuple[float, str]:
    """
    Score validity by checking logical consistency or correctness.
    For now, basic checks: no empty submission, no obvious contradictions.
    """
    if not submission:
        return 0.0, "Submission is empty."

    # Check for contradictory phrases (simple heuristic)
    text = ""
    if isinstance(submission, dict):
        text = json.dumps(submission).lower()
    elif isinstance(submission, str):
        text = submission.lower()
    else:
        text = str(submission).lower()

    contradictions = ["not true", "false", "incorrect", "no evidence", "contradictory"]
    for phrase in contradictions:
        if phrase in text:
            return 0.3, f"Found contradictory phrase: '{phrase}'."

    return 1.0, "No obvious contradictions found."

def quality_rating(weighted_score: float) -> str:
    """Return quality rating string based on weighted score."""
    for threshold, rating in RATING_THRESHOLDS:
        if weighted_score >= threshold:
            return rating
    return "Fail"

def score_submission(submission: Any, rubric: Dict[str, Any]) -> Dict[str, Any]:
    """
    Score a submission against a rubric.

    Returns a dict with:
    - weighted_score: float
    - quality_rating: str
    - scores: dict of dimension scores
    - feedback: list of strings
    - pass_threshold: bool (weighted_score >= 0.6)
    """
    scores = {}
    feedback = []

    # Score each dimension
    c_score, c_fb = score_completeness(submission, rubric)
    scores["completeness"] = c_score
    if c_score < 1.0:
        feedback.append(c_fb)

    f_score, f_fb = score_format_compliance(submission, rubric)
    scores["format_compliance"] = f_score
    if f_score < 1.0:
        feedback.append(f_fb)

    cov_score, cov_fb = score_coverage(submission, rubric)
    scores["coverage"] = cov_score
    if cov_score < 1.0:
        feedback.append(cov_fb)

    cl_score, cl_fb = score_clarity(submission, rubric)
    scores["clarity"] = cl_score
    if cl_score < 1.0:
        feedback.append(cl_fb)

    v_score, v_fb = score_validity(submission, rubric)
    scores["validity"] = v_score
    if v_score < 1.0:
        feedback.append(v_fb)

    # Compute weighted score
    weighted_score = sum(scores[dim] * weight for dim, weight in DIMENSION_WEIGHTS.items())

    # Determine pass threshold (>= 0.6)
    pass_threshold = weighted_score >= 0.6

    return {
        "weighted_score": round(weighted_score, 3),
        "quality_rating": quality_rating(weighted_score),
        "scores": {dim: round(score, 3) for dim, score in scores.items()},
        "feedback": feedback,
        "pass_threshold": pass_threshold,
    }
