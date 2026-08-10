"""
End-to-End Pipeline Verification: Tests process_query pipeline integration using
FastAPI service layer, live Groq LLM routing, SQL Server / Chroma retrieval, and Groq synthesis.
"""

import sys
import asyncio
from pathlib import Path

# Add project root directory to sys.path
sys.path.insert(0, str(Path(__file__).parent))
sys.stdout.reconfigure(encoding='utf-8')

from api_models import QueryRequest
from main import process_query


async def test_full_pipeline():
    print("==================================================")
    print(" END-TO-END RAG PIPELINE VERIFICATION")
    print("==================================================")

    # 1. Structured Query Test
    req_structured = QueryRequest(query="Find me the product with the highest sales in the northern region")
    print(f"\nProcessing Structured Query: '{req_structured.query}'")
    resp1 = await process_query(req_structured)

    print("--- Response Details ---")
    print(f"Intent Classified: {resp1.intent.value.upper()}")
    print(f"Generated SQL:\n{resp1.generated_sql}")
    print(f"Retrieved Records Count: {len(resp1.results)}")
    print(f"Synthesized Answer:\n{resp1.answer}")
    print(f"Pipeline Execution Time: {resp1.execution_time_ms} ms")

    # 2. Semantic Query Test
    req_semantic = QueryRequest(query="Tell me about noise-canceling headphones for travel")
    print(f"\nProcessing Semantic Query: '{req_semantic.query}'")
    resp2 = await process_query(req_semantic)

    print("--- Response Details ---")
    print(f"Intent Classified: {resp2.intent.value.upper()}")
    print(f"Retrieved Records Count: {len(resp2.results)}")
    print(f"Synthesized Answer:\n{resp2.answer}")
    print(f"Pipeline Execution Time: {resp2.execution_time_ms} ms")

    print("\n==================================================")
    print(" PIPELINE TEST COMPLETED SUCCESSFULLY!")
    print("==================================================")


if __name__ == "__main__":
    asyncio.run(test_full_pipeline())
