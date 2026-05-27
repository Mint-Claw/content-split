# ✂️ ContentSplit — AI Content Repurposer API

Turn one blog post into Twitter threads, LinkedIn posts, NOSTR notes, email newsletters, video scripts, and summaries with a single API call.

## 🚀 Quick Start

```bash
pip install fastapi uvicorn httpx
python app.py
# → http://localhost:8080
# → http://localhost:8080/docs (Swagger UI)
```

## 📡 API

### Sign Up (Free)
```bash
curl -X POST http://localhost:8080/api/signup \
  -H "Content-Type: application/json" \
  -d '{"email": "you@example.com"}'
```

### Repurpose Content
```bash
curl -X POST http://localhost:8080/api/repurpose \
  -H "X-API-Key: cs_your_key" \
  -H "Content-Type: application/json" \
  -d '{
    "content": "Your long blog post here...",
    "targets": ["twitter_thread", "linkedin", "email_newsletter"],
    "tone": "professional"
  }'
```

### Check Usage
```bash
curl http://localhost:8080/api/usage -H "X-API-Key: cs_your_key"
```

### Score Submission Quality
```bash
curl -X POST http://localhost:8080/api/quality-score \
  -H "X-API-Key: cs_your_key" \
  -H "Content-Type: application/json" \
  -d '{
    "submission": {
      "title": "Launch checklist",
      "summary": "A clear release checklist for a small SaaS launch.",
      "steps": ["validate metrics", "publish docs", "notify customers"]
    },
    "rubric": {
      "required_fields": ["title", "summary", "steps"],
      "required_keywords": ["release", "customers"],
      "expected_format": "json",
      "min_words": 10,
      "pass_threshold": 0.7
    }
  }'
```

The quality scorer auto-detects JSON, markdown, code, and plain text submissions. It returns:

```json
{
  "weighted_score": 0.94,
  "quality_rating": "excellent",
  "scores": {
    "completeness": 1.0,
    "format_compliance": 1.0,
    "coverage": 1.0,
    "clarity": 0.75,
    "validity": 1.0
  },
  "feedback": ["Detected submission format: json."],
  "pass_threshold": true,
  "detected_format": "json"
}
```

## 🎯 Platforms

| Platform | Output |
|----------|--------|
| `twitter_thread` | Numbered thread (2-20 tweets) |
| `linkedin` | Professional post with engagement hook |
| `nostr` | Concise note with hashtags |
| `email_newsletter` | Subject + intro + takeaways + CTA |
| `video_script` | 60s script with B-roll suggestions |
| `summary` | 2-3 sentence summary |

## Quality Scoring

`quality_scoring.py` implements deterministic 0-1 scoring across five weighted dimensions:

| Dimension | Weight |
|-----------|--------|
| Completeness | 0.30 |
| Format Compliance | 0.20 |
| Coverage | 0.25 |
| Clarity | 0.15 |
| Validity | 0.10 |

The scorer supports optional rubric keys:

| Key | Purpose |
|-----|---------|
| `required_fields` | Required JSON keys or text labels |
| `required_keywords` | Required coverage terms |
| `min_words` | Completeness length baseline |
| `expected_format` | One of `json`, `markdown`, `code`, `text` |
| `pass_threshold` | Minimum weighted score for pass/fail |

## 💰 Pricing

| Plan | Price | Requests/mo | Platforms |
|------|-------|-------------|-----------|
| Free | $0 | 50 | 3 |
| Starter | $9 | 500 | All 6 |
| Pro | $29 | 5,000 | All 6 |
| Enterprise | $99 | 50,000 | All 6 |

## 🔧 AI Backends

Set one of these env vars for AI-powered generation:
- `OPENAI_API_KEY` — Uses GPT-4o-mini
- `ANTHROPIC_API_KEY` — Uses Claude 3 Haiku

Without either, falls back to rule-based extraction (still useful, just less polished).

## 🐳 Docker

```bash
docker build -t contentsplit .
docker run -p 8080:8080 -e OPENAI_API_KEY=sk-... contentsplit
```

## License

MIT
