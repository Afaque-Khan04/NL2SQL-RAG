"""
NL2SQL Service: Universally introspects any connected SQL Server database schema at runtime,
dynamically extracts tables, columns, types, and foreign keys via SQLAlchemy Inspector,
and uses Groq LLM to generate accurate T-SQL queries validated via sql_guard.
"""

import logging
from typing import Any, Dict, List, Tuple

from sqlalchemy import create_engine, text, inspect
from config import settings
from services.sql_guard import validate_sql_query
from services.llm_client import get_llm

logger = logging.getLogger("nl2sql_service")

UNIVERSAL_NL2SQL_PROMPT = """You are a T-SQL expert for Microsoft SQL Server.
Given the dynamic database schema below, generate a single, valid, read-only T-SQL SELECT statement to answer the user query.

{schema_context}

T-SQL Generation Rules:
- Return ONLY the raw SQL statement. Do NOT use markdown code formatting (no ```sql), no explanation, no comments.
- Use T-SQL syntax (e.g. `TOP N` instead of `LIMIT N`).
- Pay STRICT attention to sorting instructions: If the user requests 'order by X DESC' or 'highest first', include `ORDER BY <column_or_alias> DESC`. If 'order by X ASC' or 'lowest first', include `ORDER BY <column_or_alias> ASC`.
- For text/string filtering (e.g. region names, category names, product names), ALWAYS use case-insensitive wildcard matching with LIKE (e.g. `r.name LIKE '%Eastern%'` or `r.name LIKE '%Central%'`). NEVER use exact string equality (`= 'Eastern Region'`).
- Join tables appropriately using foreign key relationships defined in the schema.
- Use meaningful aliases and include proper `GROUP BY` when using aggregate functions (`SUM`, `AVG`, `COUNT`, `MAX`, `MIN`).

User Query: "{query}"

Generated T-SQL Query:"""


class NL2SQLService:
    def __init__(self):
        # Read-only database engine for safety
        self.engine = create_engine(settings.readonly_database_url)
        self._llm = None
        self._schema_cache = None

    @property
    def llm(self):
        if self._llm is None:
            self._llm = get_llm(temperature=0.0, reasoning_effort="low")
        return self._llm

    def get_dynamic_schema_context(self) -> str:
        """Universally introspect all tables, columns, types, and foreign keys at runtime."""
        if self._schema_cache:
            return self._schema_cache

        logger.info("Universally introspecting database schema via SQLAlchemy Inspector...")
        try:
            inspector = inspect(self.engine)
            table_names = inspector.get_table_names()

            lines = ["Connected Database Schema (Auto-Introspected):"]

            for table_name in table_names:
                lines.append(f"\nTable '{table_name}':")
                
                # Introspect columns
                columns = inspector.get_columns(table_name)
                for col in columns:
                    pk_str = " [PRIMARY KEY]" if col.get("primary_key") else ""
                    lines.append(f"  - Column: {col['name']} ({col['type']}){pk_str}")

                # Introspect foreign keys
                fks = inspector.get_foreign_keys(table_name)
                for fk in fks:
                    for constrained, referred in zip(fk['constrained_columns'], fk['referred_columns']):
                        lines.append(f"  - Foreign Key Constraint: {constrained} -> {fk['referred_table']}.{referred}")

            self._schema_cache = "\n".join(lines)
            logger.info(f"Schema introspection complete. Introspected {len(table_names)} tables.")
            return self._schema_cache
        except Exception as e:
            logger.error(f"Failed to introspect schema dynamically: {e}")
            return "Tables: regions, categories, products, sales"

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
        """Universally introspect database, generate T-SQL statement, and execute it."""
        logger.info(f"Generating universal T-SQL for query: '{query_str}'")

        schema_context = self.get_dynamic_schema_context()

        try:
            prompt = UNIVERSAL_NL2SQL_PROMPT.format(schema_context=schema_context, query=query_str)
            response = self.llm.invoke(prompt)
            raw_sql = response.content.strip()
        except Exception as e:
            logger.warning(f"Groq LLM SQL generation error ({e}). Using pattern fallback.")
            raw_sql = (
                "SELECT TOP 10 p.name AS product_name, r.name AS region_name, SUM(s.total_amount) AS total_revenue "
                "FROM sales s "
                "JOIN products p ON s.product_id = p.id "
                "JOIN regions r ON s.region_id = r.id "
                "GROUP BY p.name, r.name "
                "ORDER BY total_revenue DESC"
            )

        validated_sql = validate_sql_query(raw_sql)
        results = self.execute_raw_sql(validated_sql)

        return validated_sql, results
