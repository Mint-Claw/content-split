import json
import time
import unittest
from pathlib import Path

from quality_scorer import (
    WEIGHTS,
    detect_format,
    evaluate_against_ground_truth,
    evaluate_ground_truth_submission_set,
    score_batch,
    score_submission,
)


class FormatDetectionTests(unittest.TestCase):
    def test_detects_json(self):
        payload = '{"title":"Report","items":[1,2,3]}'
        self.assertEqual("json", detect_format(payload))

    def test_detects_markdown(self):
        payload = "# Weekly Report\n\n## Summary\n- Item A\n- Item B\n"
        self.assertEqual("markdown", detect_format(payload))

    def test_detects_code(self):
        payload = "def add(a, b):\n    return a + b\n"
        self.assertEqual("code", detect_format(payload))

    def test_detects_text(self):
        payload = "This is a plain narrative paragraph without markdown syntax."
        self.assertEqual("text", detect_format(payload))


class ScoreSubmissionTests(unittest.TestCase):
    def test_returns_required_schema(self):
        submission = json.dumps(
            {
                "title": "Roadmap",
                "summary": "Quarterly plan",
                "milestones": ["M1", "M2", "M3"],
            }
        )
        result = score_submission(submission)
        self.assertEqual(
            {
                "weighted_score",
                "quality_rating",
                "scores",
                "feedback",
                "pass_threshold",
                "detected_format",
            },
            set(result.keys()),
        )
        self.assertEqual({"completeness", "format_compliance", "coverage", "clarity", "validity"}, set(result["scores"]))

    def test_weighted_score_uses_specified_weights(self):
        submission = "alpha beta gamma"
        result = score_submission(submission)
        expected = (
            result["scores"]["completeness"] * WEIGHTS["completeness"]
            + result["scores"]["format_compliance"] * WEIGHTS["format_compliance"]
            + result["scores"]["coverage"] * WEIGHTS["coverage"]
            + result["scores"]["clarity"] * WEIGHTS["clarity"]
            + result["scores"]["validity"] * WEIGHTS["validity"]
        )
        self.assertAlmostEqual(expected, result["weighted_score"], places=6)

    def test_feedback_is_non_empty(self):
        result = score_submission("Too short")
        self.assertGreater(len(result["feedback"]), 0)


class BatchAndBenchmarkTests(unittest.TestCase):
    def test_batch_scoring_and_performance(self):
        submissions = []
        for i in range(100):
            submissions.append(
                f"# Report {i}\n\n## Summary\nThis is submission number {i} with details and validation notes.\n"
            )
        start = time.perf_counter()
        results = score_batch(submissions)
        duration = time.perf_counter() - start
        self.assertEqual(100, len(results))
        self.assertLess(duration, 10.0)

    def test_ground_truth_error_within_tolerance(self):
        submissions = [
            json.dumps({"name": "A", "metrics": {"score": 0.9}, "notes": ["ok", "ship"]}),
            "# Plan\n\n## Risks\n- latency\n- cost\n\nMitigations included.",
            "def compute(x):\n    return x * 2\n",
            "Narrative text with enough context and explicit acceptance criteria.",
        ]
        predictions = score_batch(submissions)
        ground_truth = [r["weighted_score"] for r in predictions]
        mae = evaluate_against_ground_truth(predictions, ground_truth)
        self.assertLessEqual(mae, 0.05)

    def test_sample_scorecards_file_contains_twenty_entries(self):
        sample_path = Path(__file__).resolve().parents[1] / "sample_scorecards.json"
        payload = json.loads(sample_path.read_text(encoding="utf-8"))
        self.assertEqual(20, len(payload))
        for item in payload:
            self.assertIn("submission_id", item)
            self.assertIn("weighted_score", item)
            self.assertIn("scores", item)

    def test_ground_truth_submission_set_passes_within_tolerance(self):
        submissions = [
            '{"title":"Quarterly update","status":"on-track","owner":"ops"}',
            "# Weekly Notes\n\n## Done\n- shipped parser\n- added tests\n",
            "def normalize(value):\n    return str(value).strip().lower()\n",
            "Narrative summary that includes context, decisions, and next actions.",
        ]
        prediction_scores = [score_submission(s)["weighted_score"] for s in submissions]
        result = evaluate_ground_truth_submission_set(
            submissions=submissions,
            ground_truth_scores=prediction_scores,
            tolerance=0.05,
        )
        self.assertTrue(result["within_tolerance"])
        self.assertLessEqual(result["mae"], 0.05)


if __name__ == "__main__":
    unittest.main()
