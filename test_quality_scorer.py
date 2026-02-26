#!/usr/bin/env python3
"""
Tests for quality_scorer.py
"""

import json
import time
from quality_scorer import QualityScorer, score_submission


def test_format_detection():
    """Test auto-format detection"""
    scorer = QualityScorer()
    
    # JSON
    assert scorer.detect_format('{"key": "value"}') == 'json'
    assert scorer.detect_format('[1, 2, 3]') == 'json'
    
    # Markdown
    assert scorer.detect_format('# Header\n\nContent') == 'markdown'
    assert scorer.detect_format('* List item') == 'markdown'
    
    # Code
    assert scorer.detect_format('def function():\n    pass') == 'code'
    assert scorer.detect_format('function test() { }') == 'code'
    
    # Text
    assert scorer.detect_format('Just plain text here.') == 'text'
    
    print("✓ Format detection tests passed")


def test_json_scoring():
    """Test JSON content scoring"""
    scorer = QualityScorer()
    
    # Good JSON
    good_json = json.dumps({
        "user": {
            "name": "Alice",
            "email": "alice@example.com",
            "profile": {
                "bio": "Software engineer",
                "skills": ["Python", "JavaScript", "Go"]
            }
        },
        "posts": [
            {"id": 1, "title": "First Post", "content": "Hello world"},
            {"id": 2, "title": "Second Post", "content": "More content"}
        ]
    }, indent=2)
    
    result = scorer.score(good_json)
    assert result.weighted_score >= 0.70, f"Expected >= 0.70, got {result.weighted_score}"
    assert result.pass_threshold == True
    
    # Poor JSON
    poor_json = '{"a": null}'
    result = scorer.score(poor_json)
    assert result.weighted_score < 0.70
    
    print("✓ JSON scoring tests passed")


def test_markdown_scoring():
    """Test markdown content scoring"""
    scorer = QualityScorer()
    
    # Good markdown
    good_md = """# Main Title

## Introduction

This is a comprehensive guide with multiple sections.

## Features

* Feature one with detailed description
* Feature two with examples
* Feature three with use cases

## Usage

1. First step
2. Second step
3. Third step

## Conclusion

Summary of the content with clear takeaways.
"""
    
    result = scorer.score(good_md)
    assert result.weighted_score >= 0.70, f"Expected >= 0.70, got {result.weighted_score}"
    assert result.pass_threshold == True
    
    # Poor markdown
    poor_md = "# Title\n\nShort."
    result = scorer.score(poor_md)
    assert result.weighted_score < 0.70
    
    print("✓ Markdown scoring tests passed")


def test_code_scoring():
    """Test code content scoring"""
    scorer = QualityScorer()
    
    # Good code
    good_code = """
def calculate_sum(numbers):
    \"\"\"Calculate sum of numbers.\"\"\"
    total = 0
    for num in numbers:
        total += num
    return total

def calculate_average(numbers):
    \"\"\"Calculate average of numbers.\"\"\"
    if not numbers:
        return 0
    return calculate_sum(numbers) / len(numbers)

class Calculator:
    \"\"\"Simple calculator class.\"\"\"
    
    def __init__(self):
        self.history = []
    
    def add(self, a, b):
        \"\"\"Add two numbers.\"\"\"
        result = a + b
        self.history.append(result)
        return result
"""
    
    result = scorer.score(good_code)
    assert result.weighted_score >= 0.70, f"Expected >= 0.70, got {result.weighted_score}"
    assert result.pass_threshold == True
    
    # Poor code
    poor_code = "def f():\npass"
    result = scorer.score(poor_code)
    assert result.weighted_score < 0.70
    
    print("✓ Code scoring tests passed")


def test_text_scoring():
    """Test plain text scoring"""
    scorer = QualityScorer()
    
    # Good text
    good_text = """
The quick brown fox jumps over the lazy dog. This is a comprehensive paragraph
that contains multiple sentences with proper punctuation and structure.

Another paragraph follows with additional content. The text flows naturally
and maintains good readability throughout. Each sentence contributes to the
overall message and clarity of the content.

A third paragraph adds even more depth. The content is well-organized with
clear separation between ideas. This demonstrates proper text formatting
and structure for quality assessment.
"""
    
    result = scorer.score(good_text)
    assert result.weighted_score >= 0.70, f"Expected >= 0.70, got {result.weighted_score}"
    assert result.pass_threshold == True
    
    # Poor text
    poor_text = "Short text."
    result = scorer.score(poor_text)
    assert result.weighted_score < 0.70
    
    print("✓ Text scoring tests passed")


def test_performance():
    """Test performance requirement: 100 submissions < 10s"""
    scorer = QualityScorer()
    
    test_contents = [
        '{"key": "value", "nested": {"data": [1, 2, 3]}}',
        '# Title\n\n* Item 1\n* Item 2\n* Item 3',
        'def test():\n    return True',
        'This is plain text with multiple sentences. It has good structure.',
    ] * 25  # 100 submissions
    
    start = time.time()
    results = [scorer.score(content) for content in test_contents]
    elapsed = time.time() - start
    
    assert len(results) == 100
    assert elapsed < 10.0, f"Performance test failed: {elapsed:.2f}s > 10s"
    
    print(f"✓ Performance test passed: 100 submissions in {elapsed:.2f}s")


def test_edge_cases():
    """Test edge cases"""
    scorer = QualityScorer()
    
    # Empty content
    result = scorer.score("")
    assert result.weighted_score == 0.0
    assert result.pass_threshold == False
    
    # Whitespace only
    result = scorer.score("   \n\n   ")
    assert result.weighted_score == 0.0
    
    # Invalid JSON (detected as text, not JSON)
    result = scorer.score('{"invalid": json}')
    # Should be detected as text, not JSON, so format score won't be 0
    assert result.weighted_score > 0.0
    
    # Very long content
    long_content = "word " * 10000
    result = scorer.score(long_content)
    assert result.weighted_score > 0.0
    
    print("✓ Edge case tests passed")


def test_score_dimensions():
    """Test individual dimension scoring"""
    scorer = QualityScorer()
    
    content = json.dumps({
        "complete": "data",
        "nested": {"structure": "present"},
        "array": [1, 2, 3]
    }, indent=2)
    
    result = scorer.score(content)
    
    # Check all dimensions are present
    assert 'completeness' in result.scores
    assert 'format' in result.scores
    assert 'coverage' in result.scores
    assert 'clarity' in result.scores
    assert 'validity' in result.scores
    
    # Check all scores are between 0 and 1
    for dim, score in result.scores.items():
        assert 0.0 <= score <= 1.0, f"{dim} score {score} out of range"
    
    # Check weighted score calculation
    expected = sum(result.scores[dim] * scorer.WEIGHTS[dim] for dim in scorer.WEIGHTS)
    assert abs(result.weighted_score - expected) < 0.001
    
    print("✓ Dimension scoring tests passed")


def test_quality_ratings():
    """Test quality rating assignment"""
    scorer = QualityScorer()
    
    # Create content with known scores
    excellent = json.dumps({
        "comprehensive": "data",
        "well_structured": {
            "nested": "properly",
            "with_arrays": [1, 2, 3, 4, 5],
            "descriptive_keys": "present"
        },
        "multiple_sections": {
            "section_one": "content",
            "section_two": "more content",
            "section_three": "even more"
        }
    }, indent=2)
    
    result = scorer.score(excellent)
    assert result.quality_rating in ['A+', 'A', 'B+', 'B', 'C+', 'C', 'D', 'F']
    
    print("✓ Quality rating tests passed")


def test_feedback_generation():
    """Test feedback generation"""
    scorer = QualityScorer()
    
    # Content with issues
    poor_content = '{"a": null, "b": ""}'
    result = scorer.score(poor_content)
    
    assert len(result.feedback) > 0
    assert any('format' in f.lower() or 'detected' in f.lower() for f in result.feedback)
    
    print("✓ Feedback generation tests passed")


def run_all_tests():
    """Run all tests"""
    print("Running quality scorer tests...\n")
    
    test_format_detection()
    test_json_scoring()
    test_markdown_scoring()
    test_code_scoring()
    test_text_scoring()
    test_performance()
    test_edge_cases()
    test_score_dimensions()
    test_quality_ratings()
    test_feedback_generation()
    
    print("\n✅ All tests passed!")


if __name__ == '__main__':
    run_all_tests()
