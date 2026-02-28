import time
import json
import unittest
from scoring import score_submission, detect_format

# --- BENCHMARK DATA ---
sample_json = json.dumps({"key1": "value1", "key2": ["a", "b", "c"], "nested": {"a": 1, "b": 2}})
sample_markdown = "# Title\\n\\nHere is some **bold text**.\\n\\n- item 1\\n- item 2"
sample_code = "def add(a, b):\\n    return a + b"
sample_text = "This is a plain text submission with a few standard sentences. It should be parsed as plain text and evaluated accordingly."
benchmark_submissions = [sample_json, sample_markdown, sample_code, sample_text] * 26  # 104 submissions

class TestQualityScoring(unittest.TestCase):
    def setUp(self):
        # 20 diverse test cases
        self.samples = [
            # JSON Cases (1-5)
            '{"user_id": 123, "name": "Alice", "active": true, "roles": ["admin", "editor"]}',
            '{"status": "error", "message": "unauthorized"}',  # short JSON
            json.dumps({"data": [{"id": i} for i in range(50)]}), # large JSON
            '{"broken": "json", missing_quotes}', # Invalid JSON string
            json.dumps({"key": "value" * 50}), # Repetitive JSON
            
            # Markdown Cases (6-10)
            '# Great Post\\n\\nThis is a **bold** statement and a [link](http://example.com).',
            '## Section 1\\n- item A\\n- item B\\n\\n## Section 2\\n- item C',
            '# Short',
            '# Guide\\n\\nHere is some code:\\n```python\\nprint("hello")\\n```',
            '# Repetitive\\n\\nRepetitive text repetitive text repetitive text repetitive text repetitive text.',
            
            # Code Cases (11-15)
            'def calculate_score(data):\\n    return sum(data.values())',
            'class User:\\n    def __init__(self, name):\\n        self.name = name',
            'import os\\n\\nprint(os.environ)\\n',
            'function greet(name) {\\n    console.log("Hello, " + name);\\n}',
            '// simple comment code\\nlet x = 10;\\nif (x > 5) {\\n    return true;\\n}',
            
            # Text Cases (16-20)
            'The quick brown fox jumps over the lazy dog. This is a very standard sentence that contains unique words.',
            'A very short sentence.',
            'This text is extremely repetitive. ' * 20,
            'This paragraph explains the intricate details of quality scoring. It examines metrics like completeness, format compliance, clarity, coverage, and validity.',
            'Line 1\\n\\nLine 2\\n\\nLine 3\\n\\nLine 4\\n\\nLine 5\\n\\nLine 6'
        ]
        
    def test_format_detection(self):
        self.assertEqual(detect_format('{"a": 1}'), "json")
        self.assertEqual(detect_format('# Hello\\nworld'), "markdown")
        self.assertEqual(detect_format('def foo():\\n  pass\\n'), "code")
        self.assertEqual(detect_format('Hello world'), "text")
        
    def test_all_samples(self):
        for i, sample in enumerate(self.samples):
            res = score_submission(sample)
            
            # Check structure
            self.assertIn("weighted_score", res)
            self.assertIn("quality_rating", res)
            self.assertIn("scores", res)
            self.assertIn("feedback", res)
            self.assertIn("pass_threshold", res)
            
            # Check score bounds
            for dim, score in res['scores'].items():
                self.assertGreaterEqual(score, 0.0)
                self.assertLessEqual(score, 1.0)
                
            self.assertGreaterEqual(res['weighted_score'], 0.0)
            self.assertLessEqual(res['weighted_score'], 1.0)
            
            # NLP feedback should have correctly formatted lines
            self.assertTrue(any(":" in fb for fb in res['feedback']))
            
    def test_weights_sum_to_one(self):
        from scoring import WEIGHTS
        self.assertAlmostEqual(sum(WEIGHTS.values()), 1.0, places=4)
        
    def test_pass_threshold_logic(self):
        res_good = score_submission(self.samples[2]) # large JSON should pass
        res_bad = score_submission(self.samples[7]) # "# Short" should fail
        
        # Exact value depends on heuristics, but logic should align with weight >= 0.70
        self.assertEqual(res_bad['pass_threshold'], res_bad['weighted_score'] >= 0.70)
        self.assertEqual(res_good['pass_threshold'], res_good['weighted_score'] >= 0.70)


def run_performance_benchmark():
    """
    Runs the 100+ submissions < 10s benchmark required by the bounty.
    """
    print("\\n" + "="*50)
    print(f"Running performance benchmark on {len(benchmark_submissions)} submissions...")
    print("="*50)
    
    start_time = time.time()
    
    results = []
    for sub in benchmark_submissions:
        res = score_submission(sub)
        results.append(res)
        
    duration = time.time() - start_time
    print(f"\\nProcessed {len(results)} submissions in {duration:.4f} seconds.")
    
    if duration < 10.0:
        print("✅ Performance requirement met (<10s).")
    else:
        print("❌ Performance requirement failed.")
        
    print("\\nExample Output format (First JSON submission):")
    print(json.dumps(results[0], indent=2))
    print("\\nDone.\\n")

if __name__ == "__main__":
    # 1. Run Benchmark
    run_performance_benchmark()
    
    # 2. Run Unittests
    print("Running Unittests...")
    unittest.main()
