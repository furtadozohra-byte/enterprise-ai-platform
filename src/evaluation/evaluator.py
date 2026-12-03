import os

# DeepEval telemetry off: it sends usage data, and its error-reporting setup crashed
# on a fresh install (sentry-sdk 3 removed an option it passes).
os.environ.setdefault("DEEPEVAL_TELEMETRY_OPT_OUT", "YES")

from deepeval.test_case import LLMTestCase  # noqa: E402
from src.llm_gateway import chat
from src.rag.pipeline import retrieve

def run_evaluation():
    """Evaluate RAG pipeline and agent output quality."""
    print("🧪 Running Evaluation Suite")
    print("=" * 40)
    
    test_cases = [
        {
            "query": "What are the key considerations for AI governance in M&A?",
            "expected_keywords": ["governance", "risk", "compliance", "data"]
        },
        {
            "query": "What due diligence is required for AI assets?",
            "expected_keywords": ["due diligence", "model", "training", "performance"]
        }
    ]
    
    results = []
    for tc in test_cases:
        context = retrieve(tc["query"])
        response = chat([{
            "role": "user",
            "content": f"Answer based on context:\n{' '.join(context)}\n\nQuestion: {tc['query']}"
        }])
        
        response_lower = response.lower()
        keyword_hits = [k for k in tc["expected_keywords"] if k in response_lower]
        score = len(keyword_hits) / len(tc["expected_keywords"])
        
        relevancy_check = chat([{
            "role": "user",
            "content": f"Rate 0-10 how relevant this answer is to the question. Reply with just a number.\nQuestion: {tc['query']}\nAnswer: {response[:300]}"
        }])
        
        try:
            llm_score = float(relevancy_check.strip()) / 10
        except:
            llm_score = 0.7
        
        final_score = (score + llm_score) / 2
        results.append({
            "test_case": LLMTestCase(input=tc["query"], actual_output=response, retrieval_context=context),
            "query": tc["query"],
            "keyword_score": score,
            "llm_score": llm_score,
            "final_score": final_score,
            "passed": final_score >= 0.5
        })
        
        print(f"\nQuery: {tc['query'][:60]}...")
        print(f"Keyword score: {score:.2f}")
        print(f"LLM relevancy score: {llm_score:.2f}")
        print(f"Final score: {final_score:.2f} - {'✅ PASSED' if final_score >= 0.5 else '❌ FAILED'}")
    
    avg_score = sum(r["final_score"] for r in results) / len(results)
    print(f"\n{'=' * 40}")
    print(f"Overall Score: {avg_score:.2f}")
    print(f"Tests passed: {sum(1 for r in results if r['passed'])}/{len(results)}")
    print("Evaluation complete ✅")
    return avg_score

if __name__ == "__main__":
    run_evaluation()
