"""Example scorecards demonstrating input/output of the Quality Scorer."""

import json
import sys
sys.path.insert(0, "..")

from scorer import QualityScorer
from rubric import Rubric, ValidityRule


def example_json_scoring():
    """Score a JSON API specification."""
    rubric = Rubric(
        required_fields=["name", "description", "version", "endpoints", "authentication"],
        keywords=["api", "rest", "authentication", "users", "endpoints"],
        validity_rules=[
            ValidityRule(field="name", dtype="str"),
            ValidityRule(field="version", dtype="str", pattern=r"^\d+\.\d+"),
            ValidityRule(field="rate_limit", dtype="int", min_val=0, max_val=10000),
        ],
        expected_format="json",
    )

    submission = json.dumps({
        "name": "UserAPI",
        "description": "A REST API for user management and authentication",
        "version": "2.1.0",
        "endpoints": ["/users", "/auth", "/profiles"],
        "authentication": "OAuth2",
        "rate_limit": 1000,
    }, indent=2)

    scorer = QualityScorer(rubric)
    result = scorer.score(submission)

    print("=" * 60)
    print("EXAMPLE 1: JSON API Specification")
    print("=" * 60)
    print(f"\nInput format detected: {result.detected_format}")
    print(f"\n{result.to_json()}")
    print()


def example_markdown_scoring():
    """Score a markdown documentation submission."""
    rubric = Rubric(
        required_sections=["Overview", "Installation", "Usage", "API"],
        keywords=["install", "configure", "api", "example", "documentation"],
        expected_format="markdown",
    )

    submission = """# Project Documentation

## Overview

This project provides a comprehensive REST API for managing users.

## Installation

```bash
pip install myproject
```

Configure your environment variables before running.

## Usage

Import the library and create a client instance:

```python
from myproject import Client
client = Client(api_key="your-key")
```

## API Endpoints

- `GET /users` - List all users
- `POST /users` - Create a new user
- `GET /users/:id` - Get user by ID

For more examples, see the documentation.
"""

    scorer = QualityScorer(rubric)
    result = scorer.score(submission)

    print("=" * 60)
    print("EXAMPLE 2: Markdown Documentation")
    print("=" * 60)
    print(f"\nInput format detected: {result.detected_format}")
    print(f"\n{result.to_json()}")
    print()


def example_code_scoring():
    """Score a code submission."""
    rubric = Rubric(
        keywords=["class", "function", "validate", "error", "return"],
        expected_format="code",
    )

    submission = '''"""Data validation module."""

from typing import Any, Optional


class Validator:
    """Validates input data against rules."""

    def __init__(self, strict: bool = True) -> None:
        self.strict = strict
        self.errors: list = []

    def validate_string(self, value: Any, min_len: int = 0) -> bool:
        """Validate a string value."""
        if not isinstance(value, str):
            self.errors.append(f"Expected string, got {type(value).__name__}")
            return False
        if len(value) < min_len:
            self.errors.append(f"String too short: {len(value)} < {min_len}")
            return False
        return True

    def validate_number(self, value: Any, min_val: Optional[float] = None) -> bool:
        """Validate a numeric value."""
        if not isinstance(value, (int, float)):
            self.errors.append(f"Expected number, got {type(value).__name__}")
            return False
        if min_val is not None and value < min_val:
            self.errors.append(f"Value {value} below minimum {min_val}")
            return False
        return True
'''

    scorer = QualityScorer(rubric)
    result = scorer.score(submission)

    print("=" * 60)
    print("EXAMPLE 3: Code Submission")
    print("=" * 60)
    print(f"\nInput format detected: {result.detected_format}")
    print(f"\n{result.to_json()}")
    print()


def example_poor_submission():
    """Score a poor-quality submission."""
    rubric = Rubric(
        required_fields=["name", "description", "version", "endpoints"],
        keywords=["api", "authentication", "documentation"],
    )

    submission = '{"name": "x"}'

    scorer = QualityScorer(rubric)
    result = scorer.score(submission)

    print("=" * 60)
    print("EXAMPLE 4: Poor Quality Submission")
    print("=" * 60)
    print(f"\nInput format detected: {result.detected_format}")
    print(f"\n{result.to_json()}")
    print()


if __name__ == "__main__":
    example_json_scoring()
    example_markdown_scoring()
    example_code_scoring()
    example_poor_submission()
