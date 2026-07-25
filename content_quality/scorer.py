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

from typing import Any, Dict, List, Tuple, Union
import json
import re

DimensionWeights = {
    "completeness": 0.30,
    "format_compliance": 0.20,
    "coverage": 0.25,
    "clarity": 0.15,
    "validity": 0.10,
}

PASS_THRESHOLD = 0.7


def score_completeness(submission: Any, rubric: Dict[str, Any]) -> Tuple[float, str]:
    """
    Score completeness by checking presence of required keys or sections.
    rubric may specify required keys or required fields.
    """
    feedback = []
    score = 1.0

    if not isinstance(submission, dict):
        feedback.append("Submission is not a structured dictionary; completeness may be low.")
        return 0.0, feedback[0]

    required_keys = rubric.get("required_keys", [])
    missing_keys = [k for k in required_keys if k not in submission]
    if missing_keys:
        score -= 0.2 * len(missing_keys)
        feedback.append(f"Missing required keys: {missing_keys}")

    # Clamp score
    score = max(0.0, min(1.0, score))
    if score == 1.0:
        feedback.append("All required keys present.")
    return score, "; ".join(feedback)


def score_format_compliance(submission: Any, rubric: Dict[str, Any]) -> Tuple[float, str]:
    """
    Score format compliance by checking if submission matches expected format.
    rubric may specify expected format type: json, markdown, code, text.
    """
    feedback = []
    score = 1.0

    expected_format = rubric.get("expected_format", "").lower()
    if expected_format == "json":
        try:
            if isinstance(submission, str):
                json.loads(submission)
            else:
                json.dumps(submission)
            feedback.append("Valid JSON format.")
        except Exception:
            score = 0.0
            feedback.append("Invalid JSON format.")
    elif expected_format == "markdown":
        # Basic check: presence of markdown headers or formatting
        if isinstance(submission, str) and re.search(r"(^|\n)#{1,6} ", submission):
            feedback.append("Contains markdown headers.")
        else:
            score = 0.0
            feedback.append("Missing markdown headers or invalid markdown format.")
    elif expected_format == "code":
        # Basic check: presence of code-like patterns (e.g. def, class, semicolons)
        if isinstance(submission, str) and re.search(r"\b(def|class|;|{|})\b", submission):
            feedback.append("Contains code-like syntax.")
        else:
            score = 0.0
            feedback.append("Missing code-like syntax or invalid code format.")
    elif expected_format == "text":
        # Text is freeform, so always pass
        feedback.append("Text format assumed valid.")
    else:
        feedback.append("No expected format specified; format compliance not scored.")
        score = 1.0

    return score, "; ".join(feedback)


def score_coverage(submission: Any, rubric: Dict[str, Any]) -> Tuple[float, str]:
    """
    Score coverage by checking if submission covers required topics or keys.
    rubric may specify required_topics as list of strings.
    """
    feedback = []
    score = 1.0

    required_topics = rubric.get("required_topics", [])
    if not required_topics:
        feedback.append("No required topics specified; coverage assumed full.")
        return score, "; ".join(feedback)

    text = ""
    if isinstance(submission, dict):
        # Flatten dict values to string
        text = " ".join(str(v) for v in submission.values())
    elif isinstance(submission, str):
        text = submission
    else:
        text = str(submission)

    missing_topics = [topic for topic in required_topics if topic.lower() not in text.lower()]
    if missing_topics:
        score -= 0.2 * len(missing_topics)
        feedback.append(f"Missing coverage of topics: {missing_topics}")

    score = max(0.0, min(1.0, score))
    if score == 1.0:
        feedback.append("All required topics covered.")
    return score, "; ".join(feedback)


def score_clarity(submission: Any, rubric: Dict[str, Any]) -> Tuple[float, str]:
    """
    Score clarity by checking length, sentence structure, and presence of jargon.
    rubric may specify max_length and disallowed_terms.
    """
    feedback = []
    score = 1.0

    text = ""
    if isinstance(submission, dict):
        text = " ".join(str(v) for v in submission.values())
    elif isinstance(submission, str):
        text = submission
    else:
        text = str(submission)

    max_length = rubric.get("max_length", 10000)
    if len(text) > max_length:
        score -= 0.2
        feedback.append(f"Submission length {len(text)} exceeds max length {max_length}.")

    disallowed_terms = rubric.get("disallowed_terms", [])
    found_terms = [term for term in disallowed_terms if re.search(rf"\b{re.escape(term)}\b", text, re.I)]
    if found_terms:
        score -= 0.3
        feedback.append(f"Contains unclear or disallowed terms: {found_terms}")

    # Clamp score
    score = max(0.0, min(1.0, score))
    if score == 1.0:
        feedback.append("Submission is clear and concise.")
    return score, "; ".join(feedback)


def score_validity(submission: Any, rubric: Dict[str, Any]) -> Tuple[float, str]:
    """
    Score validity by checking if submission meets logical or domain constraints.
    rubric may specify validation functions or rules.
    Here we do a simple placeholder check.
    """
    feedback = []
    score = 1.0

    # Placeholder: if rubric has "valid_values" dict, check keys and values
    valid_values = rubric.get("valid_values", {})
    if valid_values and isinstance(submission, dict):
        for key, valid_set in valid_values.items():
            val = submission.get(key)
            if val not in valid_set:
                score -= 0.3
                feedback.append(f"Invalid value for '{key}': {val}")

    # Clamp score
    score = max(0.0, min(1.0, score))
    if score == 1.0:
        feedback.append("Submission values are valid.")
    return score, "; ".join(feedback)


def quality_rating(weighted_score: float) -> str:
    """Return a quality rating string based on weighted score."""
    if weighted_score >= 0.9:
        return "Excellent"
    elif weighted_score >= 0.8:
        return "Good"
    elif weighted_score >= 0.7:
        return "Fair"
    elif weighted_score >= 0.5:
        return "Poor"
    else:
        return "Fail"


def score_submission(submission: Any, rubric: Dict[str, Any]) -> Dict[str, Any]:
    """
    Score a submission against a rubric on multiple dimensions.

    Returns a dict with:
    - weighted_score: float
    - quality_rating: str
    - scores: dict of dimension scores
    - feedback: list of strings
    - pass_threshold: bool
    """
    scores = {}
    feedbacks = []

    c_score, c_fb = score_completeness(submission, rubric)
    scores["completeness"] = c_score
    feedbacks.append(f"Completeness: {c_fb}")

    f_score, f_fb = score_format_compliance(submission, rubric)
    scores["format_compliance"] = f_score
    feedbacks.append(f"Format Compliance: {f_fb}")

    cov_score, cov_fb = score_coverage(submission, rubric)
    scores["coverage"] = cov_score
    feedbacks.append(f"Coverage: {cov_fb}")

    cl_score, cl_fb = score_clarity(submission, rubric)
    scores["clarity"] = cl_score
    feedbacks.append(f"Clarity: {cl_fb}")

    v_score, v_fb = score_validity(submission, rubric)
    scores["validity"] = v_score
    feedbacks.append(f"Validity: {v_fb}")

    weighted_score = sum(scores[dim] * DimensionWeights[dim] for dim in DimensionWeights)
    rating = quality_rating(weighted_score)
    pass_threshold = weighted_score >= PASS_THRESHOLD

    return {
        "weighted_score": round(weighted_score, 3),
        "quality_rating": rating,
        "scores": {dim: round(score, 3) for dim, score in scores.items()},
        "feedback": feedbacks,
        "pass_threshold": pass_threshold,
    }
