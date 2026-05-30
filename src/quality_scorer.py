#!/usr/bin/env python3
"""
Multi-Dimensional Quality Scoring for Structured Outputs

Scores structured submissions (JSON, markdown, code, text) against a rubric
returning a 0-1 weighted score with per-dimension feedback.

Dimensions:
  - Completeness (0.30): Are all required sections/elements present?
  - Format Compliance (0.20): Does it follow the specified format?
  - Coverage (0.25): How well does it address the topic breadth?
  - Clarity (0.15): Is the content clear, well-structured, readable?
  - Validity (0.10): Are claims/facts/assertions valid?

Usage:
    from quality_scorer import QualityScorer
    scorer = QualityScorer()
    result = scorer.score(submission_text, rubric_context)
"""

import re
import json
import math
import time
from typing import Any


class QualityScorer:
    """Multi-dimensional quality scorer for structured submissions."""

    # Dimension weights
    DIMENSIONS = {
        "completeness": 0.30,
        "format_compliance": 0.20,
        "coverage": 0.25,
        "clarity": 0.15,
        "validity": 0.10,
    }

    # Quality thresholds
    QUALITY_RATINGS = [
        (0.9, "excellent"),
        (0.75, "good"),
        (0.5, "fair"),
        (0.25, "poor"),
        (0.0, "very_poor"),
    ]

    def __init__(self):
        self._stats = {"processed": 0, "total_time_ms": 0}

    # ── Public API ──────────────────────────────────────────────────────

    def score(self, submission: str, rubric: dict | None = None) -> dict:
        """
        Score a structured submission against the rubric.

        Args:
            submission: Raw text submission (JSON, markdown, code, or plain text)
            rubric: Optional rubric dict with dimensions/weights/criteria.
                    If None, uses default rubric.

        Returns:
            dict with: weighted_score, quality_rating, scores, feedback, pass_threshold
        """
        start = time.perf_counter()

        rubric = rubric or self._default_rubric()
        fmt = self._detect_format(submission)

        scores = {}
        feedback = []

        scores["completeness"] = self._score_completeness(submission, fmt, rubric)
        feedback.extend(self._format_feedback("completeness", scores["completeness"]))

        scores["format_compliance"] = self._score_format(submission, fmt, rubric)
        feedback.extend(self._format_feedback("format_compliance", scores["format_compliance"]))

        scores["coverage"] = self._score_coverage(submission, fmt, rubric)
        feedback.extend(self._format_feedback("coverage", scores["coverage"]))

        scores["clarity"] = self._score_clarity(submission, fmt)
        feedback.extend(self._format_feedback("clarity", scores["clarity"]))

        scores["validity"] = self._score_validity(submission, fmt)
        feedback.extend(self._format_feedback("validity", scores["validity"]))

        weighted_score = sum(
            scores[dim] * self.DIMENSIONS.get(dim, 0) for dim in scores
        )
        weighted_score = max(0.0, min(1.0, weighted_score))

        quality_rating = self._rating(weighted_score)
        pass_threshold = weighted_score >= rubric.get("pass_threshold", 0.6)

        elapsed = (time.perf_counter() - start) * 1000
        self._stats["processed"] += 1
        self._stats["total_time_ms"] += elapsed

        return {
            "weighted_score": round(weighted_score, 4),
            "quality_rating": quality_rating,
            "scores": {k: round(v, 4) for k, v in scores.items()},
            "feedback": feedback[:10],  # cap feedback length
            "pass_threshold": pass_threshold,
            "meta": {
                "format_detected": fmt,
                "char_count": len(submission),
                "processing_ms": round(elapsed, 2),
            },
        }

    def score_batch(self, submissions: list[str], rubric: dict | None = None) -> list[dict]:
        """Score multiple submissions. Returns results list."""
        return [self.score(s, rubric) for s in submissions]

    # ── Format Detection ────────────────────────────────────────────────

    def _detect_format(self, text: str) -> str:
        """Auto-detect submission format."""
        text = text.strip()
        if not text:
            return "empty"

        # JSON detection
        if text.startswith(("{", "[")):
            try:
                json.loads(text)
                return "json"
            except json.JSONDecodeError:
                pass

        # Code detection (common patterns)
        code_indicators = [
            r"^(import |def |class |function |const |let |var |#include|fn )",
            r"^\s*(public|private|protected)\s+(class|interface|fn|fun)",
            r"^[a-zA-Z_][a-zA-Z0-9_]*\s*[\(:]\s*[a-zA-Z_]",
        ]
        for pat in code_indicators:
            if re.search(pat, text, re.MULTILINE):
                return "code"

        # Markdown detection
        if re.search(r"^#{1,6}\s", text, re.MULTILINE):
            return "markdown"
        if re.search(r"\*\*.*?\*\*|__.*?__|`[^`]+`", text):
            return "markdown"
        if re.search(r"^[-*+]\s", text, re.MULTILINE):
            return "markdown"
        if re.search(r"^\d+\.\s", text, re.MULTILINE):
            return "markdown"

        return "text"

    # ── Dimension Scorers ───────────────────────────────────────────────

    def _score_completeness(self, text: str, fmt: str, rubric: dict) -> float:
        """Score completeness: how well all required elements are present."""
        required = rubric.get("required_elements", [])

        if not required:
            # Auto-infer based on format
            required = self._infer_required(fmt)

        if not required:
            return 0.5  # neutral if no criteria

        text_lower = text.lower()
        found = sum(1 for elem in required if elem.lower() in text_lower)
        score = found / len(required)

        # Penalize very short submissions
        words = len(text.split())
        if words < 10:
            score *= 0.3
        elif words < 30:
            score *= 0.6
        elif words < 50:
            score *= 0.8

        return max(0.0, min(1.0, score))

    def _score_format(self, text: str, fmt: str, rubric: dict) -> float:
        """Score format compliance."""
        score = 1.0
        violations = []

        if fmt == "json":
            try:
                data = json.loads(text)
                # Check if it's a dict with expected structure
                if isinstance(data, dict):
                    score = 1.0
                else:
                    score = 0.8  # JSON but not a dict
            except json.JSONDecodeError as e:
                violations.append(f"JSON parse error: {e}")
                score = 0.1

        elif fmt == "markdown":
            # Check markdown structure quality
            has_headers = bool(re.search(r"^#{1,6}\s", text, re.MULTILINE))
            has_lists = bool(re.search(r"^[-*+]\s|^\d+\.\s", text, re.MULTILINE))
            has_paragraphs = len(text.split("\n\n")) >= 2

            checks = [has_headers, has_lists, has_paragraphs]
            score = sum(checks) / len(checks)

        elif fmt == "code":
            # Check code quality indicators
            has_docstrings = "'''" in text or '"""' in text or bool(re.search(r"^//|^#", text, re.MULTILINE))
            has_indentation = bool(re.search(r"^\s{2,}", text, re.MULTILINE))
            has_function_def = bool(re.search(r"^(def |function |fn |func |void |int |string |const )", text, re.MULTILINE))

            checks = [has_docstrings, has_indentation, has_function_def]
            score = sum(checks) / len(checks)

        elif fmt == "text":
            # Plain text - check basic formatting
            has_sentences = bool(re.search(r"[.!?]\s+[A-Z]", text))
            has_paragraphs = len(text.split("\n\n")) >= 2
            checks = [has_sentences, has_paragraphs]
            score = sum(checks) / len(checks)

        elif fmt == "empty":
            score = 0.0

        return max(0.0, min(1.0, score))

    def _score_coverage(self, text: str, fmt: str, rubric: dict) -> float:
        """Score coverage: breadth of topic addressed."""
        required_topics = rubric.get("required_topics", [])
        text_lower = text.lower()

        if required_topics:
            found = sum(
                1 for topic in required_topics
                if topic.lower() in text_lower
            )
            return max(0.0, min(1.0, found / len(required_topics)))

        # Auto coverage: word diversity, section breadth
        words = text.split()
        if not words:
            return 0.0

        # Unique words as ratio (higher diversity = better coverage)
        unique_words = len(set(w.lower().strip(".,!?;:'\"") for w in words))
        diversity_ratio = min(1.0, unique_words / max(len(words), 1) * 3)

        # Number of distinct topics / sections
        sections = len(re.findall(r"^#{1,6}\s", text, re.MULTILINE))
        sentences = len(re.findall(r"[.!?]\s+", text)) + 1

        section_score = min(1.0, (sections + 1) / 8)
        sentence_score = min(1.0, sentences / 20)

        # Weight: diversity matters most, then sections, then sentences
        coverage = 0.5 * diversity_ratio + 0.3 * section_score + 0.2 * sentence_score
        return max(0.0, min(1.0, coverage))

    def _score_clarity(self, text: str, fmt: str) -> float:
        """Score clarity: readability, structure, coherence."""
        words = text.split()
        if not words:
            return 0.0

        # Average sentence length (ideal: 15-25 words)
        sentences = re.split(r"[.!?]+", text)
        sentences = [s.strip() for s in sentences if s.strip()]
        if not sentences:
            return 0.3

        avg_sentence_len = sum(len(s.split()) for s in sentences) / len(sentences)
        if avg_sentence_len < 5:
            len_score = 0.3  # too short/terse
        elif avg_sentence_len <= 25:
            len_score = 1.0  # ideal
        elif avg_sentence_len <= 40:
            len_score = 0.7  # slightly long
        else:
            len_score = 0.4  # too long

        # Structure indicators
        has_structure = bool(
            re.search(r"^#{1,6}\s", text, re.MULTILINE)  # headers
            or re.search(r"^[-*+]\s", text, re.MULTILINE)  # lists
            or re.search(r"^\d+\.\s", text, re.MULTILINE)  # numbered lists
        )

        # Word complexity (simpler = clearer)
        avg_word_len = sum(len(w.strip(".,!?;:'\"()[]{}")) for w in words) / max(len(words), 1)
        complexity_score = 1.0 if avg_word_len <= 6 else max(0.0, 1.0 - (avg_word_len - 6) * 0.1)

        # Coherence: has connecting words
        connectors = ["therefore", "however", "moreover", "furthermore", "consequently",
                      "additionally", "in addition", "for example", "specifically",
                      "first", "second", "finally", "meanwhile", "thus", "hence"]
        connector_count = sum(1 for c in connectors if c in text.lower())
        coherence_score = min(1.0, connector_count / 3)

        clarity = (
            0.3 * len_score
            + 0.25 * (1.0 if has_structure else 0.3)
            + 0.2 * complexity_score
            + 0.25 * coherence_score
        )
        return max(0.0, min(1.0, clarity))

    def _score_validity(self, text: str, fmt: str) -> float:
        """Score validity: factual/logical correctness signals."""
        words = text.split()
        if not words:
            return 0.0

        score = 0.5  # start neutral

        # Penalize uncertain language
        uncertainty_markers = [
            "i think", "maybe", "perhaps", "not sure", "might be", "could be",
            "i believe", "possibly", "sort of", "kind of", "i guess", "probably",
        ]
        uncertain_count = sum(1 for m in uncertainty_markers if m in text.lower())
        score -= uncertain_count * 0.1

        # Reward specific claims (numbers, citations, evidence)
        has_numbers = bool(re.search(r"\d+\.?\d*", text))
        has_percentages = bool(re.search(r"\d+%", text))
        has_citations = bool(re.search(r"\[.*?\]|\(.*?\d{4}\)", text))
        has_data_indicators = bool(re.search(r"\b(data|results|study|research|source|reference|evidence)\b", text.lower()))

        specificity = sum([has_numbers, has_percentages, has_citations, has_data_indicators])
        score += specificity * 0.1

        # Check for confident vs hedging tone
        confident_phrases = [
            "demonstrates", "confirms", "shows", "establishes", "proves",
            "conclusively", "significantly", "clearly", "definitely",
        ]
        confident_count = sum(1 for p in confident_phrases if p in text.lower())
        score += min(confident_count * 0.05, 0.15)

        # Consistency check: fewer contradictions
        contradictions = [
            ("always", "never"),
            ("all", "none"),
            ("must", "optional"),
            ("required", "unnecessary"),
        ]
        for a, b in contradictions:
            if a in text.lower() and b in text.lower():
                score -= 0.1

        return max(0.0, min(1.0, score))

    # ── Helpers ──────────────────────────────────────────────────────────

    def _default_rubric(self) -> dict:
        return {
            "pass_threshold": 0.6,
            "required_elements": [],
            "required_topics": [],
        }

    def _infer_required(self, fmt: str) -> list[str]:
        """Infer required elements based on format."""
        default = {
            "json": ["{", "}", '"'],
            "markdown": ["#", "-"],
            "code": ["def", "return", "class"],
            "text": [".", "!", "?"],
        }
        return default.get(fmt, [])

    def _rating(self, score: float) -> str:
        for threshold, rating in self.QUALITY_RATINGS:
            if score >= threshold:
                return rating
        return "very_poor"

    def _format_feedback(self, dimension: str, score: float) -> list[str]:
        """Generate human-readable feedback for a dimension score."""
        if score >= 0.9:
            return [f"{dimension}: excellent"]
        elif score >= 0.7:
            return [f"{dimension}: good (score={score:.2f})"]
        elif score >= 0.4:
            return [f"{dimension}: needs improvement (score={score:.2f})"]
        else:
            return [f"{dimension}: poor (score={score:.2f}) — requires significant improvement"]

    @property
    def stats(self) -> dict:
        return {
            "processed": self._stats["processed"],
            "total_time_ms": round(self._stats["total_time_ms"], 2),
            "avg_ms_per_submission": (
                round(self._stats["total_time_ms"] / max(self._stats["processed"], 1), 4)
            ),
        }


# ── CLI Entry Point ─────────────────────────────────────────────────────

def main():
    import argparse
    import sys

    parser = argparse.ArgumentParser(description="Quality scoring for structured outputs")
    parser.add_argument("input", nargs="?", help="Input file (JSON, MD, or txt) or '-' for stdin")
    parser.add_argument("--rubric", help="Rubric JSON file")
    parser.add_argument("--batch", help="JSON file with array of submissions")
    parser.add_argument("--benchmark", type=int, help="Generate N benchmark submissions and time it")
    args = parser.parse_args()

    scorer = QualityScorer()

    if args.benchmark:
        # Generate benchmark and time it
        benchmark_submissions = [
            json.dumps({
                "title": f"Benchmark #{i}",
                "description": "A" * (i * 10),
                "data": {"values": list(range(i))},
                "tags": ["test"] * (i % 5 + 1),
            })
            for i in range(args.benchmark)
        ]
        start = time.perf_counter()
        results = scorer.score_batch(benchmark_submissions)
        elapsed = (time.perf_counter() - start) * 1000
        print(json.dumps({
            "benchmark": {
                "submissions": args.benchmark,
                "total_time_ms": round(elapsed, 2),
                "avg_per_submission_ms": round(elapsed / args.benchmark, 4),
                "meets_10s_requirement": elapsed < 10000,
            },
            "sample_result": results[0] if results else None,
        }, indent=2))
        return

    if args.batch:
        with open(args.batch) as f:
            submissions = json.load(f)
        results = scorer.score_batch(submissions)
        print(json.dumps({"results": results, "stats": scorer.stats}, indent=2))
        return

    # Single submission
    if args.input == "-" or not args.input:
        text = sys.stdin.read()
    elif args.input:
        with open(args.input) as f:
            text = f.read()
    else:
        text = sys.stdin.read()

    rubric = None
    if args.rubric:
        with open(args.rubric) as f:
            rubric = json.load(f)

    result = scorer.score(text, rubric)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
