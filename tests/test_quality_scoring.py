import unittest
from contentsplit.quality_scoring import score_submission

class TestQualityScoring(unittest.TestCase):

    def setUp(self):
        self.rubric = {
            "required_keys": ["title", "summary", "content"],
            "format": "json",
            "required_topics": ["AI", "machine learning", "neural networks"],
        }

    def test_perfect_submission(self):
        submission = {
            "title": "AI advances",
            "summary": "Summary about AI",
            "content": "This article covers AI, machine learning, and neural networks in depth."
        }
        result = score_submission(submission, self.rubric)
        self.assertGreaterEqual(result["weighted_score"], 0.9)
        self.assertEqual(result["quality_rating"], "Excellent")
        self.assertTrue(result["pass_threshold"])
        self.assertEqual(len(result["feedback"]), 0)

    def test_missing_keys(self):
        submission = {
            "title": "AI advances",
            "content": "This article covers AI and neural networks."
        }
        result = score_submission(submission, self.rubric)
        self.assertLess(result["scores"]["completeness"], 1.0)
        self.assertIn("Missing required key: 'summary'.", result["feedback"])
        self.assertFalse(result["pass_threshold"])

    def test_format_non_json(self):
        submission = "Just a plain text string, not JSON."
        result = score_submission(submission, self.rubric)
        self.assertLess(result["scores"]["format_compliance"], 1.0)
        self.assertIn("Submission is not valid JSON.", result["feedback"])

    def test_coverage_partial(self):
        submission = {
            "title": "AI advances",
            "summary": "Summary about AI",
            "content": "This article covers AI and neural networks."
        }
        result = score_submission(submission, self.rubric)
        self.assertLess(result["scores"]["coverage"], 1.0)
        self.assertIn("Coverage score based on presence of required topics.", result["feedback"])

    def test_clarity_short_sentences(self):
        submission = "Short. Clear. Sentences."
        result = score_submission(submission, self.rubric)
        self.assertEqual(result["scores"]["clarity"], 1.0)

    def test_clarity_long_sentences(self):
        submission = "This is a very long sentence that might reduce clarity because it contains many words and is hard to follow."
        result = score_submission(submission, self.rubric)
        self.assertLess(result["scores"]["clarity"], 1.0)

    def test_validity_contradiction(self):
        submission = "This statement is false and incorrect."
        result = score_submission(submission, self.rubric)
        self.assertLess(result["scores"]["validity"], 1.0)
        self.assertIn("Found contradictory phrase", result["feedback"])

    def test_empty_submission(self):
        submission = ""
        result = score_submission(submission, self.rubric)
        self.assertEqual(result["scores"]["validity"], 0.0)
        self.assertIn("Submission is empty.", result["feedback"])

if __name__ == "__main__":
    unittest.main()
