"""Comprehensive test suite for the Multi-Dimensional Quality Scorer.

20+ test cases covering all dimensions, formats, edge cases, and performance.
"""

import json
import sys
import time
import unittest

sys.path.insert(0, "..")

from formats import (
    detect_format,
    extract_code_constructs,
    extract_markdown_sections,
    parse_json_fields,
    score_format_compliance,
)
from rubric import Rubric, ValidityRule, get_quality_rating
from scorer import QualityScorer, ScoringResult
from feedback import generate_feedback, generate_all_feedback


# ---------------------------------------------------------------------------
# Sample content fixtures
# ---------------------------------------------------------------------------

SAMPLE_JSON = json.dumps({
    "name": "MyAPI",
    "description": "A RESTful API for user management",
    "version": "2.1.0",
    "endpoints": ["/users", "/auth", "/profiles"],
    "authentication": "OAuth2",
    "rate_limit": 1000,
})

SAMPLE_JSON_MINIMAL = json.dumps({"name": "test"})

SAMPLE_JSON_INVALID = '{"name": "test", broken}'

SAMPLE_MARKDOWN = """# Project Documentation

## Overview

This project provides a REST API for managing users and authentication.

## Installation

```bash
pip install myapi
```

## Usage

- Import the library
- Configure authentication
- Make API calls

## API Endpoints

The API exposes the following **endpoints**:

1. `/users` - User management
2. `/auth` - Authentication
3. `/profiles` - User profiles

## Contributing

Please read [CONTRIBUTING.md](CONTRIBUTING.md) for details.
"""

SAMPLE_CODE = '''"""User management module."""

import json
from typing import List, Optional


class UserManager:
    """Manages user CRUD operations."""

    def __init__(self, db_url: str) -> None:
        self.db_url = db_url
        self._cache: dict = {}

    def get_user(self, user_id: int) -> Optional[dict]:
        """Retrieve a user by ID."""
        if user_id in self._cache:
            return self._cache[user_id]
        return None

    def create_user(self, name: str, email: str) -> dict:
        """Create a new user."""
        user = {"name": name, "email": email}
        return user

    def list_users(self) -> List[dict]:
        """List all users."""
        return list(self._cache.values())


def validate_email(email: str) -> bool:
    """Check if email format is valid."""
    import re
    return bool(re.match(r"[^@]+@[^@]+\\.[^@]+", email))
'''

SAMPLE_TEXT = (
    "The quality scoring system evaluates structured submissions across "
    "multiple dimensions. Each dimension receives a score between zero and one. "
    "The weighted aggregate determines the overall quality rating. "
    "Completeness checks whether all required fields are present. "
    "Format compliance validates the structural integrity of the submission. "
    "Coverage measures how well the content addresses the expected topics. "
    "Clarity assesses readability through sentence length and vocabulary metrics. "
    "Validity ensures data types and ranges are consistent and correct."
)

SAMPLE_EMPTY = ""
SAMPLE_WHITESPACE = "   \n\n  \t  "


# ---------------------------------------------------------------------------
# Test classes
# ---------------------------------------------------------------------------

class TestFormatDetection(unittest.TestCase):
    """Tests for auto-format detection."""

    def test_detect_json_object(self):
        self.assertEqual(detect_format(SAMPLE_JSON), "json")

    def test_detect_json_array(self):
        self.assertEqual(detect_format('[1, 2, 3]'), "json")

    def test_detect_markdown(self):
        self.assertEqual(detect_format(SAMPLE_MARKDOWN), "markdown")

    def test_detect_code(self):
        self.assertEqual(detect_format(SAMPLE_CODE), "code")

    def test_detect_text(self):
        self.assertEqual(detect_format(SAMPLE_TEXT), "text")

    def test_detect_empty(self):
        self.assertEqual(detect_format(""), "text")

    def test_detect_invalid_json_as_text(self):
        fmt = detect_format(SAMPLE_JSON_INVALID)
        self.assertIn(fmt, ("text", "code"))  # Not json


class TestFormatHelpers(unittest.TestCase):
    """Tests for format-specific helper functions."""

    def test_parse_json_fields_valid(self):
        obj, keys = parse_json_fields(SAMPLE_JSON)
        self.assertIsNotNone(obj)
        self.assertIn("name", keys)
        self.assertIn("version", keys)

    def test_parse_json_fields_invalid(self):
        obj, keys = parse_json_fields("not json")
        self.assertIsNone(obj)
        self.assertEqual(keys, [])

    def test_extract_markdown_sections(self):
        sections = extract_markdown_sections(SAMPLE_MARKDOWN)
        self.assertGreaterEqual(len(sections), 4)
        self.assertIn("Overview", sections)

    def test_extract_code_constructs(self):
        constructs = extract_code_constructs(SAMPLE_CODE)
        self.assertIn("UserManager", constructs["classes"])
        self.assertGreaterEqual(len(constructs["functions"]), 2)


class TestFormatCompliance(unittest.TestCase):
    """Tests for format compliance scoring."""

    def test_json_compliance_valid(self):
        score = score_format_compliance(SAMPLE_JSON, "json")
        self.assertGreaterEqual(score, 0.7)

    def test_json_compliance_minimal(self):
        score = score_format_compliance(SAMPLE_JSON_MINIMAL, "json")
        self.assertGreaterEqual(score, 0.5)

    def test_markdown_compliance(self):
        score = score_format_compliance(SAMPLE_MARKDOWN, "markdown")
        self.assertGreaterEqual(score, 0.7)

    def test_code_compliance(self):
        score = score_format_compliance(SAMPLE_CODE, "code")
        self.assertGreaterEqual(score, 0.5)

    def test_text_compliance(self):
        score = score_format_compliance(SAMPLE_TEXT, "text")
        self.assertGreaterEqual(score, 0.5)

    def test_empty_compliance(self):
        score = score_format_compliance("", "json")
        self.assertEqual(score, 0.0)


class TestRubric(unittest.TestCase):
    """Tests for rubric creation and serialisation."""

    def test_default_weights(self):
        r = Rubric()
        self.assertAlmostEqual(sum(r.weights.values()), 1.0, places=5)

    def test_custom_weights_normalised(self):
        r = Rubric(weights={"completeness": 3, "format_compliance": 2,
                            "coverage": 2.5, "clarity": 1.5, "validity": 1})
        self.assertAlmostEqual(sum(r.weights.values()), 1.0, places=5)

    def test_roundtrip_json(self):
        r = Rubric(required_fields=["a", "b"], keywords=["x"])
        d = r.to_dict()
        r2 = Rubric.from_dict(d)
        self.assertEqual(r2.required_fields, ["a", "b"])
        self.assertEqual(r2.keywords, ["x"])

    def test_quality_rating(self):
        self.assertEqual(get_quality_rating(0.90), "excellent")
        self.assertEqual(get_quality_rating(0.75), "good")
        self.assertEqual(get_quality_rating(0.55), "fair")
        self.assertEqual(get_quality_rating(0.30), "poor")


class TestQualityScorer(unittest.TestCase):
    """Core scoring tests."""

    def setUp(self):
        self.rubric = Rubric(
            required_fields=["name", "description", "version"],
            keywords=["api", "authentication", "endpoints", "users"],
        )
        self.scorer = QualityScorer(self.rubric)

    def test_score_json_complete(self):
        result = self.scorer.score(SAMPLE_JSON)
        self.assertGreaterEqual(result.weighted_score, 0.6)
        self.assertTrue(result.pass_threshold)
        self.assertEqual(len(result.scores), 5)

    def test_score_json_minimal(self):
        result = self.scorer.score(SAMPLE_JSON_MINIMAL)
        self.assertLess(result.weighted_score, 0.6)

    def test_score_markdown(self):
        rubric = Rubric(
            required_sections=["Overview", "Installation", "Usage"],
            keywords=["api", "authentication", "endpoints"],
        )
        result = QualityScorer(rubric).score(SAMPLE_MARKDOWN)
        self.assertGreaterEqual(result.weighted_score, 0.5)

    def test_score_code(self):
        rubric = Rubric(keywords=["user", "email", "validate"])
        result = QualityScorer(rubric).score(SAMPLE_CODE)
        self.assertGreaterEqual(result.weighted_score, 0.4)

    def test_score_text(self):
        rubric = Rubric(keywords=["quality", "scoring", "dimensions"])
        result = QualityScorer(rubric).score(SAMPLE_TEXT)
        self.assertGreaterEqual(result.weighted_score, 0.5)

    def test_score_empty(self):
        result = self.scorer.score(SAMPLE_EMPTY)
        self.assertEqual(result.weighted_score, 0.0)
        self.assertEqual(result.quality_rating, "poor")
        self.assertFalse(result.pass_threshold)

    def test_score_whitespace(self):
        result = self.scorer.score(SAMPLE_WHITESPACE)
        self.assertLessEqual(result.weighted_score, 0.1)

    def test_output_format(self):
        result = self.scorer.score(SAMPLE_JSON)
        d = result.to_dict()
        self.assertIn("weighted_score", d)
        self.assertIn("quality_rating", d)
        self.assertIn("scores", d)
        self.assertIn("feedback", d)
        self.assertIn("pass_threshold", d)
        self.assertIsInstance(d["weighted_score"], float)
        self.assertIn(d["quality_rating"], ("excellent", "good", "fair", "poor"))
        self.assertEqual(len(d["scores"]), 5)
        self.assertEqual(len(d["feedback"]), 5)

    def test_to_json(self):
        result = self.scorer.score(SAMPLE_JSON)
        j = result.to_json()
        parsed = json.loads(j)
        self.assertIn("weighted_score", parsed)

    def test_custom_rubric_override(self):
        alt_rubric = Rubric(required_fields=["nonexistent_field"])
        result = self.scorer.score(SAMPLE_JSON, rubric=alt_rubric)
        self.assertLess(result.scores["completeness"], 0.5)

    def test_scores_bounded_0_1(self):
        for content in [SAMPLE_JSON, SAMPLE_MARKDOWN, SAMPLE_CODE, SAMPLE_TEXT, ""]:
            result = self.scorer.score(content)
            for dim, s in result.scores.items():
                self.assertGreaterEqual(s, 0.0, f"{dim} below 0 for content type")
                self.assertLessEqual(s, 1.0, f"{dim} above 1 for content type")
            self.assertGreaterEqual(result.weighted_score, 0.0)
            self.assertLessEqual(result.weighted_score, 1.0)


class TestValidityRules(unittest.TestCase):
    """Tests for validity rule checking."""

    def test_type_check_pass(self):
        rubric = Rubric(
            validity_rules=[
                ValidityRule(field="name", dtype="str"),
                ValidityRule(field="rate_limit", dtype="int"),
            ]
        )
        result = QualityScorer(rubric).score(SAMPLE_JSON)
        self.assertGreaterEqual(result.scores["validity"], 0.5)

    def test_range_check(self):
        rubric = Rubric(
            validity_rules=[
                ValidityRule(field="rate_limit", dtype="int", min_val=0, max_val=5000),
            ]
        )
        result = QualityScorer(rubric).score(SAMPLE_JSON)
        self.assertGreaterEqual(result.scores["validity"], 0.8)

    def test_required_missing(self):
        rubric = Rubric(
            validity_rules=[
                ValidityRule(field="nonexistent", required=True),
            ]
        )
        result = QualityScorer(rubric).score(SAMPLE_JSON)
        # Missing required field should not get full score
        self.assertLessEqual(result.scores["validity"], 0.5)


class TestFeedback(unittest.TestCase):
    """Tests for feedback generation."""

    def test_feedback_high_score(self):
        fb = generate_feedback("completeness", 0.95, {"found": 5, "total": 5})
        self.assertIn("present", fb.lower())

    def test_feedback_low_score(self):
        fb = generate_feedback("completeness", 0.2, {"found": 1, "total": 5, "missing": "a, b, c"})
        self.assertIn("absent", fb.lower())

    def test_feedback_all_dimensions(self):
        scores = {
            "completeness": 0.8, "format_compliance": 0.9,
            "coverage": 0.7, "clarity": 0.6, "validity": 0.85,
        }
        feedback = generate_all_feedback(scores)
        self.assertEqual(len(feedback), 5)
        for fb in feedback:
            self.assertIsInstance(fb, str)
            self.assertGreater(len(fb), 0)


class TestPerformance(unittest.TestCase):
    """Performance: 100 submissions in <10 seconds."""

    def test_batch_100_under_10s(self):
        rubric = Rubric(
            required_fields=["name", "description"],
            keywords=["api", "user"],
        )
        scorer = QualityScorer(rubric)
        submissions = [SAMPLE_JSON] * 25 + [SAMPLE_MARKDOWN] * 25 + \
                      [SAMPLE_CODE] * 25 + [SAMPLE_TEXT] * 25

        start = time.time()
        results = scorer.score_batch(submissions)
        elapsed = time.time() - start

        self.assertEqual(len(results), 100)
        self.assertLess(elapsed, 10.0, f"Batch took {elapsed:.2f}s, exceeds 10s limit")
        print(f"\n  Performance: 100 submissions scored in {elapsed:.3f}s")


class TestEdgeCases(unittest.TestCase):
    """Edge case handling."""

    def test_unicode_content(self):
        content = '{"名前": "テスト", "説明": "日本語のテスト"}'
        result = QualityScorer().score(content)
        self.assertGreaterEqual(result.weighted_score, 0.0)

    def test_very_long_content(self):
        content = "word " * 10000
        result = QualityScorer().score(content)
        self.assertGreaterEqual(result.weighted_score, 0.0)
        self.assertLessEqual(result.weighted_score, 1.0)

    def test_special_characters(self):
        content = '<script>alert("xss")</script> & "quotes" \'single\''
        result = QualityScorer().score(content)
        self.assertIsInstance(result.weighted_score, float)

    def test_nested_json(self):
        content = json.dumps({
            "level1": {"level2": {"level3": [1, 2, 3]}},
            "metadata": {"created": "2024-01-01", "version": 1},
        })
        result = QualityScorer().score(content)
        self.assertGreaterEqual(result.scores["format_compliance"], 0.7)

    def test_no_rubric(self):
        """Scorer works with default rubric (no requirements)."""
        result = QualityScorer().score(SAMPLE_JSON)
        self.assertGreater(result.weighted_score, 0.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
