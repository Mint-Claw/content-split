"""Multi-Dimensional Quality Scorer for Structured Outputs.

Scores structured submissions (JSON, markdown, code, text) against a rubric,
returning a 0-1 weighted score with per-dimension feedback.

Usage::

    from scorer import QualityScorer
    from rubric import Rubric

    rubric = Rubric(
        required_fields=["name", "description", "version"],
        keywords=["api", "authentication", "endpoints"],
    )
    scorer = QualityScorer(rubric)
    result = scorer.score('{"name": "MyAPI", "description": "REST API", "version": "1.0"}')
    print(result)
"""

from __future__ import annotations

import json
import re
import time
from typing import Any, Dict, List, Optional, Tuple

from feedback import generate_all_feedback
from formats import (
    detect_format,
    extract_code_constructs,
    extract_markdown_sections,
    parse_json_fields,
    score_format_compliance,
)
from rubric import Rubric, get_quality_rating


class ScoringResult:
    """Container for a scoring result with serialisation support."""

    __slots__ = (
        "weighted_score",
        "quality_rating",
        "scores",
        "feedback",
        "pass_threshold",
        "detected_format",
    )

    def __init__(
        self,
        weighted_score: float,
        quality_rating: str,
        scores: Dict[str, float],
        feedback: List[str],
        pass_threshold: bool,
        detected_format: str = "text",
    ) -> None:
        self.weighted_score = weighted_score
        self.quality_rating = quality_rating
        self.scores = scores
        self.feedback = feedback
        self.pass_threshold = pass_threshold
        self.detected_format = detected_format

    def to_dict(self) -> Dict[str, Any]:
        return {
            "weighted_score": round(self.weighted_score, 4),
            "quality_rating": self.quality_rating,
            "scores": {k: round(v, 4) for k, v in self.scores.items()},
            "feedback": self.feedback,
            "pass_threshold": self.pass_threshold,
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent)

    def __repr__(self) -> str:
        return (
            f"ScoringResult(weighted_score={self.weighted_score:.4f}, "
            f"rating={self.quality_rating!r}, pass={self.pass_threshold})"
        )


class QualityScorer:
    """Scores structured content against a rubric across five dimensions.

    Dimensions (default weights):
        - completeness  (0.30): required fields/sections present
        - format_compliance (0.20): structural validity for detected format
        - coverage (0.25): topic/keyword coverage against rubric
        - clarity (0.15): readability metrics
        - validity (0.10): data type/range/consistency checks

    Args:
        rubric: A :class:`Rubric` instance defining scoring criteria.
    """

    def __init__(self, rubric: Optional[Rubric] = None) -> None:
        self.rubric = rubric or Rubric()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def score(self, content: str, rubric: Optional[Rubric] = None) -> ScoringResult:
        """Score a single submission.

        Args:
            content: The raw submission text.
            rubric: Optional override rubric (uses instance rubric if None).

        Returns:
            A :class:`ScoringResult`.
        """
        r = rubric or self.rubric
        fmt = detect_format(content)

        # If rubric specifies expected format, use that for compliance scoring
        compliance_fmt = r.expected_format if r.expected_format else fmt

        scores: Dict[str, float] = {}
        contexts: Dict[str, Dict] = {}

        # Score each dimension
        s, ctx = self._score_completeness(content, fmt, r)
        scores["completeness"] = s
        contexts["completeness"] = ctx

        s = score_format_compliance(content, compliance_fmt)
        scores["format_compliance"] = s
        contexts["format_compliance"] = {"fmt": compliance_fmt}

        s, ctx = self._score_coverage(content, fmt, r)
        scores["coverage"] = s
        contexts["coverage"] = ctx

        s, ctx = self._score_clarity(content)
        scores["clarity"] = s
        contexts["clarity"] = ctx

        s, ctx = self._score_validity(content, fmt, r)
        scores["validity"] = s
        contexts["validity"] = ctx

        # Weighted aggregate
        weighted = sum(
            scores[dim] * r.weights.get(dim, 0.0) for dim in scores
        )

        rating = get_quality_rating(weighted)
        feedback = generate_all_feedback(scores, contexts)
        passed = weighted >= r.pass_threshold

        return ScoringResult(
            weighted_score=weighted,
            quality_rating=rating,
            scores=scores,
            feedback=feedback,
            pass_threshold=passed,
            detected_format=fmt,
        )

    def score_batch(
        self, submissions: List[str], rubric: Optional[Rubric] = None
    ) -> List[ScoringResult]:
        """Score multiple submissions. Optimised for throughput."""
        return [self.score(s, rubric) for s in submissions]

    # ------------------------------------------------------------------
    # Dimension scorers (private)
    # ------------------------------------------------------------------

    def _score_completeness(
        self, content: str, fmt: str, rubric: Rubric
    ) -> Tuple[float, Dict]:
        """Check presence of required fields/sections."""
        if not content.strip():
            return 0.0, {"found": 0, "total": 0, "missing": "all"}

        required = rubric.required_fields or []
        required_sections = rubric.required_sections or []
        all_required = required + required_sections

        if not all_required:
            # No explicit requirements — use heuristic based on content richness
            return self._heuristic_completeness(content, fmt), {}

        found: List[str] = []
        missing: List[str] = []
        content_lower = content.lower()

        for req in all_required:
            req_lower = req.lower()
            # Check JSON keys, markdown headings, or plain text presence
            if req_lower in content_lower:
                found.append(req)
            elif fmt == "json":
                obj, keys = parse_json_fields(content)
                if req in keys or req_lower in [k.lower() for k in keys]:
                    found.append(req)
                else:
                    missing.append(req)
            else:
                missing.append(req)

        total = len(all_required)
        score = len(found) / total if total > 0 else 0.0

        # Length bonus/penalty
        if rubric.min_length > 0 and len(content.strip()) < rubric.min_length:
            score *= 0.8
        if rubric.max_length > 0 and len(content.strip()) > rubric.max_length:
            score *= 0.9

        ctx = {
            "found": len(found),
            "total": total,
            "missing": ", ".join(missing[:5]) if missing else "none",
        }
        return min(score, 1.0), ctx

    def _heuristic_completeness(self, content: str, fmt: str) -> float:
        """Estimate completeness when no explicit requirements are given."""
        length = len(content.strip())
        if length == 0:
            return 0.0

        score = 0.0
        if fmt == "json":
            obj, keys = parse_json_fields(content)
            if obj is not None:
                n_keys = len(keys) if keys else (len(obj) if isinstance(obj, list) else 0)
                score = min(n_keys / 5.0, 1.0) * 0.7 + 0.3
            else:
                score = 0.1
        elif fmt == "markdown":
            sections = extract_markdown_sections(content)
            score = min(len(sections) / 3.0, 1.0) * 0.6 + 0.2
            if length > 200:
                score += 0.1
            if length > 500:
                score += 0.1
        elif fmt == "code":
            constructs = extract_code_constructs(content)
            n = len(constructs["functions"]) + len(constructs["classes"])
            score = min(n / 3.0, 1.0) * 0.6 + 0.2
            if length > 100:
                score += 0.1
            if length > 500:
                score += 0.1
        else:
            # Plain text
            sentences = [s.strip() for s in re.split(r"[.!?]+", content) if s.strip()]
            score = min(len(sentences) / 5.0, 1.0) * 0.5 + 0.2
            if length > 200:
                score += 0.15
            if length > 500:
                score += 0.15

        return min(score, 1.0)

    def _score_coverage(
        self, content: str, fmt: str, rubric: Rubric
    ) -> Tuple[float, Dict]:
        """Check topic/keyword coverage against rubric keywords."""
        keywords = rubric.keywords or []
        if not keywords:
            return self._heuristic_coverage(content, fmt), {}

        content_lower = content.lower()
        covered: List[str] = []
        missing: List[str] = []

        for kw in keywords:
            kw_lower = kw.lower()
            if kw_lower in content_lower:
                covered.append(kw)
            elif re.search(r"\b" + re.escape(kw_lower) + r"\b", content_lower):
                covered.append(kw)
            else:
                missing.append(kw)

        total = len(keywords)
        score = len(covered) / total if total > 0 else 0.0

        ctx = {
            "covered": len(covered),
            "total": total,
            "missing": ", ".join(missing[:5]) if missing else "none",
        }
        return score, ctx

    def _heuristic_coverage(self, content: str, fmt: str) -> float:
        """Estimate coverage when no keywords are specified."""
        if not content.strip():
            return 0.0

        words = set(re.findall(r"\b[a-zA-Z]{3,}\b", content.lower()))
        unique_ratio = len(words) / max(len(content.split()), 1)

        score = min(unique_ratio * 2.0, 0.6)

        length = len(content.strip())
        if length > 200:
            score += 0.15
        if length > 1000:
            score += 0.15
        if length > 3000:
            score += 0.10

        return min(score, 1.0)

    def _score_clarity(self, content: str) -> Tuple[float, Dict]:
        """Score readability using sentence length and vocabulary metrics."""
        text = content.strip()
        if not text:
            return 0.0, {"avg_sent_len": 0}

        sentences = [s.strip() for s in re.split(r"[.!?\n]+", text) if s.strip()]
        if not sentences:
            return 0.3, {"avg_sent_len": 0}

        sent_lengths = [len(s.split()) for s in sentences]
        avg_sent_len = sum(sent_lengths) / len(sent_lengths)

        # Ideal sentence length: 10-20 words
        if 8 <= avg_sent_len <= 22:
            length_score = 1.0
        elif 5 <= avg_sent_len <= 30:
            length_score = 0.7
        elif avg_sent_len < 5:
            length_score = 0.4
        else:
            length_score = 0.3

        # Vocabulary diversity
        words = re.findall(r"\b[a-zA-Z]+\b", text.lower())
        if words:
            unique_words = set(words)
            vocab_diversity = len(unique_words) / len(words)
            if 0.3 <= vocab_diversity <= 0.85:
                vocab_score = 0.9
            elif vocab_diversity > 0.85:
                vocab_score = 0.7
            else:
                vocab_score = 0.5
        else:
            vocab_score = 0.3

        brevity_factor = min(len(text) / 100.0, 1.0)

        score = (length_score * 0.5 + vocab_score * 0.3 + brevity_factor * 0.2)
        ctx = {"avg_sent_len": f"{avg_sent_len:.1f}"}
        return min(score, 1.0), ctx

    def _score_validity(
        self, content: str, fmt: str, rubric: Rubric
    ) -> Tuple[float, Dict]:
        """Check data types, ranges, and consistency."""
        rules = rubric.validity_rules or []

        if not rules:
            return self._heuristic_validity(content, fmt), {}

        if fmt != "json":
            return self._heuristic_validity(content, fmt), {}

        obj, keys = parse_json_fields(content)
        if obj is None or not isinstance(obj, dict):
            return 0.2, {"issues": "content is not a JSON object", "issue_count": 1}

        issues: List[str] = []
        checks_passed = 0
        total_checks = len(rules)

        for rule in rules:
            val = obj.get(rule.field)

            if val is None:
                if rule.required:
                    issues.append(f"missing required field '{rule.field}'")
                continue

            passed = True

            if rule.dtype:
                type_map = {
                    "str": str, "int": int, "float": (int, float),
                    "bool": bool, "list": list, "dict": dict,
                }
                expected_type = type_map.get(rule.dtype)
                if expected_type and not isinstance(val, expected_type):
                    issues.append(
                        f"'{rule.field}' should be {rule.dtype}, got {type(val).__name__}"
                    )
                    passed = False

            if rule.min_val is not None and isinstance(val, (int, float)):
                if val < rule.min_val:
                    issues.append(f"'{rule.field}' value {val} below minimum {rule.min_val}")
                    passed = False
            if rule.max_val is not None and isinstance(val, (int, float)):
                if val > rule.max_val:
                    issues.append(f"'{rule.field}' value {val} above maximum {rule.max_val}")
                    passed = False

            if rule.pattern and isinstance(val, str):
                if not re.search(rule.pattern, val):
                    issues.append(f"'{rule.field}' does not match pattern '{rule.pattern}'")
                    passed = False

            if passed:
                checks_passed += 1

        score = checks_passed / total_checks if total_checks > 0 else 0.5
        ctx = {
            "issues": "; ".join(issues[:3]) if issues else "none",
            "issue_count": len(issues),
        }
        return score, ctx

    def _heuristic_validity(self, content: str, fmt: str) -> float:
        """Estimate validity when no explicit rules are given."""
        if not content.strip():
            return 0.0

        score = 0.5

        if fmt == "json":
            obj, keys = parse_json_fields(content)
            if obj is not None:
                score = 0.8
                if isinstance(obj, dict):
                    null_count = sum(1 for v in obj.values() if v is None)
                    if null_count == 0:
                        score += 0.1
                    empty_str = sum(1 for v in obj.values() if v == "")
                    if empty_str == 0:
                        score += 0.1
            else:
                score = 0.2
        elif fmt == "code":
            lines = content.strip().splitlines()
            if lines:
                score = 0.7
                if not re.search(r"SyntaxError|IndentationError|TypeError", content):
                    score += 0.15
                if len(lines) > 3:
                    score += 0.15
        else:
            if len(content.strip()) > 50:
                score = 0.7
            if re.search(r"[A-Z][a-z]", content):
                score += 0.1
            if re.search(r"[.!?]\s+[A-Z]", content):
                score += 0.1

        return min(score, 1.0)
