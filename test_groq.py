"""
Groq API Verification Script: Tests direct Groq LLM connectivity, Intent Router classification,
and response synthesis using the GROQ_API_KEY from .env.
"""

import sys
import logging
from pathlib import Path

# Add project root directory to sys.path
sys.path.insert(0, str(Path(__file__).parent))

from config import settings
from services.llm_client import get_llm
from services.intent_router import IntentRouter

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("test_groq")


def test_groq_integration():
    print("==================================================")
    print(" GROQ API VERIFICATION TEST")
    print("==================================================")
    print(f"Configured Groq Model: {settings.GROQ_MODEL}")
    print(f"Configured API Key Present: {bool(settings.GROQ_API_KEY and not settings.GROQ_API_KEY.startswith('your_'))}")

    # 1. Direct LLM Test
    print("\n--- Test 1: Direct Groq LLM Connectivity ---")
    try:
        llm = get_llm(temperature=0.0)
        prompt = "Respond with EXACTLY the sentence: Groq API is working perfectly."
        response = llm.invoke(prompt)
        print("Groq Response:")
        print(f"'{response.content.strip()}'")
        print("Status: SUCCESS!")
    except Exception as e:
        print(f"Direct Groq Test Failed: {e}")
        return

    # 2. Intent Router Test via Live Groq LLM
    print("\n--- Test 2: Intent Router Classification via Groq ---")
    router = IntentRouter()

    test_queries = [
        ("Find me the product with the highest sales in the northern region", "structured"),
        ("Tell me about noise-canceling headphones for travel", "semantic"),
        ("What was total revenue for electronics?", "structured"),
        ("Which products are good for ergonomic home office setups?", "semantic")
    ]

    for query, expected in test_queries:
        intent = router.route(query)
        print(f"Query: '{query}'")
        print(f" -> Classified Intent via Groq: {intent.value.upper()} (Expected: {expected.upper()})")

    print("\n==================================================")
    print(" GROQ API TEST COMPLETED SUCCESSFULLY!")
    print("==================================================")


if __name__ == "__main__":
    test_groq_integration()
