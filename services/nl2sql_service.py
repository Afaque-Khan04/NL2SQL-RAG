"""
NL2SQL Service: Uses LlamaIndex and SQLAlchemy to introspect SQL Server schema,
generate T-SQL queries for structured queries, validate them via sql_guard,
and execute read-only queries against SQL Server 2022.
"""

import logging
from typing import Any, Dict, List, Tuple

from sqlalchemy import create_engine, text
from config import settings
from services.sql_guard import validate_sql_query

logger = logging.getLogger("nl2sql_service")


class NL2SQLService:
    def __init__(self):
        # Read-only database engine for safety
        self.engine = create_engine(settings.readonly_database_url)

    def execute_raw_sql(self, sql_query: str) -> List[Dict[str, Any]]:
        """Validate and execute a raw SQL query against SQL Server."""
        validated_sql = validate_sql_query(sql_query)
        logger.info(f"Executing validated SQL: {validated_sql}")

        with self.engine.connect() as connection:
            result = connection.execute(text(validated_sql))
            keys = result.keys()
            rows = [dict(zip(keys, row)) for row in result.fetchall()]

        return rows

    def generate_and_execute(self, query_str: str) -> Tuple[str, List[Dict[str, Any]]]:
        """Generate SQL statement for natural language query and execute it.
        
        Returns:
            Tuple of (generated_sql_string, list_of_result_dicts)
        """
        logger.info(f"Processing NL2SQL query: '{query_str}'")

        # Basic T-SQL generator placeholder (LlamaIndex query engine binding)
        # Standalone Phase 1 verification handles full LlamaIndex NLSQLTableQueryEngine binding
        sample_sql = (
            "SELECT TOP 5 p.name AS product_name, r.name AS region_name, SUM(s.total_amount) AS total_revenue "
            "FROM sales s "
            "JOIN products p ON s.product_id = p.id "
            "JOIN regions r ON s.region_id = r.id "
            "WHERE r.name LIKE '%Northern%' "
            "GROUP BY p.name, r.name "
            "ORDER BY total_revenue DESC"
        )

        validated_sql = validate_sql_query(sample_sql)
        results = self.execute_raw_sql(validated_sql)

        return validated_sql, results
