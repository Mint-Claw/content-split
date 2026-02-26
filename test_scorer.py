#!/usr/bin/env python3
"""
Test suite for Multi-Dimensional Quality Scorer.

Contains 20+ test cases covering all formats, dimensions, edge cases,
and performance requirements.
"""

import json
import time
import pytest

from scorer import (
    QualityScorer,
    Rubric,
    ScoringResult,
    ContentFormat,
    detect_format,
    generate_nlp_feedback,
    DIMENSION_WEIGHTS,
)


# ── Fixtures ────────────────────────────────────────────────────────────────

@pytest.fixture
def scorer():
    return QualityScorer()


@pytest.fixture
def sample_json_submission():
    return json.dumps({
        "title": "API Design Best Practices",
        "author": "Jane Doe",
        "tags": ["api", "rest", "design"],
        "content": "A comprehensive guide to designing RESTful APIs that are "
                   "scalable, maintainable, and developer-friendly. Covers "
                   "versioning, error handling, pagination, and authentication.",
        "version": "1.0",
        "status": "published",
    }, indent=2)


@pytest.fixture
def sample_markdown_submission():
    return """# API Design Best Practices

## Introduction

This guide covers the essential principles of RESTful API design.

## Versioning

Use URL-based versioning (e.g., `/api/v1/`) for clarity.

## Error Handling

- Use standard HTTP status codes
- Include error details in response body
- Provide actionable error messages

## Authentication

Use OAuth 2.0 or API keys for authentication.

## Conclusion

Following these practices leads to better developer experience.
"""


@pytest.fixture
def sample_code_submission():
    return '''def calculate_quality_score(submission, rubric):
    """Calculate a weighted quality score for a submission."""
    scores = {}
    for dimension, weight in rubric.weights.items():
        score = evaluate_dimension(submission, dimension)
        scores[dimension] = score

    weighted_total = sum(
        scores[d] * rubric.weights[d]
        for d in rubric.weights
    )
    return {
        "weighted_score": weighted_total,
        "scores": scores,
        "pass": weighted_total >= rubric.threshold,
    }
'''


@pytest.fixture
def sample_text_submission():
    return (
        "The importance of API design cannot be overstated. Good APIs enable "
        "developers to build applications faster and with fewer bugs. Key "
        "principles include consistency, simplicity, and proper documentation. "
        "When designing an API, consider versioning from the start, use "
        "standard HTTP methods, and provide clear error messages. "
        "Authentication should be robust yet easy to implement. "
        "Rate limiting protects your service from abuse while ensuring "
        "fair usage across all consumers."
    )


# ── Format Detection Tests ──────────────────────────────────────────────────

class TestFormatDetection:
    def test_detect_json_object(self):
        assert detect_format('{"key": "value"}') == ContentFormat.JSON

    def test_detect_json_array(self):
        assert detect_format('[1, 2, 3]') == ContentFormat.JSON

    def test_detect_markdown(self, sample_markdown_submission):
        assert detect_format(sample_markdown_submission) == ContentFormat.MARKDOWN

    def test_detect_code(self, sample_code_submission):
        assert detect_format(sample_code_submission) == ContentFormat.CODE

    def test_detect_text(self, sample_text_submission):
        assert detect_format(sample_text_submission) == ContentFormat.TEXT

    def test_detect_invalid_json_as_text(self):
        assert detect_format('{"broken: json') != ContentFormat.JSON


# ── JSON Scoring Tests ──────────────────────────────────────────────────────

class TestJSONScoring:
    def test_complete_json(self, scorer, sample_json_submission):
        rubric = Rubric(
            expected_format="json",
            required_fields=["title", "author", "content", "tags"],
            keywords=["api", "design", "rest"],
        )
        result = scorer.score(sample_json_submission, rubric)
        assert result.weighted_score >= 0.75
        assert result.detected_format == "json"
        assert result.pass_threshold is True

    def test_json_missing_fields(self, scorer):
        submission = json.dumps({"title": "Test"})
        rubric = Rubric(
            expected_format="json",
            required_fields=["title", "author", "content", "tags"],
        )
        result = scorer.score(submission, rubric)
        assert result.scores["completeness"] < 0.5
        assert any("Missing required fields" in f for f in result.feedback)

    def test_empty_json_object(self, scorer):
        result = scorer.score("{}", Rubric(expected_format="json"))
        assert result.scores["format_compliance"] < 1.0
        assert result.weighted_score < 0.9

    def test_invalid_json(self, scorer):
        result = scorer.score('{"broken": }', Rubric(expected_format="json"))
        assert result.scores["validity"] < 0.5

    def test_json_schema_validation(self, scorer):
        submission = json.dumps({"name": "Test", "count": "not_a_number", "active": True})
        rubric = Rubric(
            expected_format="json",
            schema={
                "required": ["name", "count"],
                "properties": {
                    "name": {"type": "string"},
                    "count": {"type": "integer"},
                    "active": {"type": "boolean"},
                },
            },
        )
        result = scorer.score(submission, rubric)
        assert any("Schema violation" in f for f in result.feedback)


# ── Markdown Scoring Tests ──────────────────────────────────────────────────

class TestMarkdownScoring:
    def test_well_structured_markdown(self, scorer, sample_markdown_submission):
        rubric = Rubric(
            expected_format="markdown",
            required_sections=["Introduction", "Conclusion"],
            keywords=["api", "versioning", "authentication"],
        )
        result = scorer.score(sample_markdown_submission, rubric)
        assert result.weighted_score >= 0.75
        assert result.quality_rating in ("excellent", "good")

    def test_markdown_missing_sections(self, scorer):
        submission = "# Title\n\nSome content here without required sections."
        rubric = Rubric(
            expected_format="markdown",
            required_sections=["Introduction", "Methods", "Results"],
        )
        result = scorer.score(submission, rubric)
        assert result.scores["completeness"] < 1.0

    def test_markdown_unclosed_code_block(self, scorer):
        submission = "# Example\n\n```python\nprint('hello')\n\nSome text after."
        result = scorer.score(submission)
        assert result.scores["validity"] < 1.0
        assert any("Unclosed code block" in f for f in result.feedback)


# ── Code Scoring Tests ──────────────────────────────────────────────────────

class TestCodeScoring:
    def test_well_formed_code(self, scorer, sample_code_submission):
        result = scorer.score(sample_code_submission)
        assert result.detected_format == "code"
        assert result.weighted_score >= 0.6

    def test_code_unbalanced_brackets(self, scorer):
        submission = "def foo():\n    return {{'a': 1}\n"
        result = scorer.score(submission)
        assert result.scores["validity"] < 1.0


# ── Text Scoring Tests ─────────────────────────────────────────────────────

class TestTextScoring:
    def test_good_text(self, scorer, sample_text_submission):
        rubric = Rubric(keywords=["api", "design", "documentation", "versioning"])
        result = scorer.score(sample_text_submission, rubric)
        assert result.weighted_score >= 0.7
        assert result.detected_format == "text"

    def test_repetitive_text(self, scorer):
        submission = "test " * 100
        result = scorer.score(submission)
        assert result.scores["clarity"] < 1.0
        assert result.scores["coverage"] < 1.0


# ── Edge Cases ──────────────────────────────────────────────────────────────

class TestEdgeCases:
    def test_empty_submission(self, scorer):
        result = scorer.score("")
        assert result.weighted_score < 0.3
        assert result.pass_threshold is False

    def test_very_short_submission(self, scorer):
        result = scorer.score("Hi")
        assert result.weighted_score < 0.5

    def test_placeholder_content(self, scorer):
        submission = "Lorem ipsum dolor sit amet, this is a TODO placeholder for the real content."
        result = scorer.score(submission)
        assert result.scores["validity"] < 1.0
        assert any("placeholder" in f.lower() for f in result.feedback)

    def test_custom_pass_threshold(self, scorer):
        result = scorer.score("Short text.", Rubric(pass_threshold=0.99))
        assert result.pass_threshold is False

    def test_format_mismatch(self, scorer):
        submission = "This is plain text, not JSON."
        rubric = Rubric(expected_format="json")
        result = scorer.score(submission, rubric)
        assert result.scores["format_compliance"] < 0.5

    def test_rubric_from_dict(self, scorer):
        rubric_dict = {
            "required_fields": ["name"],
            "expected_format": "json",
            "keywords": ["test"],
        }
        submission = json.dumps({"name": "Test item", "description": "A test for keyword test coverage"})
        result = scorer.score(submission, rubric_dict)
        assert isinstance(result, ScoringResult)
        assert result.detected_format == "json"


# ── Output Structure Tests ──────────────────────────────────────────────────

class TestOutputStructure:
    def test_result_has_all_fields(self, scorer, sample_json_submission):
        result = scorer.score(sample_json_submission)
        assert hasattr(result, "weighted_score")
        assert hasattr(result, "quality_rating")
        assert hasattr(result, "scores")
        assert hasattr(result, "feedback")
        assert hasattr(result, "pass_threshold")

    def test_scores_has_all_dimensions(self, scorer, sample_text_submission):
        result = scorer.score(sample_text_submission)
        for dim in DIMENSION_WEIGHTS:
            assert dim in result.scores
            assert 0.0 <= result.scores[dim] <= 1.0

    def test_weighted_score_in_range(self, scorer, sample_markdown_submission):
        result = scorer.score(sample_markdown_submission)
        assert 0.0 <= result.weighted_score <= 1.0

    def test_to_dict(self, scorer, sample_json_submission):
        result = scorer.score(sample_json_submission)
        d = result.to_dict()
        assert "weighted_score" in d
        assert "quality_rating" in d
        assert "scores" in d
        assert "feedback" in d
        assert "pass_threshold" in d
        assert isinstance(d["feedback"], list)

    def test_quality_rating_values(self, scorer):
        # Excellent
        good_json = json.dumps({
            "title": "Complete Guide",
            "author": "Expert",
            "content": "Detailed content about API design patterns and best practices for scalability.",
            "tags": ["api", "design"],
        })
        rubric = Rubric(
            expected_format="json",
            required_fields=["title", "author", "content"],
            keywords=["api", "design"],
        )
        result = scorer.score(good_json, rubric)
        assert result.quality_rating in ("excellent", "good", "acceptable", "poor", "failing")


# ── NLP Feedback Tests ──────────────────────────────────────────────────────

class TestNLPFeedback:
    def test_nlp_feedback_generated(self, scorer, sample_json_submission):
        result = scorer.score(sample_json_submission)
        # Last feedback item should be the NLP summary
        assert any("scores strongest" in f for f in result.feedback)

    def test_nlp_feedback_function(self):
        scores = {
            "completeness": 0.9,
            "format_compliance": 0.8,
            "coverage": 0.5,
            "clarity": 0.7,
            "validity": 0.95,
        }
        summary = generate_nlp_feedback(scores, ContentFormat.JSON)
        assert "strongest" in summary
        assert "weakest" in summary
        assert "coverage" in summary.lower()


# ── Performance Tests ───────────────────────────────────────────────────────

class TestPerformance:
    def test_single_scoring_speed(self, scorer, sample_json_submission):
        """Single scoring should be well under 100ms."""
        t0 = time.perf_counter()
        scorer.score(sample_json_submission)
        elapsed = time.perf_counter() - t0
        assert elapsed < 0.1  # 100ms

    def test_batch_100_under_10s(self, scorer):
        """100 submissions must complete in under 10 seconds."""
        submissions = []
        for i in range(100):
            if i % 4 == 0:
                sub = json.dumps({"id": i, "title": f"Item {i}", "data": "x" * 200})
                rubric = Rubric(expected_format="json", required_fields=["id", "title"])
            elif i % 4 == 1:
                sub = f"# Heading {i}\n\n## Section\n\nContent paragraph {i}.\n\n- Point 1\n- Point 2\n"
                rubric = Rubric(expected_format="markdown")
            elif i % 4 == 2:
                sub = f"def func_{i}():\n    x = {i}\n    return x * 2\n"
                rubric = Rubric(expected_format="code")
            else:
                sub = f"This is submission number {i}. It contains text about various topics including design and architecture. " * 3
                rubric = Rubric(keywords=["design", "architecture"])
            submissions.append((sub, rubric))

        t0 = time.perf_counter()
        results = scorer.score_batch(submissions)
        elapsed = time.perf_counter() - t0

        assert len(results) == 100
        assert elapsed < 10.0, f"Batch took {elapsed:.2f}s, exceeds 10s limit"
        # Should actually be very fast (< 1s for pure Python)
        assert elapsed < 2.0, f"Batch took {elapsed:.2f}s, expected < 2s"


# ── Custom Weights Tests ────────────────────────────────────────────────────

class TestCustomWeights:
    def test_custom_weights(self):
        scorer = QualityScorer(weights={
            "completeness": 0.50,
            "format_compliance": 0.10,
            "coverage": 0.20,
            "clarity": 0.10,
            "validity": 0.10,
        })
        result = scorer.score('{"key": "value"}')
        assert isinstance(result.weighted_score, float)

    def test_invalid_weights_rejected(self):
        with pytest.raises(ValueError, match="weights must sum to 1.0"):
            QualityScorer(weights={
                "completeness": 0.5,
                "format_compliance": 0.5,
                "coverage": 0.5,
                "clarity": 0.5,
                "validity": 0.5,
            })


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
