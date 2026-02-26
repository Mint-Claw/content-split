#!/usr/bin/env python3
"""
Example usage of quality_scorer.py
"""

import json
from quality_scorer import QualityScorer, score_submission


def example_json():
    """Example: Scoring JSON content"""
    print("=" * 60)
    print("Example 1: JSON Content")
    print("=" * 60)
    
    content = json.dumps({
        "user": {
            "id": 12345,
            "name": "Alice Johnson",
            "email": "alice@example.com",
            "profile": {
                "bio": "Software engineer passionate about AI",
                "location": "San Francisco, CA",
                "skills": ["Python", "JavaScript", "Machine Learning"]
            }
        },
        "posts": [
            {
                "id": 1,
                "title": "Getting Started with AI",
                "content": "A comprehensive guide to artificial intelligence...",
                "tags": ["AI", "tutorial", "beginner"]
            },
            {
                "id": 2,
                "title": "Advanced Python Techniques",
                "content": "Deep dive into Python's advanced features...",
                "tags": ["Python", "advanced", "programming"]
            }
        ],
        "stats": {
            "total_posts": 2,
            "followers": 1523,
            "following": 342
        }
    }, indent=2)
    
    scorer = QualityScorer()
    result = scorer.score(content)
    
    print(f"\nContent Preview:\n{content[:200]}...\n")
    print(f"Weighted Score: {result.weighted_score}")
    print(f"Quality Rating: {result.quality_rating}")
    print(f"Pass Threshold: {result.pass_threshold}")
    print(f"\nDimension Scores:")
    for dim, score in result.scores.items():
        print(f"  {dim.capitalize()}: {score:.3f}")
    print(f"\nFeedback:")
    for fb in result.feedback:
        print(f"  • {fb}")
    print()


def example_markdown():
    """Example: Scoring Markdown content"""
    print("=" * 60)
    print("Example 2: Markdown Content")
    print("=" * 60)
    
    content = """# Complete Guide to Quality Scoring

## Overview

This guide explains how to use the multi-dimensional quality scoring system
for evaluating structured content across different formats.

## Key Features

* **Auto-detection**: Automatically identifies JSON, Markdown, Code, or Text
* **Multi-dimensional**: Scores across 5 key dimensions
* **Fast**: Processes 100 submissions in under 10 seconds
* **Actionable feedback**: Provides specific improvement suggestions

## Scoring Dimensions

### 1. Completeness (30%)

Evaluates whether all required elements are present:

- JSON: Keys, nested structures, array elements
- Markdown: Headers, content sections, lists
- Code: Functions, classes, documentation
- Text: Paragraphs, sentences, punctuation

### 2. Format Compliance (20%)

Checks syntax and structural validity:

- JSON: Valid syntax, proper nesting
- Markdown: Valid headers, proper links
- Code: Balanced braces, proper indentation
- Text: Proper spacing, capitalization

### 3. Coverage (25%)

Assesses depth and breadth of content:

- Sufficient detail in all sections
- Adequate length and complexity
- Multiple examples or use cases

### 4. Clarity (15%)

Measures readability and organization:

- Logical structure and flow
- Appropriate line lengths
- Good use of whitespace

### 5. Validity (10%)

Ensures logical consistency:

- No placeholder text
- No empty sections
- No contradictions

## Usage Example

```python
from quality_scorer import QualityScorer

scorer = QualityScorer()
result = scorer.score(your_content)

print(f"Score: {result.weighted_score}")
print(f"Rating: {result.quality_rating}")
```

## Conclusion

The quality scoring system provides objective, actionable feedback to help
improve content quality across all formats.
"""
    
    scorer = QualityScorer()
    result = scorer.score(content)
    
    print(f"\nContent Preview:\n{content[:200]}...\n")
    print(f"Weighted Score: {result.weighted_score}")
    print(f"Quality Rating: {result.quality_rating}")
    print(f"Pass Threshold: {result.pass_threshold}")
    print(f"\nDimension Scores:")
    for dim, score in result.scores.items():
        print(f"  {dim.capitalize()}: {score:.3f}")
    print(f"\nFeedback:")
    for fb in result.feedback:
        print(f"  • {fb}")
    print()


def example_code():
    """Example: Scoring code content"""
    print("=" * 60)
    print("Example 3: Code Content")
    print("=" * 60)
    
    content = """
#!/usr/bin/env python3
\"\"\"
Data processing utilities for content analysis.
\"\"\"

import json
from typing import List, Dict, Any


def parse_json_safely(content: str) -> Dict[str, Any]:
    \"\"\"
    Safely parse JSON content with error handling.
    
    Args:
        content: JSON string to parse
        
    Returns:
        Parsed dictionary or empty dict on error
    \"\"\"
    try:
        return json.loads(content)
    except json.JSONDecodeError as e:
        print(f"JSON parse error: {e}")
        return {}


def calculate_statistics(data: List[float]) -> Dict[str, float]:
    \"\"\"
    Calculate basic statistics for a list of numbers.
    
    Args:
        data: List of numeric values
        
    Returns:
        Dictionary with mean, median, min, max
    \"\"\"
    if not data:
        return {"mean": 0, "median": 0, "min": 0, "max": 0}
    
    sorted_data = sorted(data)
    n = len(data)
    
    return {
        "mean": sum(data) / n,
        "median": sorted_data[n // 2],
        "min": sorted_data[0],
        "max": sorted_data[-1]
    }


class ContentAnalyzer:
    \"\"\"Analyze content quality and structure.\"\"\"
    
    def __init__(self, threshold: float = 0.7):
        \"\"\"
        Initialize analyzer.
        
        Args:
            threshold: Minimum quality threshold
        \"\"\"
        self.threshold = threshold
        self.results = []
    
    def analyze(self, content: str) -> Dict[str, Any]:
        \"\"\"
        Analyze content and return quality metrics.
        
        Args:
            content: Content to analyze
            
        Returns:
            Analysis results dictionary
        \"\"\"
        # Implementation here
        result = {
            "length": len(content),
            "words": len(content.split()),
            "quality": 0.85
        }
        self.results.append(result)
        return result
    
    def get_summary(self) -> Dict[str, Any]:
        \"\"\"Get summary of all analyses.\"\"\"
        if not self.results:
            return {}
        
        qualities = [r["quality"] for r in self.results]
        return {
            "total_analyzed": len(self.results),
            "avg_quality": sum(qualities) / len(qualities),
            "pass_rate": sum(1 for q in qualities if q >= self.threshold) / len(qualities)
        }
"""
    
    scorer = QualityScorer()
    result = scorer.score(content)
    
    print(f"\nContent Preview:\n{content[:200]}...\n")
    print(f"Weighted Score: {result.weighted_score}")
    print(f"Quality Rating: {result.quality_rating}")
    print(f"Pass Threshold: {result.pass_threshold}")
    print(f"\nDimension Scores:")
    for dim, score in result.scores.items():
        print(f"  {dim.capitalize()}: {score:.3f}")
    print(f"\nFeedback:")
    for fb in result.feedback:
        print(f"  • {fb}")
    print()


def example_batch_scoring():
    """Example: Batch scoring multiple submissions"""
    print("=" * 60)
    print("Example 4: Batch Scoring")
    print("=" * 60)
    
    submissions = [
        ('{"name": "John", "age": 30}', "Simple JSON"),
        ('# Title\n\nContent here.', "Basic Markdown"),
        ('def hello():\n    print("Hello")', "Simple Code"),
        ('This is a short text.', "Plain Text"),
    ]
    
    scorer = QualityScorer()
    
    print("\nScoring multiple submissions:\n")
    for content, label in submissions:
        result = scorer.score(content)
        print(f"{label:20} | Score: {result.weighted_score:.3f} | Rating: {result.quality_rating:3} | Pass: {result.pass_threshold}")
    print()


def example_comparison():
    """Example: Comparing good vs poor content"""
    print("=" * 60)
    print("Example 5: Quality Comparison")
    print("=" * 60)
    
    good_json = json.dumps({
        "product": {
            "id": "prod_123",
            "name": "Premium Widget",
            "description": "High-quality widget with advanced features",
            "price": 99.99,
            "features": ["Feature A", "Feature B", "Feature C"],
            "reviews": [
                {"rating": 5, "comment": "Excellent product!"},
                {"rating": 4, "comment": "Very good, minor issues"}
            ]
        }
    }, indent=2)
    
    poor_json = '{"a": null, "b": ""}'
    
    scorer = QualityScorer()
    
    print("\nGood JSON:")
    result_good = scorer.score(good_json)
    print(f"  Score: {result_good.weighted_score:.3f} | Rating: {result_good.quality_rating}")
    
    print("\nPoor JSON:")
    result_poor = scorer.score(poor_json)
    print(f"  Score: {result_poor.weighted_score:.3f} | Rating: {result_poor.quality_rating}")
    print(f"  Issues: {', '.join(result_poor.feedback[1:])}")
    print()


if __name__ == '__main__':
    example_json()
    example_markdown()
    example_code()
    example_batch_scoring()
    example_comparison()
    
    print("=" * 60)
    print("All examples completed!")
    print("=" * 60)
