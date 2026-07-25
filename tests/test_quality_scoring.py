import unittest
from contentsplit.quality_scoring import score_submission

class TestQualityScoring(unittest.TestCase):

    def setUp(self):
        self.rubric_json = {
            "required_keys": ["title", "body", "author"],
            "expected_keys": {"title": str, "body": str, "author": str},
            "keywords": ["python", "api", "fastapi"],
            "format": "json",
            "min_length": 100,
            "max_avg_sentence_length": 20,
            "jargon_terms": ["utilize", "leverage"],
        }
        self.rubric_md = {
            "format": "markdown",
            "min_headings": 2,
            "keywords": ["fastapi", "api", "python"],
            "max_avg_sentence_length": 20,
            "jargon_terms": ["utilize", "leverage"],
        }

    def test_complete_valid_json(self):
        submission = {
            "title": "FastAPI Guide",
            "body": "This is a guide to FastAPI. It is very useful.",
            "author": "Alice",
            "extra": "ignored"
        }
        result = score_submission(submission, self.rubric_json)
        self.assertGreaterEqual(result["weighted_score"], 0.7)
        self.assertIn("completeness", result["scores"])
        self.assertIn("format_compliance", result["scores"])
        self.assertIn("coverage", result["scores"])
        self.assertIn("clarity", result["scores"])
        self.assertIn("validity", result["scores"])
        self.assertTrue(result["pass_threshold"])

    def test_incomplete_json(self):
        submission = {
            "title": "FastAPI Guide",
            "body": "Short body."
        }
        result = score_submission(submission, self.rubric_json)
        self.assertLess(result["scores"]["completeness"], 1.0)
        self.assertFalse(result["pass_threshold"])

    def test_markdown_with_headings(self):
        submission = "# Title\n\n## Subtitle\n\nContent about FastAPI and API."
        result = score_submission(submission, self.rubric_md)
        self.assertGreaterEqual(result["scores"]["format_compliance"], 1.0)
        self.assertGreaterEqual(result["scores"]["validity"], 1.0)
        self.assertTrue(result["pass_threshold"])

    def test_markdown_without_headings(self):
        submission = "Just some text without markdown headings."
        result = score_submission(submission, self.rubric_md)
        self.assertLess(result["scores"]["format_compliance"], 1.0)
        self.assertLess(result["scores"]["validity"], 1.0)
        self.assertFalse(result["pass_threshold"])

    def test_clarity_penalty(self):
        submission = "This sentence is fine. However, this sentence is way too long and complicated, which might reduce clarity."
        result = score_submission(submission, self.rubric_md)
        self.assertLess(result["scores"]["clarity"], 1.0)

if __name__ == "__main__":
    unittest.main()
