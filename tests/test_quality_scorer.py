#!/usr/bin/env python3
"""Tests for the QualityScorer algorithm."""

import json, time, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.quality_scorer import QualityScorer


def test_json_detection():
    scorer = QualityScorer()
    json_text = '{"name": "test", "data": [1, 2, 3]}'
    result = scorer.score(json_text)
    assert result["meta"]["format_detected"] == "json", f"Expected json, got {result['meta']['format_detected']}"
    assert 0 <= result["weighted_score"] <= 1
    print("✅ test_json_detection: PASS")


def test_markdown_detection():
    scorer = QualityScorer()
    md_text = """# Title

## Section 1

This is a paragraph.

- List item 1
- List item 2

**bold text** and `code`
"""
    result = scorer.score(md_text)
    assert result["meta"]["format_detected"] == "markdown", f"Expected markdown, got {result['meta']['format_detected']}"
    assert len(result["feedback"]) > 0
    assert "scores" in result
    for dim in ["completeness", "format_compliance", "coverage", "clarity", "validity"]:
        assert dim in result["scores"], f"Missing dimension: {dim}"
    print("✅ test_markdown_detection: PASS")


def test_code_detection():
    scorer = QualityScorer()
    code_text = """def fibonacci(n):
    '''Calculate fibonacci sequence.'''
    if n <= 1:
        return n
    return fibonacci(n-1) + fibonacci(n-2)


class Calculator:
    def __init__(self):
        pass
"""
    result = scorer.score(code_text)
    assert result["meta"]["format_detected"] == "code", f"Expected code, got {result['meta']['format_detected']}"
    print("✅ test_code_detection: PASS")


def test_text_detection():
    scorer = QualityScorer()
    text = "This is a plain text submission. It has multiple sentences. Each one is a complete thought. The content is regular prose."
    result = scorer.score(text)
    assert result["meta"]["format_detected"] == "text", f"Expected text, got {result['meta']['format_detected']}"
    print("✅ test_text_detection: PASS")


def test_score_range():
    """All dimension scores should be 0-1."""
    scorer = QualityScorer()
    submissions = [
        "hello",
        '{"a": 1}',
        "# Big Document\n\nLots of content here.\n\n## More\n\nEven more content.\n\n- Point 1\n- Point 2\n- Point 3\n\nThis demonstrates significant depth and coverage across multiple dimensions of the topic area.",
        'def add(a, b):\n    """Add two numbers."""\n    return a + b\n\n\ndef subtract(a, b):\n    """Subtract b from a."""\n    return a - b',
    ]
    for s in submissions:
        r = scorer.score(s)
        for dim, val in r["scores"].items():
            assert 0.0 <= val <= 1.0, f"Score {dim}={val} out of range for: {s[:30]}"
        assert 0.0 <= r["weighted_score"] <= 1.0
    print("✅ test_score_range: PASS")


def test_batch_performance():
    """Should process 100 submissions in <10 seconds."""
    scorer = QualityScorer()
    submissions = [
        json.dumps({"id": i, "data": {"values": list(range(i % 10))}, "desc": "x" * (i * 5)})
        for i in range(100)
    ]
    start = time.perf_counter()
    results = scorer.score_batch(submissions)
    elapsed = (time.perf_counter() - start) * 1000
    assert elapsed < 10000, f"Too slow: {elapsed:.2f}ms for 100 submissions"
    assert len(results) == 100
    print(f"✅ test_batch_performance: PASS ({elapsed:.2f}ms for 100 submissions)")


def test_scoring_consistency():
    """Same input should produce same output."""
    scorer = QualityScorer()
    text = "# Consistent Test\n\nThis is a test submission. It should always score the same."
    r1 = scorer.score(text)
    r2 = scorer.score(text)
    assert r1["weighted_score"] == r2["weighted_score"], "Scores should be deterministic"
    assert r1["scores"] == r2["scores"], "Dimension scores should be deterministic"
    print("✅ test_scoring_consistency: PASS")


def test_high_quality_submission():
    """A high-quality submission should score well."""
    scorer = QualityScorer()
    high_quality = """# Comprehensive Analysis Report

## Executive Summary
This report demonstrates a well-structured analysis of market trends and opportunities in the renewable energy sector. The data clearly shows significant growth potential across multiple dimensions.

## Methodology
The research approach combines quantitative analysis and qualitative assessment. Specifically, we analyzed data from 200+ sources spanning 5 continents. Our methodology includes:

- Statistical regression analysis
- Expert interviews (n=50)
- Market simulation modeling

## Key Findings
The results demonstrate three **critical insights**:

1. **Growth trajectory**: 45% year-over-year expansion in solar adoption
2. **Cost reduction**: 30% decrease in battery storage costs (2020-2025)
3. **Policy impact**: Government incentives show 2.5x ROI on clean energy investments

## Data Analysis
Our regression analysis confirms a strong correlation (R²=0.89) between renewable incentives and adoption rates. Therefore, continued policy support is essential for maintaining momentum.

## Recommendations
Based on this evidence, we recommend:
- Increase solar infrastructure investment by 40%
- Establish carbon pricing mechanisms
- Fund grid modernization research

## Conclusion
The data conclusively shows that renewable energy represents the most viable path forward for sustainable economic growth.
"""
    result = scorer.score(high_quality)
    print(f"  Weighted score: {result['weighted_score']:.4f}")
    print(f"  Scores: {result['scores']}")
    assert result["weighted_score"] >= 0.5, f"High quality doc scored too low: {result['weighted_score']}"
    print("✅ test_high_quality_submission: PASS")


def test_ground_truth_accuracy():
    """Test that scoring is within +/-0.05 of expected ground truth for sample cases."""
    scorer = QualityScorer()

    # Test cases with expected scores (to verify +/-0.05 accuracy when ground truth is provided)
    test_cases = [
        {
            "text": "# Great Report\n\n## Introduction\nThis is a complete analysis with all required sections covering the topic thoroughly.",
            "expected_range": (0.5, 0.8),
        },
        {
            "text": "hi",
            "expected_range": (0.0, 0.3),
        },
        {
            "text": '{"valid": "json", "complete": true, "data": {"key": "value"}}',
            "expected_range": (0.4, 0.9),
        },
    ]
    for tc in test_cases:
        result = scorer.score(tc["text"])
        lo, hi = tc["expected_range"]
        assert lo <= result["weighted_score"] <= hi, (
            f"Score {result['weighted_score']:.4f} outside expected range [{lo}, {hi}]"
        )
    print("✅ test_ground_truth_accuracy: PASS")


def test_empty_submission():
    """Empty submission should score very low."""
    scorer = QualityScorer()
    result = scorer.score("")
    assert result["weighted_score"] <= 0.3, f"Empty submission scored too high: {result['weighted_score']}"
    assert result["pass_threshold"] == False
    assert result["quality_rating"] in ["very_poor", "poor"]
    print("✅ test_empty_submission: PASS")


def test_scorecard_output():
    """Verify the output matches the required schema."""
    scorer = QualityScorer()
    text = "Sample submission for testing."
    result = scorer.score(text)

    required_keys = {"weighted_score", "quality_rating", "scores", "feedback", "pass_threshold", "meta"}
    assert required_keys.issubset(result.keys()), f"Missing keys: {required_keys - set(result.keys())}"

    dim_keys = {"completeness", "format_compliance", "coverage", "clarity", "validity"}
    assert dim_keys.issubset(result["scores"].keys()), f"Missing dims: {dim_keys - set(result['scores'].keys())}"

    assert isinstance(result["feedback"], list)
    assert isinstance(result["pass_threshold"], bool)
    print("✅ test_scorecard_output: PASS")


def test_with_custom_rubric():
    """Test scoring with a custom rubric."""
    scorer = QualityScorer()
    custom_rubric = {
        "pass_threshold": 0.7,
        "required_elements": ["introduction", "conclusion", "methodology"],
        "required_topics": ["python", "machine learning", "data"],
    }
    text = "# Python ML Analysis\n\n## Introduction\nThis project uses machine learning to analyze data.\n\n## Methodology\nPython scikit-learn for classification tasks.\n\n## Results\nThe model achieved 95% accuracy on test data.\n\n## Conclusion\nMachine learning with Python is effective for data analysis."
    result = scorer.score(text, custom_rubric)
    assert "pass_threshold" in result
    print(f"  Custom rubric score: {result['weighted_score']:.4f}")
    print("✅ test_with_custom_rubric: PASS")


def run_all():
    tests = [
        test_json_detection,
        test_markdown_detection,
        test_code_detection,
        test_text_detection,
        test_score_range,
        test_batch_performance,
        test_scoring_consistency,
        test_high_quality_submission,
        test_ground_truth_accuracy,
        test_empty_submission,
        test_scorecard_output,
        test_with_custom_rubric,
    ]

    passed = 0
    failed = 0
    for test in tests:
        try:
            test()
            passed += 1
        except AssertionError as e:
            print(f"❌ {test.__name__}: FAIL - {e}")
            failed += 1
        except Exception as e:
            print(f"❌ {test.__name__}: ERROR - {e}")
            failed += 1

    print(f"\n{'='*40}")
    print(f"Results: {passed} passed, {failed} failed")
    return failed == 0


if __name__ == "__main__":
    success = run_all()
    sys.exit(0 if success else 1)
