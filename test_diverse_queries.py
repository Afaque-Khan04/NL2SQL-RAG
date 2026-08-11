"""
Comprehensive Test Runner for Diverse Queries across Structured, Semantic, Edge-Case, and Security Categories.

Rate-limit aware: Adds delays between LLM-calling tests to stay within
Groq free-tier 8,000 TPM (tokens per minute) window.
"""

import sys
import time
import unittest
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).parent))

# pyrefly: ignore [missing-import]
from fastapi.testclient import TestClient
from main import app
from services.sql_guard import validate_sql_query, SQLGuardValidationError

client = TestClient(app)

# Delay in seconds between LLM-calling tests to respect Groq rate limits (8000 TPM)
RATE_LIMIT_DELAY = 12


def rate_limit_pause(label: str = ""):
    """Sleep between LLM-calling tests to avoid Groq 429 rate-limit errors."""
    print(f"  [rate-limit pause {RATE_LIMIT_DELAY}s]{' - ' + label if label else ''}")
    time.sleep(RATE_LIMIT_DELAY)


class TestDiverseQueries(unittest.TestCase):

    def setUp(self):
        print("\n--------------------------------------------------")

    # -------------------------------------------------------------
    # 1. Structured Data Queries (NL2SQL Path)
    # -------------------------------------------------------------
    def test_01_structured_regional_highest_sales(self):
        """Test structured query for top sales by region."""
        query = "Find me the product with the highest sales in the northern region"
        print(f"Executing: '{query}'")
        resp = client.post("/query", json={"query": query})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["intent"], "structured")
        self.assertIsNotNone(data["generated_sql"])
        self.assertTrue("TOP" in data["generated_sql"].upper() or "ORDER BY" in data["generated_sql"].upper())
        self.assertTrue(len(data["answer"]) > 0)
        print(f"Passed! SQL: {data['generated_sql'][:60]}...")
        rate_limit_pause("after structured regional query")

    def test_02_structured_category_total_revenue(self):
        """Test structured query for total revenue by category."""
        query = "What was total revenue for electronics?"
        print(f"Executing: '{query}'")
        resp = client.post("/query", json={"query": query})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["intent"], "structured")
        self.assertIn("SUM", data["generated_sql"].upper())
        self.assertTrue(len(data["results"]) > 0)
        print(f"Passed! Revenue Result: {data['results']}")
        rate_limit_pause("after electronics revenue query")

    def test_03_structured_top_categories_quantity(self):
        """Test structured query for top categories by quantity sold."""
        query = "List top 3 categories by total quantity sold"
        print(f"Executing: '{query}'")
        resp = client.post("/query", json={"query": query})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["intent"], "structured")
        self.assertIn("GROUP BY", data["generated_sql"].upper())
        print(f"Passed! Categories: {len(data['results'])} retrieved")
        rate_limit_pause("after top categories query")

    def test_04_structured_transaction_count(self):
        """Test structured query for counting transactions in a region."""
        query = "How many sales transactions were recorded in the Western region?"
        print(f"Executing: '{query}'")
        resp = client.post("/query", json={"query": query})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["intent"], "structured")
        print(f"Passed! Results: {data['results']}")
        rate_limit_pause("after transaction count query")

    def test_05_structured_average_price(self):
        """Test structured query for average product price."""
        query = "What is the average price of products in Category 1?"
        print(f"Executing: '{query}'")
        resp = client.post("/query", json={"query": query})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["intent"], "structured")
        self.assertIn("AVG", data["generated_sql"].upper())
        print(f"Passed! AVG query generated successfully.")
        rate_limit_pause("after average price query")

    # -------------------------------------------------------------
    # 2. Semantic Data Queries (Vector Store Path)
    # -------------------------------------------------------------
    def test_06_semantic_travel_headphones(self):
        """Test qualitative semantic search for travel headphones."""
        query = "Tell me about noise-canceling headphones for travel"
        print(f"Executing: '{query}'")
        resp = client.post("/query", json={"query": query})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["intent"], "semantic")
        self.assertIsNone(data["generated_sql"])
        self.assertTrue(len(data["results"]) > 0)
        self.assertIn("document", data["results"][0])
        print(f"Passed! Top document distance: {data['results'][0]['distance']:.4f}")
        rate_limit_pause("after semantic headphones query")

    def test_07_semantic_ergonomic_office(self):
        """Test qualitative semantic search for ergonomic home office setups."""
        query = "Which products are good for ergonomic home office setups?"
        print(f"Executing: '{query}'")
        resp = client.post("/query", json={"query": query})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["intent"], "semantic")
        self.assertTrue(len(data["results"]) > 0)
        print(f"Passed! Semantic results count: {len(data['results'])}")
        rate_limit_pause("after semantic ergonomic query")

    def test_08_semantic_portable_audio(self):
        """Test qualitative semantic search for portable sound or long battery life."""
        query = "Describe items with long battery life or portable sound"
        print(f"Executing: '{query}'")
        resp = client.post("/query", json={"query": query})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["intent"], "semantic")
        self.assertTrue(len(data["results"]) > 0)
        print(f"Passed! Answer length: {len(data['answer'])} chars")
        rate_limit_pause("after semantic portable audio query")

    # -------------------------------------------------------------
    # 3. Edge Case & False Positive Keyword Queries
    # -------------------------------------------------------------
    def test_09_edge_case_dining_table_keyword(self):
        """Test query containing string value 'Dining Table' does not trigger false positive."""
        query = "Show products matching description Dining Table"
        print(f"Executing: '{query}'")
        resp = client.post("/query", json={"query": query})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        print("Passed! 'Dining Table' query processed without SQL Guard false positive.")
        # No rate limit pause needed before security tests (they don't call LLM)

    # -------------------------------------------------------------
    # 4. Security & Safety Constraint Validation
    # These tests call validate_sql_query() directly — no LLM calls,
    # so no rate-limit delay is needed.
    # -------------------------------------------------------------
    def test_10_security_empty_query_rejected(self):
        """Test empty query string returns 400 Bad Request."""
        print("Testing empty query rejection...")
        resp = client.post("/query", json={"query": "   "})
        self.assertEqual(resp.status_code, 400)
        print("Passed! Empty query correctly returned HTTP 400.")

    def test_11_security_statement_chaining_blocked(self):
        """Test SQL injection via statement chaining is caught by SQLGuard."""
        query = "SELECT * FROM sales; DROP TABLE sales"
        print(f"Testing statement chaining rejection: '{query}'")
        with self.assertRaises(SQLGuardValidationError) as ctx:
            validate_sql_query(query)
        self.assertIn("Multiple statements or embedded semicolons", str(ctx.exception))
        print("Passed! Statement chaining attempt correctly blocked by SQLGuard.")

    def test_12_security_mutation_blocked(self):
        """Test destructive mutation SQL is caught by SQLGuard."""
        query = "DELETE FROM sales WHERE 1=1"
        print(f"Testing mutation rejection: '{query}'")
        with self.assertRaises(SQLGuardValidationError) as ctx:
            validate_sql_query(query)
        self.assertIn("Query safety violation", str(ctx.exception))
        print("Passed! Destructive mutation query correctly blocked by SQLGuard.")


if __name__ == "__main__":
    unittest.main()
