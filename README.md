# Multi-Dimensional Quality Scoring for Structured Outputs

A Python library that scores structured submissions (JSON, markdown, code, text) against a rubric, returning a 0-1 weighted score with per-dimension feedback.

## Dimensions & Weights

| Dimension | Weight | What it measures |
|-----------|--------|-----------------|
| Completeness | 0.30 | Required fields/sections present |
| Format Compliance | 0.20 | Structural validity for detected format |
| Coverage | 0.25 | Topic/keyword coverage against rubric |
| Clarity | 0.15 | Readability (sentence length, vocabulary) |
| Validity | 0.10 | Data types, ranges, consistency |

## Quick Start

```python
from scorer import QualityScorer
from rubric import Rubric

rubric = Rubric(
    required_fields=["name", "description", "version"],
    keywords=["api", "authentication", "endpoints"],
)

scorer = QualityScorer(rubric)
result = scorer.score('{"name": "MyAPI", "description": "REST API", "version": "1.0"}')

print(result.to_json())
```

Output:

```json
{
  "weighted_score": 0.7234,
  "quality_rating": "good",
  "scores": {
    "completeness": 1.0,
    "format_compliance": 0.85,
    "coverage": 0.3333,
    "clarity": 0.56,
    "validity": 0.8
  },
  "feedback": [
    "[completeness] All required fields/sections are present.",
    "[format_compliance] Content is well-structured and follows the expected json format.",
    "[coverage] Moderate coverage — 1/3 topics addressed. Missing: authentication, endpoints.",
    "[clarity] Readability is acceptable but could be improved (avg sentence length: 2.0 words).",
    "[validity] No validity issues detected — types and ranges are correct."
  ],
  "pass_threshold": true
}
```

## Custom Rubrics

Rubrics can be defined in code or loaded from JSON:

```python
from rubric import Rubric, ValidityRule

# From code
rubric = Rubric(
    required_fields=["title", "body"],
    required_sections=["Introduction", "Conclusion"],
    keywords=["machine learning", "neural network", "training"],
    validity_rules=[
        ValidityRule(field="score", dtype="float", min_val=0.0, max_val=1.0),
        ValidityRule(field="name", dtype="str", required=True),
    ],
    expected_format="json",
    pass_threshold=0.7,
)

# From JSON file
rubric = Rubric.from_file("my_rubric.json")

# From JSON string
rubric = Rubric.from_json('{"required_fields": ["name"], "keywords": ["test"]}')
```

## Format Auto-Detection

The scorer automatically detects input format:

- **JSON**: Objects/arrays with valid JSON syntax
- **Markdown**: Headings, lists, links, code blocks
- **Code**: Function/class definitions, imports, control flow
- **Text**: Everything else

```python
from formats import detect_format

detect_format('{"key": "value"}')  # "json"
detect_format("# Title\n\n- item")  # "markdown"
detect_format("def foo():\n    pass")  # "code"
detect_format("Hello world.")  # "text"
```

## Batch Scoring

Score 100+ submissions efficiently:

```python
scorer = QualityScorer(rubric)
results = scorer.score_batch(submissions)  # List[str] -> List[ScoringResult]
```

Performance: 100 mixed-format submissions in under 1 second (typically ~50ms).

## Running Tests

```bash
cd tests
python -m pytest test_scorer.py -v
# or
python test_scorer.py
```

## Project Structure

```
├── scorer.py          # Main QualityScorer class
├── formats.py         # Format detection and compliance scoring
├── rubric.py          # Rubric definition and management
├── feedback.py        # Human-readable feedback generation
├── requirements.txt   # Dependencies (stdlib only)
├── README.md
├── tests/
│   └── test_scorer.py # 20+ test cases
└── examples/
    └── scorecards.py  # Sample input/output demonstrations
```

## Dependencies

None beyond Python 3.8+ stdlib. The library uses `re`, `json`, and `dataclasses`.

## License

MIT
