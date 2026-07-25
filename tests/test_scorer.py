import unittest
from content_quality.scorer import score_submission

class TestQualityScorer(unittest.TestCase):

    def setUp(self):
        self.rubric = {
            "required_keys": ["title", "summary", "content"],
            "expected_format": "json",
            "required_topics": ["AI", "API", "content"],
            "max_length": 1000,
            "disallowed_terms": ["foo", "bar"],
            "valid_values": {
                "status": ["draft", "published", "archived"]
            }
        }

    def test_perfect_submission(self):
        submission = {
            "title": "AI Content API",
            "summary": "An API for content repurposing.",
            "content": "This API uses AI to repurpose content for multiple platforms.",
            "status": "published"
        }
        result = score_submission(submission, self.rubric)
        self.assertTrue(result["pass_threshold"])
        self.assertEqual(result["quality_rating"], "Excellent")
        self.assertAlmostEqual(result["weighted_score"], 1.0, places=2)

    def test_missing_keys(self):
        submission = {
            "title": "AI Content API",
            "content": "This API uses AI to repurpose content for multiple platforms.",
            "status": "published"
        }
        result = score_submission(submission, self.rubric)
        self.assertLess(result["scores"]["completeness"], 1.0)
        self.assertIn("Missing required keys", result["feedback"][0])

    def test_invalid_format(self):
        submission = "Just a plain string, not JSON"
        result = score_submission(submission, self.rubric)
        self.assertEqual(result["scores"]["format_compliance"], 0.0)
        self.assertIn("Invalid JSON format", result["feedback"][1])

    def test_missing_topics(self):
        submission = {
            "title": "AI Content API",
            "summary": "An API for content repurposing.",
            "content": "This API uses AI.",
            "status": "published"
        }
        result = score_submission(submission, self.rubric)
        self.assertLess(result["scores"]["coverage"], 1.0)
        self.assertIn("Missing coverage of topics", result["feedback"][2])

    def test_clarity_issues(self):
        submission = {
            "title": "AI Content API",
            "summary": "An API for content repurposing.",
            "content": "This API uses AI to repurpose content for multiple platforms. " + "foo " * 300,
            "status": "published"
        }
        result = score_submission(submission, self.rubric)
        self.assertLess(result["scores"]["clarity"], 1.0)
        self.assertIn("unclear or disallowed terms", result["feedback"][3])

    def test_invalid_values(self):
        submission = {
            "title": "AI Content API",
            "summary": "An API for content repurposing.",
            "content": "This API uses AI to repurpose content for multiple platforms.",
            "status": "invalid_status"
        }
        result = score_submission(submission, self.rubric)
        self.assertLess(result["scores"]["validity"], 1.0)
        self.assertIn("Invalid value for 'status'", result["feedback"][4])

if __name__ == "__main__":
    unittest.main()
