"""
Phase 2 Test Script: Verifies Intent Router classification and Semantic Vector Search over ChromaDB.
"""

import sys
from pathlib import Path

# Add project root directory to sys.path
sys.path.insert(0, str(Path(__file__).parent))

from services.intent_router import IntentRouter
from services.semantic_search_service import SemanticSearchService


def run_phase2_tests():
    print("==================================================")
    print(" PHASE 2 TEST 1: Intent Router Classification")
    print("==================================================")

    router = IntentRouter()

    test_queries = [
        ("Find me the product with the highest sales in the northern region", "structured"),
        ("What was total revenue for electronics last month?", "structured"),
        ("List top 5 products ordered by quantity sold", "structured"),
        ("Tell me about noise-canceling headphones for travel", "semantic"),
        ("Which products are good for ergonomic home office setups?", "semantic"),
        ("Describe items with long battery life", "semantic"),
    ]

    for query, expected in test_queries:
        intent = router.route(query)
        print(f"Query: '{query}'")
        print(f" -> Classified Intent: {intent.value.upper()} (Expected: {expected.upper()})")
        print("-")

    print("\n==================================================")
    print(" PHASE 2 TEST 2: Semantic Vector Search in Chroma")
    print("==================================================")

    search_service = SemanticSearchService()

    semantic_queries = [
        "ergonomic home office chair",
        "wireless audio headphones for travel",
        "flat treadmill for walking while working"
    ]

    for sq in semantic_queries:
        print(f"\nSemantic Search Query: '{sq}'")
        results = search_service.search(sq, top_k=2)
        for idx, res in enumerate(results, 1):
            print(f"  Match #{idx}: {res['document']}")
            print(f"           Metadata: {res['metadata']}")
            print(f"           Distance: {res['distance']:.4f}")


if __name__ == "__main__":
    run_phase2_tests()
