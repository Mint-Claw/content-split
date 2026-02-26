#!/usr/bin/env python3
"""Tests for quality_scorer module — 20-submission test set + performance."""

import json
import time
import pytest

from quality_scorer import (
    detect_format,
    score_submission,
    score_submission_dict,
    score_batch,
    Rubric,
    ScoreResult,
)

# ── Format Detection ────────────────────────────────────────────────────────

class TestDetectFormat:
    def test_json_object(self):
        assert detect_format('{"key": "value"}') == "json"

    def test_json_array(self):
        assert detect_format('[1, 2, 3]') == "json"

    def test_markdown(self):
        md = "# Title\n\n- item 1\n- item 2\n\n```python\nprint('hi')\n```"
        assert detect_format(md) == "markdown"

    def test_code_python(self):
        code = "import os\n\ndef main():\n    print('hello')\n"
        assert detect_format(code) == "code"

    def test_plain_text(self):
        assert detect_format("This is just a plain paragraph of text.") == "text"

    def test_invalid_json_fallback(self):
        assert detect_format('{"broken": json}') != "json"


# ── 20-Submission Test Set ──────────────────────────────────────────────────

# Each entry: (content, rubric_kwargs, expected_min_score, expected_max_score, expected_rating)

RUBRIC_JSON = Rubric(
    required_fields=["name", "description", "score"],
    expected_format="json",
    topic_keywords=["analysis", "performance"],
    schema={"name": "str", "description": "str", "score": "float"},
)

RUBRIC_MD = Rubric(
    required_fields=["Introduction", "Methods", "Results"],
    expected_format="markdown",
    expected_sections=["Introduction", "Methods", "Results"],
    topic_keywords=["experiment", "data", "conclusion"],
)

RUBRIC_CODE = Rubric(
    expected_format="code",
    topic_keywords=["function", "return"],
    required_fields=["def", "return"],
)

TEST_SUBMISSIONS = [
    # 1. Perfect JSON
    (
        json.dumps({"name": "Analysis Report", "description": "Performance analysis of the system", "score": 0.95}),
        RUBRIC_JSON, 0.80, 1.0, "excellent",
    ),
    # 2. JSON missing a field
    (
        json.dumps({"name": "Report", "description": "Analysis of performance metrics"}),
        RUBRIC_JSON, 0.50, 0.95, None,
    ),
    # 3. Empty JSON object
    (
        "{}",
        RUBRIC_JSON, 0.10, 0.50, None,
    ),
    # 4. Invalid JSON
    (
        '{"name": broken}',
        RUBRIC_JSON, 0.05, 0.45, None,
    ),
    # 5. Perfect markdown
    (
        "# Introduction\nExperiment setup and data collection.\n\n# Methods\nWe analyzed data using statistical methods.\n\n# Results\nThe conclusion shows significant improvement.\n",
        RUBRIC_MD, 0.75, 1.0, None,
    ),
    # 6. Markdown missing section
    (
        "# Introduction\nSome experiment data here.\n\n# Results\nConclusion reached.\n",
        RUBRIC_MD, 0.50, 0.85, None,
    ),
    # 7. Good Python code
    (
        "def analyze(data):\n    \"\"\"Analyze function that processes and returns results.\"\"\"\n    result = sum(data) / len(data)\n    return result\n",
        RUBRIC_CODE, 0.75, 1.0, None,
    ),
    # 8. Code with unbalanced braces
    (
        "function process(data) {\n  return data.map(x => x * 2\n",
        RUBRIC_CODE, 0.30, 0.90, None,
    ),
    # 9. Plain text, no rubric
    (
        "This is a well-written analysis covering multiple topics. It discusses the main findings and provides context for the results. The approach is systematic and thorough.",
        None, 0.50, 1.0, None,
    ),
    # 10. Empty submission
    (
        "",
        Rubric(pass_threshold=0.55), 0.0, 0.60, None,
    ),
    # 11. Very long, well-structured JSON array
    (
        json.dumps([{"id": i, "name": f"Item {i}", "score": 0.8 + i*0.01, "description": f"Performance analysis report #{i}"} for i in range(10)]),
        RUBRIC_JSON, 0.55, 1.0, None,
    ),
    # 12. Markdown with code fence (unclosed)
    (
        "# Introduction\nExperiment and data.\n\n```python\nprint('hello')\n\n# Methods\nAnalysis approach.\n",
        RUBRIC_MD, 0.35, 0.80, None,
    ),
    # 13. High repetition text
    (
        " ".join(["important"] * 50 + ["This is some other content about the analysis."]),
        None, 0.20, 0.80, None,
    ),
    # 14. JSON with wrong format expectation (expecting markdown)
    (
        json.dumps({"title": "Report", "body": "Content here"}),
        RUBRIC_MD, 0.10, 0.55, None,
    ),
    # 15. Well-structured code (JavaScript)
    (
        "const analyze = (data) => {\n  const avg = data.reduce((a, b) => a + b, 0) / data.length;\n  return { average: avg, count: data.length };\n};\n",
        RUBRIC_CODE, 0.50, 1.0, None,
    ),
    # 16. Minimal passing submission
    (
        json.dumps({"name": "X", "description": "Brief analysis of performance", "score": 0.5}),
        RUBRIC_JSON, 0.55, 1.0, None,
    ),
    # 17. Markdown with great coverage
    (
        "# Introduction\nThis experiment explores data patterns.\n\n# Methods\nStatistical analysis and ML models.\n\n# Results\nThe conclusion: significant improvement in all metrics.\n\nThe data clearly supports our hypothesis.",
        RUBRIC_MD, 0.80, 1.0, None,
    ),
    # 18. Whitespace-only
    (
        "   \n\n\t  ",
        Rubric(pass_threshold=0.55), 0.0, 0.60, None,
    ),
    # 19. Large but low-quality text (no structure)
    (
        "word " * 300,
        Rubric(min_length=100, expected_format="text", topic_keywords=["analysis", "result"]),
        0.10, 0.70, None,
    ),
    # 20. Perfect multi-format (JSON with all extras)
    (
        json.dumps({
            "name": "Full Analysis Report",
            "description": "Comprehensive performance analysis with detailed metrics",
            "score": 0.92,
            "metadata": {"author": "agent", "version": "1.0"},
        }),
        RUBRIC_JSON, 0.80, 1.0, None,
    ),
]


class TestScoringAccuracy:
    """Test that scores fall within expected ranges (±0.05 tolerance built into ranges)."""

    @pytest.mark.parametrize(
        "content,rubric,min_score,max_score,expected_rating",
        TEST_SUBMISSIONS,
        ids=[f"submission_{i+1}" for i in range(len(TEST_SUBMISSIONS))],
    )
    def test_submission(self, content, rubric, min_score, max_score, expected_rating):
        result = score_submission(content, rubric)
        assert isinstance(result, ScoreResult)
        assert min_score <= result.weighted_score <= max_score, (
            f"Score {result.weighted_score} not in [{min_score}, {max_score}]. "
            f"Scores: {result.scores}, Feedback: {result.feedback}"
        )
        if expected_rating:
            assert result.quality_rating == expected_rating, (
                f"Expected rating '{expected_rating}', got '{result.quality_rating}'"
            )
        # All dimension scores 0–1
        for dim, s in result.scores.items():
            assert 0.0 <= s <= 1.0, f"Dimension {dim} score {s} out of range"


class TestPerformance:
    """100 submissions must score in <10 seconds."""

    def test_batch_100_under_10s(self):
        submissions = [s[0] for s in TEST_SUBMISSIONS] * 5  # 100 submissions
        start = time.perf_counter()
        results = score_batch(submissions)
        elapsed = time.perf_counter() - start
        assert len(results) == 100
        assert elapsed < 10.0, f"Batch took {elapsed:.2f}s (limit: 10s)"


class TestEdgeCases:
    def test_dict_output(self):
        result = score_submission_dict("Hello world")
        assert isinstance(result, dict)
        assert "weighted_score" in result

    def test_none_rubric(self):
        result = score_submission("Some content here.")
        assert result.weighted_score > 0

    def test_pass_threshold_respected(self):
        rubric = Rubric(pass_threshold=0.99)
        result = score_submission("brief", rubric)
        assert result.pass_threshold is False


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
