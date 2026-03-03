import json
from pathlib import Path

from quality_scorer import score_batch


def _sample_submissions() -> list[str]:
    return [
        '{"title":"Q1 Roadmap","owner":"platform","milestones":["api hardening","load tests","rollout"]}',
        '{"ticket":"INC-41","severity":"high","summary":"API timeouts on /reporting","actions":["restart","cache flush"]}',
        "# Weekly Update\n\n## Wins\n- Reduced error rate\n- Improved latency\n\n## Risks\n- Capacity gap next sprint",
        "# Deployment Plan\n\n1. Build image\n2. Run smoke tests\n3. Roll out in phases\n",
        "def normalize_records(rows):\n    cleaned = []\n    for row in rows:\n        cleaned.append(row.strip())\n    return cleaned\n",
        "function score(input) {\n  const words = input.split(/\\s+/);\n  return words.length;\n}\n",
        "Release summary: backend changes are complete. Monitoring dashboards are updated. Rollout starts tomorrow.",
        "This proposal describes the migration strategy, rollback safeguards, and validation checkpoints for API v2.",
        '{"name":"audit","checks":{"auth":true,"rate_limit":true,"logging":true},"notes":"all green"}',
        "## Incident Review\n\nRoot cause was missing timeout configuration.\n\n### Follow-ups\n- add test coverage\n- enforce lint rule\n",
        "class Pipeline:\n    def run(self):\n        return {'status': 'ok'}\n",
        "const config = { retries: 3, timeoutMs: 2000, enabled: true };",
        "Plain text memo with acceptance criteria, measured outputs, and delivery constraints for the current sprint.",
        "# Data Contract\n\nFields:\n- source\n- timestamp\n- value\n- unit\n",
        '{"service":"search","sla":{"p95_ms":320,"error_budget":"99.9"},"status":"stable"}',
        "if (response.status !== 200) {\n  throw new Error('request failed');\n}\nreturn response.json();\n",
        "Narrative note: we validated schema compatibility, migration scripts, and rollback posture before release.",
        "### QA Checklist\n- Unit tests pass\n- Integration tests pass\n- Manual smoke complete\n",
        '{"env":"prod","region":"us-east-1","checks":["db","cache","queue"],"healthy":true}',
        "The document is concise, structured, and explicit about metrics, assumptions, and risk controls.",
    ]


def main() -> None:
    submissions = _sample_submissions()
    scored = score_batch(submissions)
    output = []
    for idx, result in enumerate(scored, start=1):
        output.append(
            {
                "submission_id": f"sample-{idx:02d}",
                "weighted_score": result["weighted_score"],
                "quality_rating": result["quality_rating"],
                "scores": result["scores"],
                "pass_threshold": result["pass_threshold"],
                "detected_format": result["detected_format"],
            }
        )

    output_path = Path(__file__).resolve().parents[1] / "sample_scorecards.json"
    output_path.write_text(json.dumps(output, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
