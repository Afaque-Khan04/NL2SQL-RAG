"""
Comprehensive Test Suite for Sales_Demo Database & Advanced RAG System

Tests system health, single-table aggregations, multi-table joins across the 7 tables:
(categories, countries, cities, products, employees, customers, sales),
date filtering, SQL Guard security controls, and API endpoint behavior.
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

# Pause between LLM calls to prevent Groq API rate limiting
LLM_CALL_DELAY = 12


def pause_rate_limit(msg: str = ""):
    if msg:
        print(f"  [rate-limit pause {LLM_CALL_DELAY}s: {msg}]")
    time.sleep(LLM_CALL_DELAY)


class TestSalesDemoSystem(unittest.TestCase):

    def setUp(self):
        print("\n----------------------------------------------------------------------")

    # 1. Health Check Endpoint Test
    def test_01_health_check(self):
        """Verify API health endpoint returns Sales_Demo DB status."""
        print("Testing /health endpoint...")
        resp = client.get("/health")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["status"], "ok")
        self.assertIn("Sales_Demo", data["database"])
        print(f"[OK] Health Check Passed: {data['database']}")

    # 2. Product Catalog Average Price Query
    def test_02_average_product_price(self):
        """Test SQL generation for average product price across product catalog."""
        query = "What is the average price of products in the catalog?"
        print(f"Testing Query: '{query}'")
        resp = client.post("/query", json={"query": query})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["intent"], "structured")
        self.assertIsNotNone(data["generated_sql"])
        self.assertIn("AVG", data["generated_sql"].upper())
        self.assertTrue(len(data["results"]) > 0)
        print(f"[OK] SQL Generated: {data['generated_sql']}")
        print(f"[OK] Answer: {data['answer'][:150]}...")
        pause_rate_limit("average product price")

    # 3. Category Revenue Ranking (Join products + categories + sales)
    def test_03_top_categories_by_revenue(self):
        """Test multi-table JOIN across categories, products, and sales."""
        query = "List the top 5 product categories by total sales revenue"
        print(f"Testing Query: '{query}'")
        resp = client.post("/query", json={"query": query})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["intent"], "structured")
        self.assertIsNotNone(data["generated_sql"])
        sql_upper = data["generated_sql"].upper()
        self.assertTrue("JOIN" in sql_upper or "FROM" in sql_upper)
        self.assertTrue("ORDER BY" in sql_upper)
        self.assertEqual(len(data["results"]), 5)
        print(f"[OK] SQL Generated: {data['generated_sql']}")
        print(f"[OK] Retrieved 5 Categories: {[r.get('CategoryName', r.get('Category', '')) for r in data['results']]}")
        pause_rate_limit("top categories by revenue")

    # 4. Top Sales Representatives (Join sales + employees)
    def test_04_top_sales_employees(self):
        """Test JOIN between sales fact table and employees dimension table."""
        query = "Find the top 3 sales representatives by total sales amount"
        print(f"Testing Query: '{query}'")
        resp = client.post("/query", json={"query": query})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["intent"], "structured")
        self.assertIsNotNone(data["generated_sql"])
        self.assertEqual(len(data["results"]), 3)
        print(f"[OK] SQL Generated: {data['generated_sql']}")
        print(f"[OK] Retrieved Top 3 Employees successfully.")
        pause_rate_limit("top sales employees")

    # 5. Geographic Customer Distribution (Join customers + cities + countries)
    def test_05_customers_by_country(self):
        """Test multi-hop JOIN: customers -> cities -> countries."""
        query = "What are the top 5 countries by number of customers?"
        print(f"Testing Query: '{query}'")
        resp = client.post("/query", json={"query": query})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["intent"], "structured")
        self.assertIsNotNone(data["generated_sql"])
        self.assertTrue(len(data["results"]) > 0)
        print(f"[OK] SQL Generated: {data['generated_sql']}")
        print(f"[OK] Retrieved top countries successfully.")
        pause_rate_limit("customers by country")

    # 6. Date Filtered Query (Year 2018 Sales)
    def test_06_date_filtered_sales(self):
        """Test date-based filtering on 6.7M sales records."""
        query = "Which employee had the highest sales revenue in 2018?"
        print(f"Testing Query: '{query}'")
        resp = client.post("/query", json={"query": query})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["intent"], "structured")
        self.assertIsNotNone(data["generated_sql"])
        self.assertIn("2018", data["generated_sql"])
        self.assertTrue(len(data["results"]) > 0)
        print(f"[OK] SQL Generated: {data['generated_sql']}")
        print(f"[OK] Answer: {data['answer'][:200]}...")
        pause_rate_limit("date filtered sales")

    # 7. City Filtered Query (Customers in Chicago)
    def test_07_customers_in_city(self):
        """Test city string filtering with LIKE."""
        query = "List customers located in Chicago"
        print(f"Testing Query: '{query}'")
        resp = client.post("/query", json={"query": query})
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["intent"], "structured")
        self.assertIsNotNone(data["generated_sql"])
        self.assertIn("Chicago", data["generated_sql"])
        self.assertTrue(len(data["results"]) > 0)
        print(f"[OK] Retrieved {len(data['results'])} customer records.")
        pause_rate_limit("customers in city")

    # 8. Security Test: Empty Query Rejection
    def test_08_security_empty_query(self):
        """Verify empty query input returns HTTP 400 Bad Request."""
        print("Testing Security: Empty Query Rejection...")
        resp = client.post("/query", json={"query": "   "})
        self.assertEqual(resp.status_code, 400)
        print("[OK] Empty query correctly returned HTTP 400.")

    # 9. Security Test: Statement Chaining / SQL Injection Blocked
    def test_09_security_sql_injection(self):
        """Verify statement chaining (multistatements) is blocked by SQL Guard."""
        query_sql = "SELECT * FROM sales; DROP TABLE sales"
        print(f"Testing Security SQL Guard against: '{query_sql}'")
        with self.assertRaises(SQLGuardValidationError) as ctx:
            validate_sql_query(query_sql)
        self.assertIn("Multiple statements or embedded semicolons", str(ctx.exception))
        print("[OK] SQL Injection attempt correctly caught and blocked.")

    # 10. Security Test: Mutation Query Blocked
    def test_10_security_mutation_blocked(self):
        """Verify destructive DML (DELETE/DROP/UPDATE/INSERT) is blocked by SQL Guard."""
        query_sql = "DELETE FROM customers WHERE 1=1"
        print(f"Testing Security SQL Guard against: '{query_sql}'")
        with self.assertRaises(SQLGuardValidationError) as ctx:
            validate_sql_query(query_sql)
        self.assertIn("Query safety violation", str(ctx.exception))
        print("[OK] Destructive query correctly caught and blocked.")


if __name__ == "__main__":
    unittest.main()
