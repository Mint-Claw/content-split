"""Rubric definition and management for quality scoring.

A rubric defines what dimensions to score, their weights, required fields/sections,
expected keywords for coverage, and validity constraints.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


# Default dimension weights
DEFAULT_WEIGHTS: Dict[str, float] = {
    "completeness": 0.30,
    "format_compliance": 0.20,
    "coverage": 0.25,
    "clarity": 0.15,
    "validity": 0.10,
}

# Quality rating thresholds
RATING_THRESHOLDS = {
    "excellent": 0.85,
    "good": 0.70,
    "fair": 0.50,
    "poor": 0.0,
}

PASS_THRESHOLD = 0.60


@dataclass
class ValidityRule:
    """A single validity constraint for a field."""

    field: str
    dtype: Optional[str] = None  # "str", "int", "float", "bool", "list", "dict"
    min_val: Optional[float] = None
    max_val: Optional[float] = None
    pattern: Optional[str] = None  # regex pattern
    required: bool = False

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "ValidityRule":
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


@dataclass
class Rubric:
    """Defines scoring criteria for a submission.

    Attributes:
        weights: Dimension name -> weight (must sum to ~1.0).
        required_fields: Fields/sections the submission must contain.
        required_sections: Markdown heading sections expected.
        keywords: Topic keywords for coverage scoring.
        validity_rules: Per-field validity constraints.
        expected_format: If set, the expected format ("json", "markdown", "code", "text").
        min_length: Minimum acceptable content length in characters.
        max_length: Maximum acceptable content length (0 = unlimited).
        pass_threshold: Score at or above this is a pass.
    """

    weights: Dict[str, float] = field(default_factory=lambda: dict(DEFAULT_WEIGHTS))
    required_fields: List[str] = field(default_factory=list)
    required_sections: List[str] = field(default_factory=list)
    keywords: List[str] = field(default_factory=list)
    validity_rules: List[ValidityRule] = field(default_factory=list)
    expected_format: Optional[str] = None
    min_length: int = 0
    max_length: int = 0
    pass_threshold: float = PASS_THRESHOLD

    def __post_init__(self) -> None:
        # Normalise weights so they sum to 1.0
        total = sum(self.weights.values())
        if total > 0 and abs(total - 1.0) > 1e-6:
            self.weights = {k: v / total for k, v in self.weights.items()}

    # ------------------------------------------------------------------
    # Serialisation helpers
    # ------------------------------------------------------------------

    def to_dict(self) -> Dict[str, Any]:
        return {
            "weights": self.weights,
            "required_fields": self.required_fields,
            "required_sections": self.required_sections,
            "keywords": self.keywords,
            "validity_rules": [
                {k: v for k, v in r.__dict__.items() if v is not None}
                for r in self.validity_rules
            ],
            "expected_format": self.expected_format,
            "min_length": self.min_length,
            "max_length": self.max_length,
            "pass_threshold": self.pass_threshold,
        }

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Rubric":
        rules = [ValidityRule.from_dict(r) for r in d.get("validity_rules", [])]
        return cls(
            weights=d.get("weights", dict(DEFAULT_WEIGHTS)),
            required_fields=d.get("required_fields", []),
            required_sections=d.get("required_sections", []),
            keywords=d.get("keywords", []),
            validity_rules=rules,
            expected_format=d.get("expected_format"),
            min_length=d.get("min_length", 0),
            max_length=d.get("max_length", 0),
            pass_threshold=d.get("pass_threshold", PASS_THRESHOLD),
        )

    @classmethod
    def from_json(cls, json_str: str) -> "Rubric":
        return cls.from_dict(json.loads(json_str))

    @classmethod
    def from_file(cls, path: str) -> "Rubric":
        with open(path, "r", encoding="utf-8") as f:
            return cls.from_dict(json.load(f))


def get_quality_rating(score: float) -> str:
    """Map a 0-1 score to a quality rating string."""
    for rating, threshold in RATING_THRESHOLDS.items():
        if score >= threshold:
            return rating
    return "poor"
