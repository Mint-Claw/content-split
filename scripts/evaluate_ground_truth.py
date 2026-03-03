import json
import sys
from pathlib import Path

from quality_scorer import evaluate_ground_truth_submission_set


def main() -> int:
    if len(sys.argv) < 3:
        print(
            "usage: PYTHONPATH=. python3 scripts/evaluate_ground_truth.py <submissions.json> <ground_truth_scores.json> [tolerance]",
            file=sys.stderr,
        )
        return 2

    submissions_path = Path(sys.argv[1])
    ground_truth_path = Path(sys.argv[2])
    tolerance = float(sys.argv[3]) if len(sys.argv) > 3 else 0.05

    submissions = json.loads(submissions_path.read_text(encoding="utf-8"))
    ground_truth = json.loads(ground_truth_path.read_text(encoding="utf-8"))
    if not isinstance(submissions, list) or not isinstance(ground_truth, list):
        raise ValueError("both input files must be JSON arrays")

    result = evaluate_ground_truth_submission_set(submissions, ground_truth, tolerance=tolerance)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
