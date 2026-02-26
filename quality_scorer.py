"""
Multi-Dimensional Quality Scorer for Structured Content

Scores structured submissions (JSON, markdown, code, text) against a rubric
returning a 0-1 weighted score with per-dimension feedback.

Dimensions:
- Completeness (0.30): Are all required fields/sections present?
- Format Compliance (0.20): Does it follow the expected structure?
- Coverage (0.25): How thoroughly does it address the topic?
- Clarity (0.15): Is the content clear and well-organized?
- Validity (0.10): Is the content syntactically/semantically valid?
"""

import json
import re
from dataclasses import dataclass, field
from typing import Any, Optional
from enum import Enum


class ContentFormat(Enum):
    JSON = "json"
    MARKDOWN = "markdown"
    CODE = "code"
    TEXT = "text"


@dataclass
class ScoringRubric:
    """Define expected structure for scoring"""
    required_fields: list[str] = field(default_factory=list)
    optional_fields: list[str] = field(default_factory=list)
    min_length: int = 0
    max_length: int = 100000
    required_sections: list[str] = field(default_factory=list)
    code_language: Optional[str] = None


@dataclass
class ScoreResult:
    """Scoring output structure"""
    weighted_score: float
    quality_rating: str  # "excellent", "good", "fair", "poor"
    scores: dict[str, float]
    feedback: list[str]
    pass_threshold: bool
    format_detected: str
    
    def to_dict(self) -> dict:
        return {
            "weighted_score": round(self.weighted_score, 4),
            "quality_rating": self.quality_rating,
            "scores": {k: round(v, 4) for k, v in self.scores.items()},
            "feedback": self.feedback,
            "pass_threshold": self.pass_threshold,
            "format_detected": self.format_detected
        }


# Dimension weights
WEIGHTS = {
    "completeness": 0.30,
    "format_compliance": 0.20,
    "coverage": 0.25,
    "clarity": 0.15,
    "validity": 0.10
}

PASS_THRESHOLD = 0.6


def detect_format(content: str) -> ContentFormat:
    """Auto-detect content format"""
    content = content.strip()
    
    # Try JSON
    if content.startswith(("{", "[")):
        try:
            json.loads(content)
            return ContentFormat.JSON
        except json.JSONDecodeError:
            pass
    
    # Check for markdown indicators
    md_patterns = [
        r'^#{1,6}\s',  # Headers
        r'^\*\*.*\*\*',  # Bold
        r'^\[.*\]\(.*\)',  # Links
        r'^```',  # Code blocks
        r'^\|.*\|',  # Tables
        r'^[-*+]\s',  # Lists
    ]
    md_score = sum(1 for p in md_patterns if re.search(p, content, re.MULTILINE))
    if md_score >= 2:
        return ContentFormat.MARKDOWN
    
    # Check for code
    code_patterns = [
        r'^\s*(def|class|function|const|let|var|import|from|public|private)\s',
        r'[{};]\s*$',
        r'^\s*//|^\s*#(?!#)|^\s*/\*',
    ]
    code_score = sum(1 for p in code_patterns if re.search(p, content, re.MULTILINE))
    if code_score >= 2:
        return ContentFormat.CODE
    
    return ContentFormat.TEXT


def score_completeness(content: str, fmt: ContentFormat, rubric: ScoringRubric) -> tuple[float, list[str]]:
    """Score: Are all required fields/sections present?"""
    feedback = []
    score = 1.0
    
    if fmt == ContentFormat.JSON:
        try:
            data = json.loads(content)
            if isinstance(data, dict):
                present = set(data.keys())
                required = set(rubric.required_fields) if rubric.required_fields else set()
                missing = required - present
                if missing:
                    penalty = len(missing) / max(len(required), 1)
                    score -= penalty * 0.8
                    feedback.append(f"Missing required fields: {', '.join(missing)}")
                # Bonus for optional fields
                optional = set(rubric.optional_fields) if rubric.optional_fields else set()
                bonus_fields = present & optional
                if bonus_fields:
                    score = min(1.0, score + len(bonus_fields) * 0.05)
        except json.JSONDecodeError:
            score = 0.3
            feedback.append("Invalid JSON structure")
    
    elif fmt == ContentFormat.MARKDOWN:
        for section in rubric.required_sections:
            if section.lower() not in content.lower():
                score -= 0.15
                feedback.append(f"Missing section: {section}")
    
    # Length check
    length = len(content)
    if length < rubric.min_length:
        score -= 0.2
        feedback.append(f"Content too short ({length} < {rubric.min_length})")
    elif length > rubric.max_length:
        score -= 0.1
        feedback.append(f"Content exceeds max length ({length} > {rubric.max_length})")
    
    if not feedback:
        feedback.append("All required elements present")
    
    return max(0.0, min(1.0, score)), feedback


def score_format_compliance(content: str, fmt: ContentFormat, rubric: ScoringRubric) -> tuple[float, list[str]]:
    """Score: Does it follow the expected structure?"""
    feedback = []
    score = 1.0
    
    if fmt == ContentFormat.JSON:
        try:
            data = json.loads(content)
            # Check for proper nesting, no nulls where unexpected
            if isinstance(data, dict):
                null_fields = [k for k, v in data.items() if v is None]
                if null_fields:
                    score -= 0.1
                    feedback.append(f"Null values in: {', '.join(null_fields[:3])}")
            feedback.append("Valid JSON structure") if score > 0.8 else None
        except json.JSONDecodeError as e:
            score = 0.2
            feedback.append(f"JSON parse error: {str(e)[:50]}")
    
    elif fmt == ContentFormat.MARKDOWN:
        # Check heading hierarchy
        headings = re.findall(r'^(#{1,6})\s', content, re.MULTILINE)
        if headings:
            levels = [len(h) for h in headings]
            if levels[0] != 1 and levels[0] != 2:
                score -= 0.1
                feedback.append("Document should start with h1 or h2")
            # Check for skipped levels
            for i in range(1, len(levels)):
                if levels[i] > levels[i-1] + 1:
                    score -= 0.05
                    feedback.append("Heading levels should not skip")
                    break
        
        # Check for proper list formatting
        bad_lists = re.findall(r'^[*-][^\s]', content, re.MULTILINE)
        if bad_lists:
            score -= 0.1
            feedback.append("List items need space after marker")
    
    elif fmt == ContentFormat.CODE:
        # Basic code quality checks
        lines = content.split('\n')
        empty_lines = sum(1 for l in lines if not l.strip())
        if empty_lines / max(len(lines), 1) > 0.4:
            score -= 0.1
            feedback.append("Excessive empty lines")
        
        # Check indentation consistency
        indents = [len(l) - len(l.lstrip()) for l in lines if l.strip()]
        if indents:
            common_indent = min(i for i in indents if i > 0) if any(i > 0 for i in indents) else 0
            if common_indent not in (2, 4):
                score -= 0.05
                feedback.append("Non-standard indentation")
    
    if not feedback:
        feedback.append("Good format compliance")
    
    return max(0.0, min(1.0, score)), [f for f in feedback if f]


def score_coverage(content: str, fmt: ContentFormat, rubric: ScoringRubric) -> tuple[float, list[str]]:
    """Score: How thoroughly does it address the topic?"""
    feedback = []
    score = 0.7  # Start at baseline
    
    # Word count / content density
    words = len(content.split())
    if words < 50:
        score -= 0.2
        feedback.append("Content may be too brief")
    elif words > 200:
        score += 0.1
        feedback.append("Good content depth")
    
    if fmt == ContentFormat.JSON:
        try:
            data = json.loads(content)
            if isinstance(data, dict):
                # More fields = better coverage
                field_count = len(data)
                if field_count >= 5:
                    score += 0.15
                elif field_count >= 3:
                    score += 0.1
                # Check for nested structures (indicates detail)
                nested = sum(1 for v in data.values() if isinstance(v, (dict, list)))
                if nested > 0:
                    score += 0.05
                    feedback.append("Good structural depth")
        except json.JSONDecodeError:
            pass
    
    elif fmt == ContentFormat.MARKDOWN:
        # Count sections
        sections = len(re.findall(r'^#{1,6}\s', content, re.MULTILINE))
        if sections >= 3:
            score += 0.1
            feedback.append("Well-organized with multiple sections")
        
        # Check for examples/code blocks
        if '```' in content:
            score += 0.05
            feedback.append("Includes code examples")
    
    if not feedback:
        feedback.append("Adequate coverage")
    
    return max(0.0, min(1.0, score)), feedback


def score_clarity(content: str, fmt: ContentFormat, rubric: ScoringRubric) -> tuple[float, list[str]]:
    """Score: Is the content clear and well-organized?"""
    feedback = []
    score = 0.8
    
    # Check for very long lines (readability)
    lines = content.split('\n')
    long_lines = sum(1 for l in lines if len(l) > 120)
    if long_lines > len(lines) * 0.3:
        score -= 0.1
        feedback.append("Many long lines reduce readability")
    
    # Check sentence length (for text/markdown)
    if fmt in (ContentFormat.TEXT, ContentFormat.MARKDOWN):
        sentences = re.split(r'[.!?]+', content)
        avg_words = sum(len(s.split()) for s in sentences) / max(len(sentences), 1)
        if avg_words > 35:
            score -= 0.1
            feedback.append("Sentences may be too long")
        elif avg_words < 5:
            score -= 0.05
            feedback.append("Sentences may be too fragmented")
    
    # Check for consistent naming (JSON/code)
    if fmt in (ContentFormat.JSON, ContentFormat.CODE):
        # Mix of camelCase and snake_case?
        camel = len(re.findall(r'[a-z][A-Z]', content))
        snake = len(re.findall(r'[a-z]_[a-z]', content))
        if camel > 2 and snake > 2:
            score -= 0.1
            feedback.append("Inconsistent naming convention")
    
    if not feedback:
        feedback.append("Clear and well-organized")
    
    return max(0.0, min(1.0, score)), feedback


def score_validity(content: str, fmt: ContentFormat, rubric: ScoringRubric) -> tuple[float, list[str]]:
    """Score: Is the content syntactically/semantically valid?"""
    feedback = []
    score = 1.0
    
    if fmt == ContentFormat.JSON:
        try:
            json.loads(content)
            feedback.append("Valid JSON syntax")
        except json.JSONDecodeError as e:
            score = 0.0
            feedback.append(f"Invalid JSON: {str(e)[:50]}")
    
    elif fmt == ContentFormat.CODE:
        # Basic syntax checks
        brackets = {'(': ')', '[': ']', '{': '}'}
        stack = []
        for char in content:
            if char in brackets:
                stack.append(brackets[char])
            elif char in brackets.values():
                if not stack or stack.pop() != char:
                    score -= 0.3
                    feedback.append("Unbalanced brackets")
                    break
        if stack:
            score -= 0.2
            feedback.append("Unclosed brackets")
        
        # Check for common syntax errors
        if re.search(r';;|,,|\)\(|\]\[', content):
            score -= 0.1
            feedback.append("Possible syntax errors detected")
    
    elif fmt == ContentFormat.MARKDOWN:
        # Check for unclosed formatting
        if content.count('```') % 2 != 0:
            score -= 0.2
            feedback.append("Unclosed code block")
        if content.count('**') % 2 != 0:
            score -= 0.1
            feedback.append("Unclosed bold formatting")
    
    if not feedback:
        feedback.append("Content is valid")
    
    return max(0.0, min(1.0, score)), feedback


def get_quality_rating(score: float) -> str:
    """Convert numeric score to quality rating"""
    if score >= 0.85:
        return "excellent"
    elif score >= 0.70:
        return "good"
    elif score >= 0.50:
        return "fair"
    else:
        return "poor"


def score_content(
    content: str,
    rubric: Optional[ScoringRubric] = None,
    format_hint: Optional[ContentFormat] = None
) -> ScoreResult:
    """
    Main scoring function.
    
    Args:
        content: The content to score
        rubric: Optional scoring rubric with requirements
        format_hint: Optional format hint (auto-detected if not provided)
    
    Returns:
        ScoreResult with weighted score and feedback
    """
    if rubric is None:
        rubric = ScoringRubric()
    
    # Detect format
    fmt = format_hint or detect_format(content)
    
    # Score each dimension
    completeness_score, completeness_fb = score_completeness(content, fmt, rubric)
    format_score, format_fb = score_format_compliance(content, fmt, rubric)
    coverage_score, coverage_fb = score_coverage(content, fmt, rubric)
    clarity_score, clarity_fb = score_clarity(content, fmt, rubric)
    validity_score, validity_fb = score_validity(content, fmt, rubric)
    
    # Calculate weighted score
    scores = {
        "completeness": completeness_score,
        "format_compliance": format_score,
        "coverage": coverage_score,
        "clarity": clarity_score,
        "validity": validity_score
    }
    
    weighted_score = sum(scores[dim] * WEIGHTS[dim] for dim in WEIGHTS)
    
    # Collect feedback
    all_feedback = []
    all_feedback.extend([f"[Completeness] {f}" for f in completeness_fb])
    all_feedback.extend([f"[Format] {f}" for f in format_fb])
    all_feedback.extend([f"[Coverage] {f}" for f in coverage_fb])
    all_feedback.extend([f"[Clarity] {f}" for f in clarity_fb])
    all_feedback.extend([f"[Validity] {f}" for f in validity_fb])
    
    return ScoreResult(
        weighted_score=weighted_score,
        quality_rating=get_quality_rating(weighted_score),
        scores=scores,
        feedback=all_feedback,
        pass_threshold=weighted_score >= PASS_THRESHOLD,
        format_detected=fmt.value
    )


def score_batch(
    submissions: list[str],
    rubric: Optional[ScoringRubric] = None
) -> list[ScoreResult]:
    """
    Score multiple submissions efficiently.
    Processes 100+ submissions in <10s.
    """
    return [score_content(s, rubric) for s in submissions]


# CLI / Testing
if __name__ == "__main__":
    # Example usage
    test_json = '''
    {
        "title": "My Article",
        "content": "This is the main content of the article with enough text to be meaningful.",
        "author": "John Doe",
        "tags": ["python", "api", "tutorial"],
        "published": true
    }
    '''
    
    test_markdown = '''
    # Getting Started
    
    This guide covers the basics.
    
    ## Installation
    
    ```bash
    pip install mypackage
    ```
    
    ## Usage
    
    Call the main function to get started.
    
    - Step 1: Import
    - Step 2: Configure
    - Step 3: Run
    '''
    
    print("=== JSON Test ===")
    result = score_content(test_json)
    print(json.dumps(result.to_dict(), indent=2))
    
    print("\n=== Markdown Test ===")
    result = score_content(test_markdown)
    print(json.dumps(result.to_dict(), indent=2))
    
    print("\n=== Batch Test (100 items) ===")
    import time
    batch = [test_json] * 100
    start = time.time()
    results = score_batch(batch)
    elapsed = time.time() - start
    print(f"Scored 100 submissions in {elapsed:.3f}s")
