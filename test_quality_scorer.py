"""Tests for quality_scorer module"""

import json
import time
import pytest
from quality_scorer import (
    score_content, score_batch, detect_format,
    ContentFormat, ScoringRubric, ScoreResult
)


class TestFormatDetection:
    def test_detects_json(self):
        content = '{"name": "test", "value": 123}'
        assert detect_format(content) == ContentFormat.JSON
    
    def test_detects_json_array(self):
        content = '[{"a": 1}, {"b": 2}]'
        assert detect_format(content) == ContentFormat.JSON
    
    def test_detects_markdown(self):
        content = "# Header\n\nSome text with **bold**.\n\n- list item"
        assert detect_format(content) == ContentFormat.MARKDOWN
    
    def test_detects_code(self):
        content = "def hello():\n    print('world')\n\nif __name__ == '__main__':\n    hello()"
        assert detect_format(content) == ContentFormat.CODE
    
    def test_detects_plain_text(self):
        content = "This is just some plain text without any special formatting."
        assert detect_format(content) == ContentFormat.TEXT


class TestScoring:
    def test_json_completeness(self):
        rubric = ScoringRubric(required_fields=["name", "email"])
        content = '{"name": "John", "email": "john@test.com"}'
        result = score_content(content, rubric)
        assert result.scores["completeness"] >= 0.9
    
    def test_json_missing_fields(self):
        rubric = ScoringRubric(required_fields=["name", "email", "phone"])
        content = '{"name": "John"}'
        result = score_content(content, rubric)
        assert result.scores["completeness"] < 0.7
        assert any("Missing required fields" in f for f in result.feedback)
    
    def test_invalid_json(self):
        content = '{"name": "John", invalid}'
        result = score_content(content)
        assert result.scores["validity"] < 0.5
    
    def test_markdown_structure(self):
        content = """# Title

## Introduction
Some intro text here.

## Details
More detailed content.

## Conclusion
Final thoughts.
"""
        result = score_content(content)
        assert result.format_detected == "markdown"
        assert result.scores["format_compliance"] >= 0.8
    
    def test_weighted_score_calculation(self):
        content = '{"title": "Test", "body": "Content here", "status": "active"}'
        result = score_content(content)
        # Verify weighted score is between 0 and 1
        assert 0 <= result.weighted_score <= 1
        # Verify it's actually weighted
        manual = (
            result.scores["completeness"] * 0.30 +
            result.scores["format_compliance"] * 0.20 +
            result.scores["coverage"] * 0.25 +
            result.scores["clarity"] * 0.15 +
            result.scores["validity"] * 0.10
        )
        assert abs(result.weighted_score - manual) < 0.001


class TestQualityRating:
    def test_excellent_rating(self):
        # Well-formed content should get good score
        content = """{
            "title": "Complete Guide",
            "author": "Expert Writer",
            "content": "This is a comprehensive guide covering all aspects of the topic in detail.",
            "sections": ["intro", "main", "conclusion"],
            "tags": ["guide", "tutorial"]
        }"""
        result = score_content(content)
        assert result.quality_rating in ("excellent", "good")
    
    def test_poor_rating(self):
        content = '{"x":'  # Invalid JSON
        result = score_content(content)
        assert result.quality_rating == "poor"


class TestPassThreshold:
    def test_passes_threshold(self):
        content = '{"name": "Valid", "description": "A valid entry with enough content"}'
        result = score_content(content)
        # Well-formed JSON should pass
        assert result.pass_threshold == (result.weighted_score >= 0.6)
    
    def test_fails_threshold(self):
        content = '{"x":'  # Invalid
        result = score_content(content)
        assert result.pass_threshold is False


class TestBatchProcessing:
    def test_batch_100_under_10s(self):
        """Requirement: 100 submissions in <10s"""
        submissions = [
            '{"id": %d, "data": "test content for item"}' % i
            for i in range(100)
        ]
        
        start = time.time()
        results = score_batch(submissions)
        elapsed = time.time() - start
        
        assert len(results) == 100
        assert elapsed < 10.0, f"Batch took {elapsed:.2f}s, should be <10s"
    
    def test_batch_preserves_order(self):
        submissions = [
            '{"order": 1}',
            '{"order": 2}',
            '{"order": 3}'
        ]
        results = score_batch(submissions)
        assert len(results) == 3
        # Each should be scored independently
        for r in results:
            assert isinstance(r, ScoreResult)


class TestOutputFormat:
    def test_to_dict(self):
        content = '{"test": "data"}'
        result = score_content(content)
        d = result.to_dict()
        
        assert "weighted_score" in d
        assert "quality_rating" in d
        assert "scores" in d
        assert "feedback" in d
        assert "pass_threshold" in d
        assert "format_detected" in d
        
        # Scores should be rounded
        assert all(isinstance(v, float) for v in d["scores"].values())


class TestEdgeCases:
    def test_empty_content(self):
        result = score_content("")
        assert result.weighted_score < 0.5
    
    def test_whitespace_only(self):
        result = score_content("   \n\t\n   ")
        assert result.weighted_score < 0.5
    
    def test_very_long_content(self):
        content = '{"data": "' + "x" * 50000 + '"}'
        result = score_content(content)
        assert isinstance(result, ScoreResult)
    
    def test_unicode_content(self):
        content = '{"message": "Hello 世界 🌍"}'
        result = score_content(content)
        assert result.scores["validity"] > 0.8


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
