import time
import unittest

from quality_scoring import score_submission


class QualityScoringTests(unittest.TestCase):
    def test_scores_json_submission_with_required_fields(self):
        result = score_submission(
            {
                "title": "Launch checklist",
                "summary": "A clear release checklist for a small SaaS launch.",
                "steps": ["validate metrics", "publish docs", "notify customers"],
            },
            {
                "required_fields": ["title", "summary", "steps"],
                "required_keywords": ["release", "customers"],
                "expected_format": "json",
                "min_words": 10,
            },
        )

        self.assertEqual(result["detected_format"], "json")
        self.assertGreaterEqual(result["weighted_score"], 0.85)
        self.assertEqual(result["quality_rating"], "excellent")
        self.assertTrue(result["pass_threshold"])
        self.assertEqual(set(result["scores"]), {"completeness", "format_compliance", "coverage", "clarity", "validity"})

    def test_penalizes_missing_keywords_and_wrong_format(self):
        result = score_submission(
            "Short plain answer without the requested terms.",
            {
                "required_fields": ["title", "summary"],
                "required_keywords": ["pricing", "onboarding", "retention"],
                "expected_format": "json",
                "min_words": 30,
            },
        )

        self.assertEqual(result["detected_format"], "text")
        self.assertLess(result["scores"]["coverage"], 1.0)
        self.assertLess(result["scores"]["format_compliance"], 0.5)
        self.assertFalse(result["pass_threshold"])
        self.assertTrue(any("Missing required coverage keywords" in item for item in result["feedback"]))

    def test_detects_markdown_and_rewards_structure(self):
        submission = """# Release Notes

- Added onboarding checklist
- Improved pricing page copy
- Clarified retention metrics

This release improves the activation path and makes the upgrade flow easier to understand.
"""
        result = score_submission(
            submission,
            {
                "required_keywords": ["onboarding", "pricing", "retention"],
                "expected_format": "markdown",
                "min_words": 20,
            },
        )

        self.assertEqual(result["detected_format"], "markdown")
        self.assertGreaterEqual(result["scores"]["clarity"], 0.8)
        self.assertTrue(result["pass_threshold"])

    def test_detects_code_and_validity(self):
        code = """def normalize_score(value):
    if value < 0:
        return 0
    if value > 1:
        return 1
    return value
"""
        result = score_submission(code, {"expected_format": "code", "required_keywords": ["return"], "min_words": 5})

        self.assertEqual(result["detected_format"], "code")
        self.assertGreaterEqual(result["scores"]["validity"], 0.9)
        self.assertTrue(result["pass_threshold"])

    def test_scores_100_submissions_under_10_seconds(self):
        submissions = [
            {
                "title": f"Scorecard {index}",
                "summary": "Structured output covering completeness, clarity, and validity.",
                "details": ["coverage", "format compliance", "feedback"],
            }
            for index in range(100)
        ]

        started = time.perf_counter()
        results = [
            score_submission(
                submission,
                {
                    "required_fields": ["title", "summary", "details"],
                    "required_keywords": ["coverage", "validity"],
                    "expected_format": "json",
                    "min_words": 12,
                },
            )
            for submission in submissions
        ]
        elapsed = time.perf_counter() - started

        self.assertEqual(len(results), 100)
        self.assertLess(elapsed, 10)


if __name__ == "__main__":
    unittest.main()
