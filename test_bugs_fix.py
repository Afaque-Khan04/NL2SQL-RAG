"""
Unit test script verifying fixes for Issues 1, 2, 3, and 4.
"""

import unittest
from unittest.mock import MagicMock, patch
from services.sql_guard import validate_sql_query, SQLGuardValidationError
from services.nl2sql_service import NL2SQLService


class TestBugFixes(unittest.TestCase):

    # -------------------------------------------------------------
    # Issue 2: Validate embedded semicolons / statement chaining
    # -------------------------------------------------------------
    def test_embedded_semicolons_rejected(self):
        chained_sql = "SELECT id FROM users; SELECT secret FROM admin"
        with self.assertRaises(SQLGuardValidationError) as ctx:
            validate_sql_query(chained_sql)
        self.assertIn("Multiple statements or embedded semicolons", str(ctx.exception))

    def test_markdown_fenced_with_embedded_semicolon_rejected(self):
        fenced_sql = "```sql\nSELECT id FROM users; SELECT secret FROM admin;\n```"
        with self.assertRaises(SQLGuardValidationError) as ctx:
            validate_sql_query(fenced_sql)
        self.assertIn("Multiple statements or embedded semicolons", str(ctx.exception))

    def test_valid_trailing_semicolon_allowed(self):
        valid_sql = "SELECT id, name FROM users;"
        cleaned = validate_sql_query(valid_sql)
        self.assertEqual(cleaned, "SELECT id, name FROM users")

    def test_markdown_fenced_valid_query_allowed(self):
        fenced_sql = "```sql\nSELECT id, name FROM users;\n```"
        cleaned = validate_sql_query(fenced_sql)
        self.assertEqual(cleaned, "SELECT id, name FROM users")

    # -------------------------------------------------------------
    # Issue 3: Bare TABLE and DATABASE keywords false-positive fix
    # -------------------------------------------------------------
    def test_bare_table_and_database_in_filters_allowed(self):
        # Query with 'Dining Table' string value
        table_filter_sql = "SELECT product_name FROM products WHERE category = 'Dining Table'"
        cleaned = validate_sql_query(table_filter_sql)
        self.assertEqual(cleaned, table_filter_sql)

        # Query referencing database_name concept or column alias
        db_alias_sql = "SELECT db_id AS database_id, name FROM databases_meta"
        cleaned_db = validate_sql_query(db_alias_sql)
        self.assertEqual(cleaned_db, db_alias_sql)

    def test_destructive_keywords_still_blocked(self):
        destructive_queries = [
            "DROP TABLE users",
            "TRUNCATE TABLE logs",
            "DELETE FROM orders WHERE 1=1",
            "ALTER TABLE users ADD COLUMN role text",
            "INSERT INTO admin (username) VALUES ('hacker')"
        ]
        for q in destructive_queries:
            with self.assertRaises(SQLGuardValidationError):
                validate_sql_query(q)

    # -------------------------------------------------------------
    # Issue 4: NL2SQL service raises exception on LLM error (no fake fallback)
    # -------------------------------------------------------------
    @patch.object(NL2SQLService, 'get_dynamic_schema_context', return_value="Schema dummy")
    def test_nl2sql_raises_on_llm_failure(self, mock_schema):
        nl2sql = NL2SQLService()
        mock_llm = MagicMock()
        mock_llm.invoke.side_effect = Exception("Groq API Timeout")
        nl2sql._llm = mock_llm

        with self.assertRaises(RuntimeError) as ctx:
            nl2sql.generate_and_execute("What are top products?")
        
        self.assertIn("Failed to generate T-SQL query via LLM", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
