"""
Multi-Dimensional Quality Scoring for Structured Outputs

Scores structured submissions (JSON, markdown, code, text) against a rubric
returning a 0-1 weighted score with per-dimension feedback.

Dimensions:
- Completeness (0.30): Required fields/sections present
- Format Compliance (0.20): Correct structure for detected format
- Coverage (0.25): Topic/content coverage depth
- Clarity (0.15): Readability and organization
- Validity (0.10): Syntactic and semantic correctness

Author: DebuggingMax
License: MIT
"""

import json
import re
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Any
from enum import Enum


class ContentFormat(Enum):
    """Supported content formats."""
    JSON = "json"
    MARKDOWN = "markdown"
    CODE = "code"
    TEXT = "text"


# Dimension weights (must sum to 1.0)
DIMENSION_WEIGHTS = {
    "completeness": 0.30,
    "format_compliance": 0.20,
    "coverage": 0.25,
    "clarity": 0.15,
    "validity": 0.10
}

# Pass threshold (0.7 = 70%)
PASS_THRESHOLD = 0.70


@dataclass
class QualityResult:
    """Result of quality scoring."""
    weighted_score: float
    quality_rating: str  # A, B, C, D, F
    scores: Dict[str, float]
    feedback: List[str]
    pass_threshold: bool
    detected_format: str
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "weighted_score": round(self.weighted_score, 4),
            "quality_rating": self.quality_rating,
            "scores": {k: round(v, 4) for k, v in self.scores.items()},
            "feedback": self.feedback,
            "pass_threshold": self.pass_threshold,
            "detected_format": self.detected_format
        }


@dataclass
class Rubric:
    """Scoring rubric with optional requirements."""
    required_fields: List[str] = field(default_factory=list)
    required_sections: List[str] = field(default_factory=list)
    min_length: int = 0
    max_length: int = 100000
    required_keywords: List[str] = field(default_factory=list)
    code_language: Optional[str] = None
    

def detect_format(content: str) -> ContentFormat:
    """
    Auto-detect content format.
    
    Priorities: JSON > Code > Markdown > Text
    """
    content_stripped = content.strip()
    
    # Try JSON first
    if content_stripped.startswith('{') or content_stripped.startswith('['):
        try:
            json.loads(content_stripped)
            return ContentFormat.JSON
        except json.JSONDecodeError:
            pass
    
    # Check for code patterns
    code_patterns = [
        r'^(import |from .+ import |#include|package |using |require\()',  # imports
        r'^\s*(def |class |function |fn |func |pub fn |async fn )',  # function/class defs
        r'^\s*(if\s*\(|for\s*\(|while\s*\(|switch\s*\()',  # control flow
        r'^\s*(const |let |var |int |float |string |bool )',  # variable declarations
        r'```\w+\n',  # code blocks in markdown
    ]
    
    lines = content_stripped.split('\n')
    code_indicators = 0
    
    for line in lines[:20]:  # Check first 20 lines
        for pattern in code_patterns:
            if re.search(pattern, line, re.MULTILINE):
                code_indicators += 1
                break
    
    # Strong code indicators: braces, semicolons, common syntax
    if content_stripped.count('{') > 2 and content_stripped.count('}') > 2:
        code_indicators += 2
    if content_stripped.count(';') > 3:
        code_indicators += 1
    if re.search(r'(=>|->|::|\.\.)', content_stripped):
        code_indicators += 1
        
    if code_indicators >= 3:
        return ContentFormat.CODE
    
    # Check for Markdown patterns
    markdown_patterns = [
        r'^#{1,6}\s+.+',  # Headers
        r'^\*\*?.+\*\*?',  # Bold/italic
        r'^\s*[-*+]\s+',  # Unordered lists
        r'^\s*\d+\.\s+',  # Ordered lists
        r'\[.+\]\(.+\)',  # Links
        r'!\[.+\]\(.+\)',  # Images
        r'^```',  # Code blocks
        r'^\|.+\|',  # Tables
        r'^>\s+',  # Blockquotes
    ]
    
    markdown_score = 0
    for pattern in markdown_patterns:
        if re.search(pattern, content_stripped, re.MULTILINE):
            markdown_score += 1
    
    if markdown_score >= 2:
        return ContentFormat.MARKDOWN
    
    # Default to plain text
    return ContentFormat.TEXT


def score_completeness(content: str, format_type: ContentFormat, rubric: Rubric) -> Tuple[float, List[str]]:
    """
    Score completeness: Are required fields/sections present?
    Weight: 0.30
    """
    feedback = []
    score = 1.0
    
    if format_type == ContentFormat.JSON:
        try:
            data = json.loads(content)
            if isinstance(data, dict):
                # Check required fields
                missing_fields = []
                for field in rubric.required_fields:
                    if field not in data or data[field] is None or data[field] == "":
                        missing_fields.append(field)
                
                if missing_fields:
                    penalty = len(missing_fields) / max(len(rubric.required_fields), 1)
                    score -= penalty * 0.5
                    feedback.append(f"Missing required fields: {', '.join(missing_fields)}")
                
                # Check for empty values
                empty_count = sum(1 for v in data.values() if v in [None, "", [], {}])
                if empty_count > 0:
                    score -= (empty_count / max(len(data), 1)) * 0.3
                    feedback.append(f"{empty_count} field(s) have empty values")
            elif isinstance(data, list):
                if len(data) == 0:
                    score -= 0.5
                    feedback.append("JSON array is empty")
        except json.JSONDecodeError:
            score = 0.3
            feedback.append("Invalid JSON structure")
    
    elif format_type == ContentFormat.MARKDOWN:
        # Check for required sections (headers)
        headers = re.findall(r'^#{1,6}\s+(.+)$', content, re.MULTILINE)
        header_texts = [h.lower().strip() for h in headers]
        
        missing_sections = []
        for section in rubric.required_sections:
            if not any(section.lower() in h for h in header_texts):
                missing_sections.append(section)
        
        if missing_sections and rubric.required_sections:
            penalty = len(missing_sections) / len(rubric.required_sections)
            score -= penalty * 0.4
            feedback.append(f"Missing sections: {', '.join(missing_sections)}")
        
        # Check minimum content
        if len(content) < rubric.min_length:
            score -= 0.3
            feedback.append(f"Content too short ({len(content)} < {rubric.min_length} chars)")
    
    elif format_type == ContentFormat.CODE:
        # Check for function/class definitions
        has_functions = bool(re.search(r'(def |function |fn |func |class )', content))
        if not has_functions:
            score -= 0.2
            feedback.append("No function or class definitions found")
        
        # Check for comments/docstrings
        has_comments = bool(re.search(r'(#.*|//.*|/\*.*\*/|""".*"""|\'\'\'.*\'\'\')', content, re.DOTALL))
        if not has_comments:
            score -= 0.1
            feedback.append("No documentation or comments found")
    
    else:  # TEXT
        # Basic length check
        word_count = len(content.split())
        if word_count < 10:
            score -= 0.4
            feedback.append(f"Content too short ({word_count} words)")
        elif word_count < 50:
            score -= 0.2
            feedback.append(f"Content is brief ({word_count} words)")
    
    # Check required keywords
    if rubric.required_keywords:
        content_lower = content.lower()
        missing_keywords = [kw for kw in rubric.required_keywords if kw.lower() not in content_lower]
        if missing_keywords:
            penalty = len(missing_keywords) / len(rubric.required_keywords)
            score -= penalty * 0.3
            feedback.append(f"Missing keywords: {', '.join(missing_keywords)}")
    
    if not feedback:
        feedback.append("All required elements present")
    
    return max(0.0, min(1.0, score)), feedback


def score_format_compliance(content: str, format_type: ContentFormat, rubric: Rubric) -> Tuple[float, List[str]]:
    """
    Score format compliance: Does it follow the expected structure?
    Weight: 0.20
    """
    feedback = []
    score = 1.0
    
    if format_type == ContentFormat.JSON:
        try:
            data = json.loads(content)
            # Check for consistent types
            if isinstance(data, dict):
                # Good: has structure
                if len(data) == 0:
                    score -= 0.3
                    feedback.append("Empty JSON object")
            elif isinstance(data, list):
                if len(data) > 0:
                    # Check type consistency in array
                    types = set(type(item).__name__ for item in data)
                    if len(types) > 1:
                        score -= 0.1
                        feedback.append("Mixed types in JSON array")
        except json.JSONDecodeError as e:
            score = 0.0
            feedback.append(f"JSON parse error: {str(e)[:50]}")
    
    elif format_type == ContentFormat.MARKDOWN:
        # Check header hierarchy
        headers = re.findall(r'^(#{1,6})\s+', content, re.MULTILINE)
        if headers:
            levels = [len(h) for h in headers]
            # Check for proper nesting (no skipping levels)
            for i in range(1, len(levels)):
                if levels[i] > levels[i-1] + 1:
                    score -= 0.1
                    feedback.append("Header hierarchy has gaps")
                    break
        
        # Check for consistent list formatting
        has_dash_lists = bool(re.search(r'^\s*-\s+', content, re.MULTILINE))
        has_star_lists = bool(re.search(r'^\s*\*\s+', content, re.MULTILINE))
        has_plus_lists = bool(re.search(r'^\s*\+\s+', content, re.MULTILINE))
        
        list_styles = sum([has_dash_lists, has_star_lists, has_plus_lists])
        if list_styles > 1:
            score -= 0.1
            feedback.append("Inconsistent list marker style")
    
    elif format_type == ContentFormat.CODE:
        # Check indentation consistency
        lines = content.split('\n')
        indents = []
        for line in lines:
            if line.strip():
                spaces = len(line) - len(line.lstrip())
                if spaces > 0:
                    indents.append(spaces)
        
        if indents:
            # Check if using consistent indent size
            min_indent = min(indents) if indents else 0
            if min_indent > 0:
                inconsistent = sum(1 for i in indents if i % min_indent != 0)
                if inconsistent > len(indents) * 0.2:
                    score -= 0.2
                    feedback.append("Inconsistent indentation")
        
        # Check for balanced braces/brackets
        open_braces = content.count('{') + content.count('[') + content.count('(')
        close_braces = content.count('}') + content.count(']') + content.count(')')
        if open_braces != close_braces:
            score -= 0.3
            feedback.append("Unbalanced brackets/braces")
    
    else:  # TEXT
        # Check for reasonable paragraph structure
        paragraphs = [p.strip() for p in content.split('\n\n') if p.strip()]
        if len(paragraphs) == 1 and len(content) > 500:
            score -= 0.2
            feedback.append("Long text without paragraph breaks")
    
    if not feedback:
        feedback.append("Format structure is correct")
    
    return max(0.0, min(1.0, score)), feedback


def score_coverage(content: str, format_type: ContentFormat, rubric: Rubric) -> Tuple[float, List[str]]:
    """
    Score coverage: How well does content cover the topic?
    Weight: 0.25
    """
    feedback = []
    score = 1.0
    
    # Length-based coverage (basic heuristic)
    content_length = len(content)
    word_count = len(content.split())
    
    if content_length < rubric.min_length:
        deficit = (rubric.min_length - content_length) / rubric.min_length
        score -= deficit * 0.4
        feedback.append(f"Content length ({content_length}) below minimum ({rubric.min_length})")
    
    if content_length > rubric.max_length:
        excess = (content_length - rubric.max_length) / rubric.max_length
        score -= min(excess * 0.2, 0.3)
        feedback.append(f"Content exceeds maximum length ({rubric.max_length})")
    
    if format_type == ContentFormat.JSON:
        try:
            data = json.loads(content)
            # Check depth of structure
            def get_depth(obj, depth=0):
                if isinstance(obj, dict):
                    if not obj:
                        return depth
                    return max(get_depth(v, depth + 1) for v in obj.values())
                elif isinstance(obj, list):
                    if not obj:
                        return depth
                    return max(get_depth(item, depth + 1) for item in obj)
                return depth
            
            depth = get_depth(data)
            if depth < 2 and isinstance(data, dict) and len(data) > 0:
                score -= 0.1
                feedback.append("JSON structure is shallow (consider nesting)")
        except:
            pass
    
    elif format_type == ContentFormat.MARKDOWN:
        # Check for variety of elements
        has_headers = bool(re.search(r'^#+\s+', content, re.MULTILINE))
        has_lists = bool(re.search(r'^\s*[-*+\d]+[.)]\s+', content, re.MULTILINE))
        has_code = bool(re.search(r'```', content))
        has_links = bool(re.search(r'\[.+\]\(.+\)', content))
        
        elements = sum([has_headers, has_lists, has_code, has_links])
        if elements < 2 and word_count > 100:
            score -= 0.15
            feedback.append("Limited variety in markdown elements")
    
    elif format_type == ContentFormat.CODE:
        # Check for comprehensive code (functions, error handling, etc.)
        has_error_handling = bool(re.search(r'(try:|except|catch|throw|raise|error)', content, re.IGNORECASE))
        has_returns = bool(re.search(r'\breturn\b', content))
        
        if not has_error_handling and word_count > 50:
            score -= 0.1
            feedback.append("No error handling detected")
        
        # Check for meaningful variable names (not just single letters)
        single_letter_vars = len(re.findall(r'\b[a-z]\s*=', content))
        if single_letter_vars > 5:
            score -= 0.1
            feedback.append("Many single-letter variable names")
    
    # Keyword coverage
    if rubric.required_keywords:
        content_lower = content.lower()
        found_keywords = sum(1 for kw in rubric.required_keywords if kw.lower() in content_lower)
        coverage_ratio = found_keywords / len(rubric.required_keywords)
        if coverage_ratio < 1.0:
            score -= (1.0 - coverage_ratio) * 0.2
    
    if not feedback:
        feedback.append("Good content coverage")
    
    return max(0.0, min(1.0, score)), feedback


def score_clarity(content: str, format_type: ContentFormat, rubric: Rubric) -> Tuple[float, List[str]]:
    """
    Score clarity: Is the content readable and well-organized?
    Weight: 0.15
    """
    feedback = []
    score = 1.0
    
    # Check for excessive line length
    lines = content.split('\n')
    long_lines = sum(1 for line in lines if len(line) > 120)
    if long_lines > len(lines) * 0.2:
        score -= 0.15
        feedback.append(f"{long_lines} lines exceed 120 characters")
    
    if format_type == ContentFormat.JSON:
        # Check if JSON is formatted (has newlines and indentation)
        if '\n' not in content and len(content) > 100:
            score -= 0.2
            feedback.append("JSON is not formatted (minified)")
        
        # Check for reasonable key names
        try:
            data = json.loads(content)
            if isinstance(data, dict):
                unclear_keys = [k for k in data.keys() if len(k) < 2 or k.startswith('_')]
                if unclear_keys:
                    score -= 0.1
                    feedback.append(f"Unclear key names: {', '.join(unclear_keys[:3])}")
        except:
            pass
    
    elif format_type == ContentFormat.MARKDOWN:
        # Check for proper spacing around headers
        bad_headers = len(re.findall(r'[^\n]#{1,6}\s+', content))
        if bad_headers > 0:
            score -= 0.1
            feedback.append("Headers should have blank line before them")
        
        # Average sentence length (readability)
        sentences = re.split(r'[.!?]+', content)
        sentences = [s.strip() for s in sentences if s.strip()]
        if sentences:
            avg_sentence_length = sum(len(s.split()) for s in sentences) / len(sentences)
            if avg_sentence_length > 30:
                score -= 0.1
                feedback.append("Sentences are quite long (consider breaking up)")
    
    elif format_type == ContentFormat.CODE:
        # Check for comments/documentation ratio
        comment_lines = len(re.findall(r'^\s*(#|//|/\*|\*)', content, re.MULTILINE))
        code_lines = len([l for l in lines if l.strip() and not l.strip().startswith(('#', '//', '/*', '*'))])
        
        if code_lines > 20 and comment_lines / max(code_lines, 1) < 0.1:
            score -= 0.15
            feedback.append("Low comment-to-code ratio")
        
        # Check function/variable naming
        camel_or_snake = bool(re.search(r'[a-z]+[A-Z]|[a-z]+_[a-z]', content))
        if not camel_or_snake and code_lines > 10:
            score -= 0.05
            feedback.append("Consider using camelCase or snake_case naming")
    
    else:  # TEXT
        # Check paragraph length
        paragraphs = [p for p in content.split('\n\n') if p.strip()]
        long_paragraphs = sum(1 for p in paragraphs if len(p.split()) > 150)
        if long_paragraphs > 0:
            score -= 0.1
            feedback.append("Some paragraphs are very long")
    
    # Universal: Check for repeated content
    words = content.lower().split()
    if len(words) > 20:
        word_freq = {}
        for word in words:
            if len(word) > 4:
                word_freq[word] = word_freq.get(word, 0) + 1
        
        high_repeat = sum(1 for w, c in word_freq.items() if c > len(words) * 0.1)
        if high_repeat > 3:
            score -= 0.1
            feedback.append("Possible repetitive content detected")
    
    if not feedback:
        feedback.append("Content is clear and well-organized")
    
    return max(0.0, min(1.0, score)), feedback


def score_validity(content: str, format_type: ContentFormat, rubric: Rubric) -> Tuple[float, List[str]]:
    """
    Score validity: Is the content syntactically and semantically correct?
    Weight: 0.10
    """
    feedback = []
    score = 1.0
    
    if format_type == ContentFormat.JSON:
        try:
            data = json.loads(content)
            # Check for null/None values in unexpected places
            if isinstance(data, dict):
                null_count = sum(1 for v in data.values() if v is None)
                if null_count > len(data) * 0.3:
                    score -= 0.2
                    feedback.append("Many null values in JSON")
        except json.JSONDecodeError as e:
            score = 0.0
            feedback.append(f"Invalid JSON: {str(e)[:50]}")
    
    elif format_type == ContentFormat.MARKDOWN:
        # Check for broken links (empty or malformed)
        broken_links = re.findall(r'\[([^\]]*)\]\(\s*\)', content)
        if broken_links:
            score -= 0.2
            feedback.append(f"Found {len(broken_links)} empty link(s)")
        
        # Check for unclosed formatting
        bold_count = content.count('**')
        if bold_count % 2 != 0:
            score -= 0.1
            feedback.append("Unclosed bold formatting (**)")
        
        italic_count = len(re.findall(r'(?<!\*)\*(?!\*)', content))
        if italic_count % 2 != 0:
            score -= 0.1
            feedback.append("Unclosed italic formatting (*)")
    
    elif format_type == ContentFormat.CODE:
        # Check bracket balance
        brackets = [('(', ')'), ('{', '}'), ('[', ']')]
        for open_b, close_b in brackets:
            if content.count(open_b) != content.count(close_b):
                score -= 0.2
                feedback.append(f"Unbalanced {open_b}{close_b}")
                break
        
        # Check for common syntax errors
        if re.search(r'[^=!<>]==[^=]', content):  # assignment in comparison context
            pass  # This is actually valid in some cases
        
        # Check for unclosed strings
        string_pattern = r'(["\'])(?:(?!\1)[^\\]|\\.)*$'
        if re.search(string_pattern, content, re.MULTILINE):
            score -= 0.15
            feedback.append("Possible unclosed string detected")
    
    else:  # TEXT
        # Check for obvious issues
        if content.count('  ') > len(content.split('\n')) * 2:
            score -= 0.1
            feedback.append("Multiple consecutive spaces detected")
    
    # Universal checks
    # Check encoding issues
    if '�' in content or '\ufffd' in content:
        score -= 0.2
        feedback.append("Encoding issues detected (replacement characters)")
    
    if not feedback:
        feedback.append("Content is valid")
    
    return max(0.0, min(1.0, score)), feedback


def get_quality_rating(weighted_score: float) -> str:
    """Convert weighted score to letter grade."""
    if weighted_score >= 0.90:
        return "A"
    elif weighted_score >= 0.80:
        return "B"
    elif weighted_score >= 0.70:
        return "C"
    elif weighted_score >= 0.60:
        return "D"
    else:
        return "F"


def score_submission(content: str, rubric: Optional[Rubric] = None) -> QualityResult:
    """
    Score a submission against the quality rubric.
    
    Args:
        content: The content to score
        rubric: Optional rubric with specific requirements
        
    Returns:
        QualityResult with scores, feedback, and ratings
    """
    if rubric is None:
        rubric = Rubric()
    
    # Auto-detect format
    format_type = detect_format(content)
    
    # Score each dimension
    completeness_score, completeness_feedback = score_completeness(content, format_type, rubric)
    compliance_score, compliance_feedback = score_format_compliance(content, format_type, rubric)
    coverage_score, coverage_feedback = score_coverage(content, format_type, rubric)
    clarity_score, clarity_feedback = score_clarity(content, format_type, rubric)
    validity_score, validity_feedback = score_validity(content, format_type, rubric)
    
    # Calculate weighted score
    scores = {
        "completeness": completeness_score,
        "format_compliance": compliance_score,
        "coverage": coverage_score,
        "clarity": clarity_score,
        "validity": validity_score
    }
    
    weighted_score = sum(scores[dim] * DIMENSION_WEIGHTS[dim] for dim in DIMENSION_WEIGHTS)
    
    # Combine feedback (only include non-positive feedback for brevity, plus one positive)
    all_feedback = []
    for fb_list in [completeness_feedback, compliance_feedback, coverage_feedback, clarity_feedback, validity_feedback]:
        for fb in fb_list:
            if fb not in all_feedback:
                all_feedback.append(fb)
    
    return QualityResult(
        weighted_score=weighted_score,
        quality_rating=get_quality_rating(weighted_score),
        scores=scores,
        feedback=all_feedback,
        pass_threshold=weighted_score >= PASS_THRESHOLD,
        detected_format=format_type.value
    )


def score_batch(submissions: List[str], rubric: Optional[Rubric] = None) -> List[QualityResult]:
    """
    Score multiple submissions efficiently.
    
    Args:
        submissions: List of content strings to score
        rubric: Optional shared rubric
        
    Returns:
        List of QualityResult objects
    """
    return [score_submission(content, rubric) for content in submissions]


# CLI interface
if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        # Read file or stdin
        if sys.argv[1] == "-":
            content = sys.stdin.read()
        else:
            with open(sys.argv[1], 'r') as f:
                content = f.read()
        
        result = score_submission(content)
        print(json.dumps(result.to_dict(), indent=2))
    else:
        print("Usage: python quality_scorer.py <file> or echo 'content' | python quality_scorer.py -")
