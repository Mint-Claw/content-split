#!/usr/bin/env python3
"""
Multi-Dimensional Quality Scoring for Structured Outputs
Scores JSON, markdown, code, and text against 5 dimensions.
"""

import json
import re
from typing import Dict, List, Any, Tuple
from dataclasses import dataclass, asdict


@dataclass
class QualityScore:
    """Quality scoring result"""
    weighted_score: float
    quality_rating: str
    scores: Dict[str, float]
    feedback: List[str]
    pass_threshold: bool


class QualityScorer:
    """
    Multi-dimensional quality scorer for structured outputs.
    
    Dimensions:
    - Completeness (0.30): Required fields/sections present
    - Format Compliance (0.20): Valid syntax, proper structure
    - Coverage (0.25): Depth and breadth of content
    - Clarity (0.15): Readability, organization
    - Validity (0.10): Logical consistency, no contradictions
    """
    
    WEIGHTS = {
        'completeness': 0.30,
        'format': 0.20,
        'coverage': 0.25,
        'clarity': 0.15,
        'validity': 0.10
    }
    
    PASS_THRESHOLD = 0.70
    
    def __init__(self):
        self.format_type = None
    
    def detect_format(self, content: str) -> str:
        """Auto-detect content format"""
        content = content.strip()
        
        # JSON detection
        if content.startswith(('{', '[')):
            try:
                json.loads(content)
                return 'json'
            except:
                pass
        
        # Code detection (common patterns)
        code_patterns = [
            r'^\s*(def|class|function|const|let|var|import|from)\s+',
            r'^\s*(public|private|protected)\s+',
            r'[{};]\s*$',
            r'^\s*#include\s+',
        ]
        if any(re.search(p, content, re.MULTILINE) for p in code_patterns):
            return 'code'
        
        # Markdown detection
        md_patterns = [
            r'^#{1,6}\s+',  # Headers
            r'^\*\*.*\*\*',  # Bold
            r'^\*\s+',  # Lists
            r'^\d+\.\s+',  # Numbered lists
            r'\[.*\]\(.*\)',  # Links
            r'^```',  # Code blocks
        ]
        if any(re.search(p, content, re.MULTILINE) for p in md_patterns):
            return 'markdown'
        
        return 'text'
    
    def score_completeness(self, content: str, format_type: str) -> Tuple[float, List[str]]:
        """Score completeness based on expected structure"""
        feedback = []
        score = 0.0
        
        if format_type == 'json':
            try:
                data = json.loads(content)
                # Check for common required fields
                if isinstance(data, dict):
                    has_keys = len(data.keys()) > 0
                    score += 0.5 if has_keys else 0.0
                    if not has_keys:
                        feedback.append("JSON object is empty")
                    
                    # Check for nested structure
                    has_nested = any(isinstance(v, (dict, list)) for v in data.values())
                    score += 0.3 if has_nested else 0.0
                    
                    # Check for reasonable key count
                    key_count = len(data.keys())
                    if key_count >= 3:
                        score += 0.2
                    elif key_count < 2:
                        feedback.append("JSON has too few keys")
                elif isinstance(data, list):
                    score += 0.5 if len(data) > 0 else 0.0
                    if len(data) == 0:
                        feedback.append("JSON array is empty")
                    score += 0.3 if len(data) >= 3 else 0.0
                    score += 0.2 if all(isinstance(item, dict) for item in data) else 0.0
            except:
                score = 0.0
                feedback.append("Invalid JSON structure")
        
        elif format_type == 'markdown':
            has_header = bool(re.search(r'^#{1,6}\s+', content, re.MULTILINE))
            has_content = len(content.strip()) > 100
            has_structure = bool(re.search(r'^\*\s+|^\d+\.\s+', content, re.MULTILINE))
            
            score += 0.4 if has_header else 0.0
            score += 0.3 if has_content else 0.0
            score += 0.3 if has_structure else 0.0
            
            if not has_header:
                feedback.append("Missing markdown headers")
            if not has_structure:
                feedback.append("Missing lists or structure")
        
        elif format_type == 'code':
            has_functions = bool(re.search(r'(def|function|const|let|class)\s+\w+', content))
            has_comments = bool(re.search(r'(#|//|/\*|\"\"\"|\'\'\')', content))
            has_structure = len(content.split('\n')) > 5
            
            score += 0.4 if has_functions else 0.0
            score += 0.3 if has_comments else 0.0
            score += 0.3 if has_structure else 0.0
            
            if not has_functions:
                feedback.append("No functions or classes found")
            if not has_comments:
                feedback.append("Missing code comments")
        
        else:  # text
            word_count = len(content.split())
            has_paragraphs = len(content.split('\n\n')) > 1
            has_punctuation = bool(re.search(r'[.!?]', content))
            
            score += 0.4 if word_count >= 50 else 0.2 if word_count >= 20 else 0.0
            score += 0.3 if has_paragraphs else 0.0
            score += 0.3 if has_punctuation else 0.0
            
            if word_count < 20:
                feedback.append("Content too short")
            if not has_paragraphs:
                feedback.append("Missing paragraph structure")
        
        return min(score, 1.0), feedback
    
    def score_format(self, content: str, format_type: str) -> Tuple[float, List[str]]:
        """Score format compliance"""
        feedback = []
        score = 0.0
        
        if format_type == 'json':
            try:
                json.loads(content)
                score = 1.0
            except json.JSONDecodeError as e:
                score = 0.0
                feedback.append(f"JSON syntax error: {str(e)}")
        
        elif format_type == 'markdown':
            # Check for proper markdown syntax
            valid_headers = not bool(re.search(r'^#{7,}', content, re.MULTILINE))
            no_broken_links = not bool(re.search(r'\[.*\]\(\s*\)', content))
            proper_lists = not bool(re.search(r'^\*\s*$', content, re.MULTILINE))
            
            score += 0.4 if valid_headers else 0.0
            score += 0.3 if no_broken_links else 0.0
            score += 0.3 if proper_lists else 0.0
            
            if not valid_headers:
                feedback.append("Invalid header levels")
            if not no_broken_links:
                feedback.append("Broken markdown links")
        
        elif format_type == 'code':
            # Basic syntax checks
            balanced_braces = content.count('{') == content.count('}')
            balanced_parens = content.count('(') == content.count(')')
            balanced_brackets = content.count('[') == content.count(']')
            
            score += 0.33 if balanced_braces else 0.0
            score += 0.33 if balanced_parens else 0.0
            score += 0.34 if balanced_brackets else 0.0
            
            if not balanced_braces:
                feedback.append("Unbalanced braces")
            if not balanced_parens:
                feedback.append("Unbalanced parentheses")
        
        else:  # text
            # Check for basic text quality
            has_proper_spacing = not bool(re.search(r'\s{3,}', content))
            has_proper_caps = bool(re.search(r'^[A-Z]', content, re.MULTILINE))
            no_excessive_newlines = not bool(re.search(r'\n{4,}', content))
            
            score += 0.33 if has_proper_spacing else 0.0
            score += 0.33 if has_proper_caps else 0.0
            score += 0.34 if no_excessive_newlines else 0.0
            
            if not has_proper_spacing:
                feedback.append("Excessive spacing")
        
        return min(score, 1.0), feedback
    
    def score_coverage(self, content: str, format_type: str) -> Tuple[float, List[str]]:
        """Score content coverage and depth"""
        feedback = []
        score = 0.0
        
        content_length = len(content)
        word_count = len(content.split())
        line_count = len(content.split('\n'))
        
        if format_type == 'json':
            try:
                data = json.loads(content)
                depth = self._get_json_depth(data)
                key_count = self._count_json_keys(data)
                
                score += 0.4 if depth >= 2 else 0.2 if depth >= 1 else 0.0
                score += 0.3 if key_count >= 5 else 0.15 if key_count >= 3 else 0.0
                score += 0.3 if content_length >= 200 else 0.15 if content_length >= 100 else 0.0
                
                if depth < 2:
                    feedback.append("JSON structure lacks depth")
                if key_count < 3:
                    feedback.append("Too few JSON keys")
            except:
                score = 0.0
                feedback.append("Cannot parse JSON for coverage analysis")
        
        elif format_type == 'markdown':
            section_count = len(re.findall(r'^#{1,6}\s+', content, re.MULTILINE))
            list_items = len(re.findall(r'^\*\s+|^\d+\.\s+', content, re.MULTILINE))
            
            score += 0.4 if section_count >= 3 else 0.2 if section_count >= 1 else 0.0
            score += 0.3 if list_items >= 5 else 0.15 if list_items >= 2 else 0.0
            score += 0.3 if word_count >= 200 else 0.15 if word_count >= 100 else 0.0
            
            if section_count < 2:
                feedback.append("Too few sections")
            if word_count < 100:
                feedback.append("Content too brief")
        
        elif format_type == 'code':
            function_count = len(re.findall(r'(def|function|const|class)\s+\w+', content))
            comment_lines = len(re.findall(r'^\s*(#|//)', content, re.MULTILINE))
            
            score += 0.4 if function_count >= 3 else 0.2 if function_count >= 1 else 0.0
            score += 0.3 if comment_lines >= 5 else 0.15 if comment_lines >= 2 else 0.0
            score += 0.3 if line_count >= 50 else 0.15 if line_count >= 20 else 0.0
            
            if function_count < 2:
                feedback.append("Too few functions/classes")
            if comment_lines < 3:
                feedback.append("Insufficient documentation")
        
        else:  # text
            paragraph_count = len(content.split('\n\n'))
            sentence_count = len(re.findall(r'[.!?]+', content))
            
            score += 0.4 if paragraph_count >= 3 else 0.2 if paragraph_count >= 2 else 0.0
            score += 0.3 if sentence_count >= 10 else 0.15 if sentence_count >= 5 else 0.0
            score += 0.3 if word_count >= 200 else 0.15 if word_count >= 100 else 0.0
            
            if paragraph_count < 2:
                feedback.append("Needs more paragraphs")
            if word_count < 100:
                feedback.append("Content too short for adequate coverage")
        
        return min(score, 1.0), feedback
    
    def score_clarity(self, content: str, format_type: str) -> Tuple[float, List[str]]:
        """Score readability and organization"""
        feedback = []
        score = 0.0
        
        # Common clarity metrics
        avg_line_length = sum(len(line) for line in content.split('\n')) / max(len(content.split('\n')), 1)
        has_whitespace = bool(re.search(r'\n\s*\n', content))
        
        if format_type == 'json':
            try:
                data = json.loads(content)
                # Check if JSON is formatted (has newlines and indentation)
                is_formatted = '\n' in content and '  ' in content
                has_descriptive_keys = self._has_descriptive_keys(data)
                
                score += 0.5 if is_formatted else 0.0
                score += 0.5 if has_descriptive_keys else 0.0
                
                if not is_formatted:
                    feedback.append("JSON not formatted for readability")
                if not has_descriptive_keys:
                    feedback.append("Use more descriptive key names")
            except:
                score = 0.0
        
        elif format_type == 'markdown':
            proper_hierarchy = self._check_header_hierarchy(content)
            reasonable_line_length = avg_line_length < 120
            
            score += 0.5 if proper_hierarchy else 0.0
            score += 0.3 if reasonable_line_length else 0.0
            score += 0.2 if has_whitespace else 0.0
            
            if not proper_hierarchy:
                feedback.append("Header hierarchy not logical")
            if not reasonable_line_length:
                feedback.append("Lines too long")
        
        elif format_type == 'code':
            has_indentation = bool(re.search(r'^\s{2,}', content, re.MULTILINE))
            reasonable_line_length = avg_line_length < 100
            has_blank_lines = bool(re.search(r'\n\s*\n', content))
            
            score += 0.4 if has_indentation else 0.0
            score += 0.3 if reasonable_line_length else 0.0
            score += 0.3 if has_blank_lines else 0.0
            
            if not has_indentation:
                feedback.append("Code lacks proper indentation")
            if not reasonable_line_length:
                feedback.append("Code lines too long")
        
        else:  # text
            avg_sentence_length = len(content.split()) / max(len(re.findall(r'[.!?]+', content)), 1)
            reasonable_sentences = 10 <= avg_sentence_length <= 25
            has_paragraphs = len(content.split('\n\n')) > 1
            
            score += 0.4 if reasonable_sentences else 0.0
            score += 0.3 if has_paragraphs else 0.0
            score += 0.3 if avg_line_length < 100 else 0.0
            
            if not reasonable_sentences:
                feedback.append("Sentence length not optimal")
            if not has_paragraphs:
                feedback.append("Needs paragraph breaks")
        
        return min(score, 1.0), feedback
    
    def score_validity(self, content: str, format_type: str) -> Tuple[float, List[str]]:
        """Score logical consistency"""
        feedback = []
        score = 0.8  # Start high, deduct for issues
        
        # Check for common validity issues
        has_placeholder = bool(re.search(r'(TODO|FIXME|XXX|placeholder|lorem ipsum)', content, re.IGNORECASE))
        has_empty_sections = bool(re.search(r':\s*$|:\s*\n\s*\n', content, re.MULTILINE))
        
        if has_placeholder:
            score -= 0.3
            feedback.append("Contains placeholder text")
        
        if has_empty_sections:
            score -= 0.2
            feedback.append("Has empty sections")
        
        if format_type == 'json':
            try:
                data = json.loads(content)
                # Check for null/empty values
                has_nulls = self._has_null_values(data)
                if has_nulls:
                    score -= 0.3
                    feedback.append("Contains null or empty values")
            except:
                score = 0.0
                feedback.append("Invalid JSON")
        
        elif format_type == 'code':
            # Check for syntax issues
            has_syntax_markers = bool(re.search(r'(SyntaxError|undefined|null pointer)', content, re.IGNORECASE))
            if has_syntax_markers:
                score -= 0.4
                feedback.append("Contains error markers")
        
        return max(min(score, 1.0), 0.0), feedback
    
    def score(self, content: str) -> QualityScore:
        """
        Score content across all dimensions.
        
        Args:
            content: The content to score
            
        Returns:
            QualityScore object with weighted score, rating, dimension scores, and feedback
        """
        if not content or not content.strip():
            return QualityScore(
                weighted_score=0.0,
                quality_rating='F',
                scores={k: 0.0 for k in self.WEIGHTS.keys()},
                feedback=['Content is empty'],
                pass_threshold=False
            )
        
        # Detect format
        format_type = self.detect_format(content)
        
        # Score each dimension
        completeness_score, completeness_feedback = self.score_completeness(content, format_type)
        format_score, format_feedback = self.score_format(content, format_type)
        coverage_score, coverage_feedback = self.score_coverage(content, format_type)
        clarity_score, clarity_feedback = self.score_clarity(content, format_type)
        validity_score, validity_feedback = self.score_validity(content, format_type)
        
        # Calculate weighted score
        scores = {
            'completeness': completeness_score,
            'format': format_score,
            'coverage': coverage_score,
            'clarity': clarity_score,
            'validity': validity_score
        }
        
        weighted_score = sum(scores[dim] * self.WEIGHTS[dim] for dim in self.WEIGHTS)
        
        # Combine feedback
        all_feedback = (
            completeness_feedback + format_feedback + coverage_feedback +
            clarity_feedback + validity_feedback
        )
        
        # Add format detection info
        all_feedback.insert(0, f"Detected format: {format_type}")
        
        # Determine quality rating
        if weighted_score >= 0.90:
            rating = 'A+'
        elif weighted_score >= 0.85:
            rating = 'A'
        elif weighted_score >= 0.80:
            rating = 'B+'
        elif weighted_score >= 0.75:
            rating = 'B'
        elif weighted_score >= 0.70:
            rating = 'C+'
        elif weighted_score >= 0.65:
            rating = 'C'
        elif weighted_score >= 0.60:
            rating = 'D'
        else:
            rating = 'F'
        
        return QualityScore(
            weighted_score=round(weighted_score, 3),
            quality_rating=rating,
            scores={k: round(v, 3) for k, v in scores.items()},
            feedback=all_feedback,
            pass_threshold=weighted_score >= self.PASS_THRESHOLD
        )
    
    # Helper methods
    def _get_json_depth(self, obj, current_depth=0):
        """Calculate JSON nesting depth"""
        if isinstance(obj, dict):
            if not obj:
                return current_depth
            return max(self._get_json_depth(v, current_depth + 1) for v in obj.values())
        elif isinstance(obj, list):
            if not obj:
                return current_depth
            return max(self._get_json_depth(item, current_depth + 1) for item in obj)
        return current_depth
    
    def _count_json_keys(self, obj):
        """Count total keys in JSON"""
        if isinstance(obj, dict):
            count = len(obj.keys())
            for v in obj.values():
                count += self._count_json_keys(v)
            return count
        elif isinstance(obj, list):
            return sum(self._count_json_keys(item) for item in obj)
        return 0
    
    def _has_descriptive_keys(self, obj):
        """Check if JSON has descriptive key names"""
        if isinstance(obj, dict):
            # Check for single-letter or very short keys
            short_keys = [k for k in obj.keys() if len(str(k)) <= 2]
            if len(short_keys) > len(obj.keys()) * 0.5:
                return False
            return all(self._has_descriptive_keys(v) for v in obj.values())
        elif isinstance(obj, list):
            return all(self._has_descriptive_keys(item) for item in obj)
        return True
    
    def _has_null_values(self, obj):
        """Check for null/empty values in JSON"""
        if isinstance(obj, dict):
            for v in obj.values():
                if v is None or v == "" or v == []:
                    return True
                if self._has_null_values(v):
                    return True
        elif isinstance(obj, list):
            for item in obj:
                if item is None or item == "" or item == []:
                    return True
                if self._has_null_values(item):
                    return True
        return False
    
    def _check_header_hierarchy(self, content):
        """Check if markdown headers follow logical hierarchy"""
        headers = re.findall(r'^(#{1,6})\s+', content, re.MULTILINE)
        if not headers:
            return True
        
        levels = [len(h) for h in headers]
        # Check if first header is reasonable (not starting with ####)
        if levels[0] > 2:
            return False
        
        # Check for reasonable progression (no jumping from # to ####)
        for i in range(1, len(levels)):
            if levels[i] - levels[i-1] > 2:
                return False
        
        return True


def score_submission(content: str) -> dict:
    """
    Convenience function to score a submission and return as dict.
    
    Args:
        content: The content to score
        
    Returns:
        Dictionary with scoring results
    """
    scorer = QualityScorer()
    result = scorer.score(content)
    return asdict(result)


if __name__ == '__main__':
    # Example usage
    test_json = '''
    {
        "name": "John Doe",
        "age": 30,
        "email": "john@example.com",
        "address": {
            "street": "123 Main St",
            "city": "Springfield"
        }
    }
    '''
    
    scorer = QualityScorer()
    result = scorer.score(test_json)
    print(json.dumps(asdict(result), indent=2))
