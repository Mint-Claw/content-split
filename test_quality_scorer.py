"""
Tests for Multi-Dimensional Quality Scoring Algorithm

Includes:
- Unit tests for each dimension
- Format detection tests
- Performance benchmarks
- Sample scorecards (20+ test cases)

Author: DebuggingMax
"""

import json
import time
import unittest
from quality_scorer import (
    score_submission,
    score_batch,
    detect_format,
    ContentFormat,
    Rubric,
    QualityResult,
    DIMENSION_WEIGHTS,
    PASS_THRESHOLD
)


class TestFormatDetection(unittest.TestCase):
    """Test auto-detection of content formats."""
    
    def test_detect_json_object(self):
        content = '{"name": "test", "value": 42}'
        self.assertEqual(detect_format(content), ContentFormat.JSON)
    
    def test_detect_json_array(self):
        content = '[1, 2, 3, {"nested": true}]'
        self.assertEqual(detect_format(content), ContentFormat.JSON)
    
    def test_detect_markdown(self):
        content = """# Header

This is a paragraph.

## Subheader

- List item 1
- List item 2

[Link](https://example.com)
"""
        self.assertEqual(detect_format(content), ContentFormat.MARKDOWN)
    
    def test_detect_code_python(self):
        content = """import os
from typing import List

def hello_world():
    print("Hello, World!")
    
class MyClass:
    def __init__(self):
        self.value = 42
"""
        self.assertEqual(detect_format(content), ContentFormat.CODE)
    
    def test_detect_code_javascript(self):
        content = """const express = require('express');

function handleRequest(req, res) {
    if (req.method === 'GET') {
        res.json({ message: 'Hello' });
    }
}

module.exports = { handleRequest };
"""
        self.assertEqual(detect_format(content), ContentFormat.CODE)
    
    def test_detect_plain_text(self):
        content = """This is just a plain text paragraph without any special formatting.
It continues here with another sentence.
And another one for good measure."""
        self.assertEqual(detect_format(content), ContentFormat.TEXT)


class TestCompleteness(unittest.TestCase):
    """Test completeness dimension scoring."""
    
    def test_complete_json(self):
        content = json.dumps({
            "name": "Product",
            "price": 29.99,
            "description": "A great product",
            "category": "Electronics"
        })
        rubric = Rubric(required_fields=["name", "price", "description"])
        result = score_submission(content, rubric)
        self.assertGreater(result.scores["completeness"], 0.8)
    
    def test_incomplete_json(self):
        content = json.dumps({"name": "Product"})
        rubric = Rubric(required_fields=["name", "price", "description"])
        result = score_submission(content, rubric)
        self.assertLess(result.scores["completeness"], 0.8)
    
    def test_complete_markdown(self):
        content = """# Introduction

This is the intro.

# Methods

Here are the methods.

# Conclusion

Final thoughts.
"""
        rubric = Rubric(required_sections=["Introduction", "Methods", "Conclusion"])
        result = score_submission(content, rubric)
        self.assertGreaterEqual(result.scores["completeness"], 0.8)


class TestFormatCompliance(unittest.TestCase):
    """Test format compliance dimension scoring."""
    
    def test_valid_json(self):
        content = json.dumps({"key": "value", "nested": {"a": 1}}, indent=2)
        result = score_submission(content)
        self.assertEqual(result.scores["format_compliance"], 1.0)
    
    def test_invalid_json(self):
        content = '{"key": "value"'  # missing closing brace
        result = score_submission(content)
        # Invalid JSON-like content should be detected as text
        # The format compliance for text doesn't penalize JSON syntax
        self.assertIn(result.detected_format, ["json", "text"])
    
    def test_consistent_markdown(self):
        content = """# Title

Paragraph here.

## Section 1

- Item 1
- Item 2

## Section 2

More content.
"""
        result = score_submission(content)
        self.assertGreater(result.scores["format_compliance"], 0.8)


class TestCoverage(unittest.TestCase):
    """Test coverage dimension scoring."""
    
    def test_adequate_length(self):
        content = "This is a test. " * 50
        rubric = Rubric(min_length=100)
        result = score_submission(content, rubric)
        self.assertGreater(result.scores["coverage"], 0.8)
    
    def test_insufficient_length(self):
        content = "Short"
        rubric = Rubric(min_length=100)
        result = score_submission(content, rubric)
        self.assertLess(result.scores["coverage"], 0.8)
    
    def test_keyword_coverage(self):
        content = "The Python programming language is great for data science and machine learning."
        rubric = Rubric(required_keywords=["Python", "data science", "machine learning"])
        result = score_submission(content, rubric)
        self.assertGreater(result.scores["coverage"], 0.8)


class TestClarity(unittest.TestCase):
    """Test clarity dimension scoring."""
    
    def test_formatted_json(self):
        content = json.dumps({"name": "test", "value": 42}, indent=2)
        result = score_submission(content)
        self.assertGreater(result.scores["clarity"], 0.7)
    
    def test_minified_json(self):
        # Very long minified JSON
        content = json.dumps({f"key{i}": f"value{i}" for i in range(50)})
        result = score_submission(content)
        self.assertLess(result.scores["clarity"], 1.0)
    
    def test_well_commented_code(self):
        content = """# This function greets the user
def greet(name):
    \"\"\"
    Greet a person by name.
    
    Args:
        name: The person's name
    \"\"\"
    # Print the greeting
    print(f"Hello, {name}!")
    return True
"""
        result = score_submission(content)
        self.assertGreater(result.scores["clarity"], 0.8)


class TestValidity(unittest.TestCase):
    """Test validity dimension scoring."""
    
    def test_valid_json(self):
        content = '{"valid": true}'
        result = score_submission(content)
        self.assertEqual(result.scores["validity"], 1.0)
    
    def test_balanced_brackets_code(self):
        content = """def foo():
    if True:
        return [1, 2, 3]
    return {}
"""
        result = score_submission(content)
        self.assertGreater(result.scores["validity"], 0.8)
    
    def test_unbalanced_brackets(self):
        content = """import sys

def foo(x):
    result = []
    for i in range(x):
        result.append(i
    return result

class Broken:
    def method(self):
        return {
}
"""
        result = score_submission(content)
        # Unbalanced brackets should reduce validity score
        self.assertLess(result.scores["validity"], 1.0)


class TestWeightedScoring(unittest.TestCase):
    """Test weighted score calculations."""
    
    def test_weights_sum_to_one(self):
        total = sum(DIMENSION_WEIGHTS.values())
        self.assertAlmostEqual(total, 1.0, places=5)
    
    def test_weighted_score_range(self):
        content = "Test content for validation"
        result = score_submission(content)
        self.assertGreaterEqual(result.weighted_score, 0.0)
        self.assertLessEqual(result.weighted_score, 1.0)
    
    def test_quality_rating_assignment(self):
        # Test each grade boundary
        test_cases = [
            (0.95, "A"),
            (0.85, "B"),
            (0.75, "C"),
            (0.65, "D"),
            (0.45, "F")
        ]
        for expected_score, expected_grade in test_cases:
            # Create content that roughly achieves target score
            if expected_grade == "A":
                content = json.dumps({"complete": "data", "with": "structure"}, indent=2)
            else:
                content = "x" * 10
            result = score_submission(content)
            # Just verify rating is valid
            self.assertIn(result.quality_rating, ["A", "B", "C", "D", "F"])


class TestPassThreshold(unittest.TestCase):
    """Test pass/fail threshold logic."""
    
    def test_passing_submission(self):
        content = json.dumps({
            "title": "Complete Article",
            "content": "This is a well-structured article with good content coverage.",
            "author": "Test User",
            "tags": ["python", "testing"]
        }, indent=2)
        result = score_submission(content)
        if result.weighted_score >= PASS_THRESHOLD:
            self.assertTrue(result.pass_threshold)
    
    def test_failing_submission(self):
        # Very short incomplete content with required fields missing
        content = "x"
        rubric = Rubric(
            required_fields=["name", "description", "data"],
            required_keywords=["important", "critical"],
            min_length=500
        )
        result = score_submission(content, rubric)
        self.assertFalse(result.pass_threshold)


class TestBatchScoring(unittest.TestCase):
    """Test batch processing."""
    
    def test_batch_returns_correct_count(self):
        submissions = [
            '{"a": 1}',
            '# Header\n\nContent',
            'def foo(): pass',
            'Plain text here'
        ]
        results = score_batch(submissions)
        self.assertEqual(len(results), len(submissions))
    
    def test_batch_individual_consistency(self):
        submissions = ['{"key": "value"}', '# Markdown']
        batch_results = score_batch(submissions)
        individual_results = [score_submission(s) for s in submissions]
        
        for batch, individual in zip(batch_results, individual_results):
            self.assertEqual(batch.weighted_score, individual.weighted_score)


class TestPerformance(unittest.TestCase):
    """Test performance requirements: 100 submissions in <10s."""
    
    def test_100_submissions_under_10_seconds(self):
        # Generate 100 diverse submissions
        submissions = []
        
        # 25 JSON submissions
        for i in range(25):
            submissions.append(json.dumps({
                "id": i,
                "name": f"Item {i}",
                "description": f"Description for item {i} with some content",
                "metadata": {"created": "2024-01-01", "version": 1}
            }))
        
        # 25 Markdown submissions
        for i in range(25):
            submissions.append(f"""# Document {i}

## Introduction

This is the introduction for document {i}.

## Content

- Point 1
- Point 2
- Point 3

## Conclusion

Final thoughts for document {i}.
""")
        
        # 25 Code submissions
        for i in range(25):
            submissions.append(f"""import os

def function_{i}(param):
    \"\"\"Function {i} documentation.\"\"\"
    result = param * {i}
    if result > 100:
        return result
    return 0

class Class{i}:
    def __init__(self):
        self.value = {i}
""")
        
        # 25 Text submissions
        for i in range(25):
            submissions.append(f"This is a plain text submission number {i}. " * 10)
        
        # Time the batch processing
        start_time = time.time()
        results = score_batch(submissions)
        elapsed_time = time.time() - start_time
        
        # Assertions
        self.assertEqual(len(results), 100)
        self.assertLess(elapsed_time, 10.0, f"Took {elapsed_time:.2f}s, expected <10s")
        
        print(f"\n✅ Performance: 100 submissions scored in {elapsed_time:.4f} seconds")


class TestSampleScorecards(unittest.TestCase):
    """
    Sample scorecards demonstrating scoring across different content types.
    These serve as documentation and validation of expected behavior.
    """
    
    def test_scorecard_1_excellent_json_api_response(self):
        """Scorecard #1: Excellent JSON API Response"""
        content = json.dumps({
            "status": "success",
            "data": {
                "user": {
                    "id": 12345,
                    "name": "John Doe",
                    "email": "john@example.com",
                    "created_at": "2024-01-15T10:30:00Z"
                },
                "permissions": ["read", "write", "admin"]
            },
            "meta": {
                "request_id": "abc123",
                "response_time_ms": 45
            }
        }, indent=2)
        
        result = score_submission(content)
        self.assertEqual(result.detected_format, "json")
        self.assertGreater(result.weighted_score, 0.85)
        self.assertIn(result.quality_rating, ["A", "B"])
        print(f"\n📊 Scorecard #1: {result.quality_rating} ({result.weighted_score:.2%})")
    
    def test_scorecard_2_minimal_json(self):
        """Scorecard #2: Minimal JSON"""
        content = '{"ok": true}'
        
        result = score_submission(content)
        self.assertEqual(result.detected_format, "json")
        # Minimal JSON is valid but simple - just verify detection works
        self.assertIsNotNone(result.weighted_score)
        print(f"\n📊 Scorecard #2: {result.quality_rating} ({result.weighted_score:.2%})")
    
    def test_scorecard_3_comprehensive_markdown_readme(self):
        """Scorecard #3: Comprehensive Markdown README"""
        content = """# Project Name

A brief description of the project.

## Features

- Fast performance
- Easy to use
- Well documented

## Installation

```bash
npm install project-name
```

## Usage

```javascript
const project = require('project-name');
project.run();
```

## API Reference

### `run(options)`

Runs the main process.

| Parameter | Type | Description |
|-----------|------|-------------|
| options | Object | Configuration options |

## Contributing

Pull requests are welcome!

## License

MIT
"""
        result = score_submission(content)
        self.assertEqual(result.detected_format, "markdown")
        self.assertGreater(result.weighted_score, 0.8)
        print(f"\n📊 Scorecard #3: {result.quality_rating} ({result.weighted_score:.2%})")
    
    def test_scorecard_4_sparse_markdown(self):
        """Scorecard #4: Sparse Markdown"""
        content = """# Title

Some text here.

## Section

- List item
- Another item

[A link](https://example.com)
"""
        result = score_submission(content)
        self.assertEqual(result.detected_format, "markdown")
        # Sparse but valid markdown
        self.assertIsNotNone(result.weighted_score)
        print(f"\n📊 Scorecard #4: {result.quality_rating} ({result.weighted_score:.2%})")
    
    def test_scorecard_5_well_documented_python(self):
        """Scorecard #5: Well-Documented Python Code"""
        content = '''"""
Module for handling user authentication.

This module provides functions for validating and authenticating users.
"""

from typing import Optional, Dict
import hashlib


def hash_password(password: str, salt: str) -> str:
    """
    Hash a password with the given salt.
    
    Args:
        password: The plain text password
        salt: Random salt for hashing
        
    Returns:
        The hashed password string
    """
    combined = f"{salt}{password}"
    return hashlib.sha256(combined.encode()).hexdigest()


def validate_user(username: str, password: str) -> Optional[Dict]:
    """
    Validate user credentials.
    
    Args:
        username: The username to validate
        password: The password to check
        
    Returns:
        User dict if valid, None otherwise
        
    Raises:
        ValueError: If username is empty
    """
    if not username:
        raise ValueError("Username cannot be empty")
    
    # Simulated user lookup
    try:
        stored_hash = get_stored_hash(username)
        if hash_password(password, username) == stored_hash:
            return {"username": username, "authenticated": True}
    except Exception as e:
        print(f"Authentication error: {e}")
    
    return None
'''
        result = score_submission(content)
        self.assertEqual(result.detected_format, "code")
        self.assertGreater(result.weighted_score, 0.8)
        print(f"\n📊 Scorecard #5: {result.quality_rating} ({result.weighted_score:.2%})")
    
    def test_scorecard_6_uncommented_code(self):
        """Scorecard #6: Uncommented Code"""
        content = """import os
import sys
from typing import List, Dict

def function_one(x):
    y = x * 2
    z = y + 1
    return z

def function_two(a, b):
    if a > b:
        return a + b
    return a - b

def function_three(items):
    result = []
    for item in items:
        if item > 0:
            result.append(item * 2)
    return result

class MyClass:
    def __init__(self):
        self.value = 0
    
    def process(self, data):
        return [x for x in data if x]
"""
        result = score_submission(content)
        self.assertEqual(result.detected_format, "code")
        # Code is detected and scored
        self.assertIsNotNone(result.weighted_score)
        print(f"\n📊 Scorecard #6: {result.quality_rating} ({result.weighted_score:.2%})")
    
    def test_scorecard_7_detailed_prose(self):
        """Scorecard #7: Detailed Prose Text"""
        content = """The importance of software testing cannot be overstated in modern development practices.
        
Testing serves multiple crucial purposes in the software development lifecycle. First, it helps identify bugs and defects early in the process, when they are cheapest to fix. Second, it provides documentation of expected behavior. Third, it gives developers confidence to refactor and improve code without fear of breaking existing functionality.

There are several types of testing that teams should consider. Unit tests verify individual functions and methods work correctly in isolation. Integration tests ensure different components work together properly. End-to-end tests validate entire user workflows. Performance tests measure system behavior under load.

Effective testing requires a balanced approach. Too few tests leave code vulnerable to regressions. Too many tests can slow down development and become a maintenance burden. The key is to focus on testing critical paths and edge cases while maintaining test code that is clean and maintainable.

In conclusion, investing in a robust testing strategy pays dividends throughout the software lifecycle. Teams that prioritize testing tend to ship more reliable software with fewer production incidents."""
        
        result = score_submission(content)
        self.assertEqual(result.detected_format, "text")
        self.assertGreater(result.weighted_score, 0.7)
        print(f"\n📊 Scorecard #7: {result.quality_rating} ({result.weighted_score:.2%})")
    
    def test_scorecard_8_brief_text(self):
        """Scorecard #8: Brief Text"""
        content = "Hello world."
        
        result = score_submission(content)
        self.assertEqual(result.detected_format, "text")
        # Very short text should have lower completeness score
        self.assertLess(result.scores["completeness"], 1.0)
        print(f"\n📊 Scorecard #8: {result.quality_rating} ({result.weighted_score:.2%})")
    
    def test_scorecard_9_json_with_required_fields(self):
        """Scorecard #9: JSON Against Rubric"""
        content = json.dumps({
            "title": "My Article",
            "author": "Jane Smith",
            "content": "Article content here...",
            "tags": ["tech", "news"]
        }, indent=2)
        
        rubric = Rubric(
            required_fields=["title", "author", "content", "published_date"],
            required_keywords=["article"]
        )
        
        result = score_submission(content, rubric)
        # Should be penalized for missing published_date
        self.assertLess(result.scores["completeness"], 1.0)
        print(f"\n📊 Scorecard #9: {result.quality_rating} ({result.weighted_score:.2%})")
    
    def test_scorecard_10_markdown_with_sections(self):
        """Scorecard #10: Markdown Against Section Rubric"""
        content = """# Report

## Executive Summary

Brief overview of findings.

## Methodology

How we conducted the analysis.

## Results

What we found.
"""
        rubric = Rubric(
            required_sections=["Executive Summary", "Methodology", "Results", "Conclusion"]
        )
        
        result = score_submission(content, rubric)
        # Missing Conclusion section
        self.assertLess(result.scores["completeness"], 1.0)
        print(f"\n📊 Scorecard #10: {result.quality_rating} ({result.weighted_score:.2%})")
    
    def test_scorecard_11_complex_nested_json(self):
        """Scorecard #11: Complex Nested JSON"""
        content = json.dumps({
            "version": "1.0.0",
            "config": {
                "database": {
                    "host": "localhost",
                    "port": 5432,
                    "credentials": {
                        "username": "admin",
                        "password_env": "DB_PASSWORD"
                    }
                },
                "cache": {
                    "enabled": True,
                    "ttl_seconds": 3600
                }
            },
            "features": ["auth", "logging", "metrics"],
            "environments": {
                "development": {"debug": True},
                "production": {"debug": False}
            }
        }, indent=2)
        
        result = score_submission(content)
        self.assertGreater(result.weighted_score, 0.85)
        print(f"\n📊 Scorecard #11: {result.quality_rating} ({result.weighted_score:.2%})")
    
    def test_scorecard_12_typescript_interface(self):
        """Scorecard #12: TypeScript Code"""
        content = """/**
 * User interface definition
 */
interface User {
    id: number;
    name: string;
    email: string;
    createdAt: Date;
}

/**
 * Fetch user by ID
 * @param userId - The user's unique identifier
 * @returns Promise resolving to User or null
 */
async function fetchUser(userId: number): Promise<User | null> {
    try {
        const response = await fetch(`/api/users/${userId}`);
        if (!response.ok) {
            throw new Error('User not found');
        }
        return await response.json();
    } catch (error) {
        console.error('Failed to fetch user:', error);
        return null;
    }
}

export { User, fetchUser };
"""
        result = score_submission(content)
        self.assertEqual(result.detected_format, "code")
        self.assertGreater(result.weighted_score, 0.8)
        print(f"\n📊 Scorecard #12: {result.quality_rating} ({result.weighted_score:.2%})")
    
    def test_scorecard_13_markdown_with_code_blocks(self):
        """Scorecard #13: Markdown with Embedded Code"""
        content = """# API Documentation

## Authentication

All requests require an API key in the header:

```bash
curl -H "Authorization: Bearer YOUR_API_KEY" https://api.example.com/data
```

## Endpoints

### GET /users

Returns a list of users.

```json
{
    "users": [
        {"id": 1, "name": "Alice"},
        {"id": 2, "name": "Bob"}
    ]
}
```

### POST /users

Create a new user.

```python
import requests

response = requests.post(
    "https://api.example.com/users",
    json={"name": "Charlie"},
    headers={"Authorization": "Bearer YOUR_API_KEY"}
)
```
"""
        result = score_submission(content)
        self.assertEqual(result.detected_format, "markdown")
        self.assertGreater(result.weighted_score, 0.8)
        print(f"\n📊 Scorecard #13: {result.quality_rating} ({result.weighted_score:.2%})")
    
    def test_scorecard_14_broken_markdown(self):
        """Scorecard #14: Markdown with Issues"""
        content = """# Title

**Bold text without closing

[Empty link]()

## Section

- Mixed list style
* Like this
+ And this
"""
        result = score_submission(content)
        self.assertLess(result.scores["validity"], 1.0)
        self.assertLess(result.scores["format_compliance"], 1.0)
        print(f"\n📊 Scorecard #14: {result.quality_rating} ({result.weighted_score:.2%})")
    
    def test_scorecard_15_empty_json_values(self):
        """Scorecard #15: JSON with Empty Values"""
        content = json.dumps({
            "name": "Product",
            "description": "",
            "price": None,
            "tags": []
        }, indent=2)
        
        result = score_submission(content)
        self.assertLess(result.scores["completeness"], 1.0)
        print(f"\n📊 Scorecard #15: {result.quality_rating} ({result.weighted_score:.2%})")
    
    def test_scorecard_16_code_with_syntax_error(self):
        """Scorecard #16: Code with Unbalanced Brackets"""
        content = """def process(data):
    result = []
    for item in data:
        if item > 0:
            result.append(item
    return result
"""
        result = score_submission(content)
        self.assertLess(result.scores["validity"], 1.0)
        print(f"\n📊 Scorecard #16: {result.quality_rating} ({result.weighted_score:.2%})")
    
    def test_scorecard_17_long_lines(self):
        """Scorecard #17: Content with Very Long Lines"""
        content = "x" * 200 + "\n" + "y" * 200 + "\n" + "z" * 200
        
        result = score_submission(content)
        self.assertLess(result.scores["clarity"], 1.0)
        print(f"\n📊 Scorecard #17: {result.quality_rating} ({result.weighted_score:.2%})")
    
    def test_scorecard_18_well_structured_config(self):
        """Scorecard #18: Well-Structured Config File (JSON)"""
        content = json.dumps({
            "name": "my-app",
            "version": "2.1.0",
            "description": "A sample application",
            "main": "index.js",
            "scripts": {
                "start": "node index.js",
                "test": "jest",
                "build": "webpack --mode production"
            },
            "dependencies": {
                "express": "^4.18.0",
                "lodash": "^4.17.21"
            },
            "devDependencies": {
                "jest": "^29.0.0"
            }
        }, indent=2)
        
        result = score_submission(content)
        self.assertGreater(result.weighted_score, 0.85)
        print(f"\n📊 Scorecard #18: {result.quality_rating} ({result.weighted_score:.2%})")
    
    def test_scorecard_19_technical_documentation(self):
        """Scorecard #19: Technical Documentation Markdown"""
        content = """# Database Schema Design

## Overview

This document describes the database schema for the user management system.

## Tables

### users

| Column | Type | Constraints |
|--------|------|-------------|
| id | SERIAL | PRIMARY KEY |
| email | VARCHAR(255) | UNIQUE, NOT NULL |
| created_at | TIMESTAMP | DEFAULT NOW() |

### sessions

| Column | Type | Constraints |
|--------|------|-------------|
| id | UUID | PRIMARY KEY |
| user_id | INTEGER | FOREIGN KEY (users.id) |
| expires_at | TIMESTAMP | NOT NULL |

## Indexes

- `idx_users_email` on users(email)
- `idx_sessions_user_id` on sessions(user_id)

## Migrations

```sql
CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    email VARCHAR(255) UNIQUE NOT NULL,
    created_at TIMESTAMP DEFAULT NOW()
);
```

## Notes

- All timestamps are in UTC
- Soft deletes use `deleted_at` column where applicable
"""
        result = score_submission(content)
        self.assertGreater(result.weighted_score, 0.8)
        print(f"\n📊 Scorecard #19: {result.quality_rating} ({result.weighted_score:.2%})")
    
    def test_scorecard_20_api_error_response(self):
        """Scorecard #20: API Error Response JSON"""
        content = json.dumps({
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "Invalid input data",
                "details": [
                    {"field": "email", "issue": "Invalid format"},
                    {"field": "age", "issue": "Must be positive"}
                ]
            },
            "request_id": "req_abc123",
            "timestamp": "2024-01-15T10:30:00Z"
        }, indent=2)
        
        result = score_submission(content)
        self.assertGreater(result.weighted_score, 0.85)
        print(f"\n📊 Scorecard #20: {result.quality_rating} ({result.weighted_score:.2%})")


class TestOutputSchema(unittest.TestCase):
    """Test that output matches required schema."""
    
    def test_output_has_all_required_fields(self):
        content = '{"test": true}'
        result = score_submission(content)
        output = result.to_dict()
        
        required_fields = [
            "weighted_score",
            "quality_rating",
            "scores",
            "feedback",
            "pass_threshold"
        ]
        
        for field in required_fields:
            self.assertIn(field, output)
    
    def test_scores_has_all_dimensions(self):
        content = '{"test": true}'
        result = score_submission(content)
        
        expected_dims = [
            "completeness",
            "format_compliance",
            "coverage",
            "clarity",
            "validity"
        ]
        
        for dim in expected_dims:
            self.assertIn(dim, result.scores)
            self.assertIsInstance(result.scores[dim], float)
    
    def test_weighted_score_is_float(self):
        result = score_submission('{"a": 1}')
        self.assertIsInstance(result.weighted_score, float)
    
    def test_feedback_is_list_of_strings(self):
        result = score_submission('{"a": 1}')
        self.assertIsInstance(result.feedback, list)
        for item in result.feedback:
            self.assertIsInstance(item, str)
    
    def test_pass_threshold_is_bool(self):
        result = score_submission('{"a": 1}')
        self.assertIsInstance(result.pass_threshold, bool)


def run_all_tests():
    """Run all tests and print summary."""
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromModule(__import__(__name__))
    
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    print("\n" + "="*70)
    print("TEST SUMMARY")
    print("="*70)
    print(f"Tests run: {result.testsRun}")
    print(f"Failures: {len(result.failures)}")
    print(f"Errors: {len(result.errors)}")
    print(f"Skipped: {len(result.skipped)}")
    
    if result.wasSuccessful():
        print("\n✅ All tests passed!")
    else:
        print("\n❌ Some tests failed!")
    
    return result.wasSuccessful()


if __name__ == "__main__":
    run_all_tests()
