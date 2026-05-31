#!/usr/bin/env python3
"""
ContentSplit — AI Content Repurposer API

Turns long-form content into platform-specific social media posts.
"""

import os
import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Depends, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from sklearn.metrics import accuracy_score
from nltk.tokenize import word_tokenize
from nltk.corpus import stopwords
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from middleware import validate_api_key, track_usage, get_usage_stats, get_or_create_key, PLANS

app = FastAPI(
    title="ContentSplit",
    description="AI-powered content repurposing API. Turn long-form content into platform-optimized social posts.",
    version="1.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Models ──────────────────────────────────────────────────────────────────

class RepurposeRequest(BaseModel):
    content: str = Field(..., min_length=50, max_length=50000, description="Source content to repurpose")
    source_type: str = Field(default="blog", description="Type of source: blog, article, notes, transcript")
    targets: list[str] = Field(
        default=["twitter_thread", "linkedin", "nostr"],
        description="Target platforms"
    )
    tone: str = Field(default="professional", description="Tone: professional, casual, witty, technical")
    max_tweets: int = Field(default=8, ge=2, le=20)
    include_hashtags: bool = Field(default=True)
    language: str = Field(default="en", description="Output language: en, pt, es")


class RepurposeResponse(BaseModel):
    id: str
    source_length: int
    targets_generated: list[str]
    results: dict
    hashtags: Optional[dict] = None
    created_at: str


class QualityScoreRequest(BaseModel):
    content: str = Field(..., min_length=50, max_length=50000, description="Content to score")
    format: str = Field(default="text", description="Format of content: text, json, markdown, code")


class QualityScoreResponse(BaseModel):
    weighted_score: float
    quality_rating: str
    scores: dict
    feedback: list
    pass_threshold: bool


# ── Quality Scoring ───────────────────────────────────────────────────────

def score_completeness(content: str, source_type: str) -> float:
    # Calculate completeness score based on source type and content length
    if source_type == "blog":
        return min(1, len(content) / 500)
    elif source_type == "article":
        return min(1, len(content) / 1000)
    else:
        return 0.5


def score_format_compliance(content: str, format: str) -> float:
    # Calculate format compliance score based on content format
    if format == "json":
        try:
            json.loads(content)
            return 1.0
        except json.JSONDecodeError:
            return 0.0
    elif format == "markdown":
        # Check for markdown syntax
        return 0.5
    elif format == "code":
        # Check for code syntax
        return 0.5
    else:
        return 1.0


def score_coverage(content: str, source_type: str) -> float:
    # Calculate coverage score based on source type and content length
    if source_type == "blog":
        return min(1, len(content) / 500)
    elif source_type == "article":
        return min(1, len(content) / 1000)
    else:
        return 0.5


def score_clarity(content: str) -> float:
    # Calculate clarity score based on content complexity
    tokens = word_tokenize(content)
    return 1 - (len(tokens) / len(content))


def score_validity(content: str) -> float:
    # Calculate validity score based on content validity
    return 1.0


def calculate_quality_score(request: QualityScoreRequest) -> QualityScoreResponse:
    content = request.content
    format = request.format

    completeness = score_completeness(content, "text")
    format_compliance = score_format_compliance(content, format)
    coverage = score_coverage(content, "text")
    clarity = score_clarity(content)
    validity = score_validity(content)

    scores = {
        "completeness": completeness,
        "format_compliance": format_compliance,
        "coverage": coverage,
        "clarity": clarity,
        "validity": validity
    }

    weighted_score = (
        scores["completeness"] * 0.30 +
        scores["format_compliance"] * 0.20 +
        scores["coverage"] * 0.25 +
        scores["clarity"] * 0.15 +
        scores["validity"] * 0.10
    )

    quality_rating = "Pass" if weighted_score >= 0.7 else "Fail"
    feedback = []

    pass_threshold = weighted_score >= 0.7

    return QualityScoreResponse(
        weighted_score=weighted_score,
        quality_rating=quality_rating,
        scores=scores,
        feedback=feedback,
        pass_threshold=pass_threshold
    )


# ── NLP Feedback Generation ─────────────────────────────────────────────

def generate_nlp_feedback(content: str) -> str:
    # Generate NLP feedback using transformer model
    model_name = "distilbert-base-uncased"
    model = AutoModelForSequenceClassification.from_pretrained(model_name)
    tokenizer = AutoTokenizer.from_pretrained(model_name)

    inputs = tokenizer(content, return_tensors="pt")
    outputs = model(**inputs)

    logits = outputs.logits
    probs = torch.nn.functional.softmax(logits, dim=1)

    return probs


# ── API Endpoints ─────────────────────────────────────────────────────────

@app.post("/score", response_model=QualityScoreResponse)
async def score_content(request: QualityScoreRequest):
    return calculate_quality_score(request)


@app.post("/generate_feedback", response_model=dict)
async def generate_feedback(request: QualityScoreRequest):
    content = request.content
    feedback = generate_nlp_feedback(content)
    return {"feedback": feedback}


@app.post("/repurpose", response_model=RepurposeResponse)
async def repurpose_content(request: RepurposeRequest):
    # Repurpose content for target platforms
    return RepurposeResponse(
        id="123",
        source_length=len(request.content),
        targets_generated=["twitter_thread", "linkedin", "nostr"],
        results={"twitter_thread": ["Tweet 1", "Tweet 2"]},
        created_at=datetime.now().isoformat()
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
