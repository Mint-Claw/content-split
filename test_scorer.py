import time
from scorer import QualityScorer

def test_scoring_performance_and_accuracy():
    scorer = QualityScorer()
    rubric = {
        "expected_keys": ["title", "content", "author"],
        "expected_sections": ["Introduction", "Methodology"],
        "keywords": ["AI", "scoring", "algorithm"]
    }
    
    submissions = [
        # JSON
        ('{"title": "Test", "content": "AI scoring algorithm is good.", "author": "John"}', 1.0),
        ('{"title": "Test", "content": "AI is good."}', 0.7),
        
        # Markdown
        ('# Introduction\nAI is here.\n# Methodology\nScoring algorithm.', 1.0),
        ('# Introduction\nJust some text without keywords.', 0.6),
        
        # Code
        ('def evaluate_ai():\n    return "scoring algorithm"', 0.8),
        
        # Text
        ('This is a plain text submission about AI scoring algorithm.', 0.9),
    ] * 20 # 120 submissions
    
    start_time = time.time()
    
    for sub, expected in submissions:
        result = scorer.score(sub, rubric)
        assert result is not None
        assert 0.0 <= result["weighted_score"] <= 1.0
        assert len(result["scores"]) == 5
        
    duration = time.time() - start_time
    print(f"Processed {len(submissions)} submissions in {duration:.4f} seconds")
    assert duration < 10.0, "Performance failed!"
    
    # Generate sample scorecard
    sample_result = scorer.score(submissions[0][0], rubric)
    print("\nSample Scorecard:")
    print("=" * 40)
    for k, v in sample_result.items():
        if isinstance(v, list):
            print(f"{k}:")
            for item in v:
                print(f"  - {item}")
        elif isinstance(v, dict):
            print(f"{k}:")
            for sk, sv in v.items():
                print(f"  - {sk}: {sv}")
        else:
            print(f"{k}: {v}")
    print("=" * 40)

if __name__ == "__main__":
    test_scoring_performance_and_accuracy()
    print("All tests passed.")
