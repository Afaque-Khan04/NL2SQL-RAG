"""
NL2SQL Service: Universally introspects any connected SQL Server database schema at runtime,
dynamically extracts tables, columns, types, and foreign keys via SQLAlchemy Inspector,
and uses Groq LLM to generate accurate T-SQL queries validated via sql_guard.
"""

import logging
from typing import Any, Dict, List, Tuple

# pyrefly: ignore [missing-import]
from sqlalchemy import create_engine, text, inspect
from config import settings
from services.sql_guard import validate_sql_query
from services.llm_client import get_llm

logger = logging.getLogger("nl2sql_service")

# Schemas to introspect — restrict to business-relevant schemas only
ALLOWED_SCHEMAS = ("Sales", "Purchasing", "Production")

UNIVERSAL_NL2SQL_PROMPT = """You are a T-SQL expert for Microsoft SQL Server.
Given the dynamic database schema below, generate a single, valid, read-only T-SQL SELECT statement to answer the user query.

{schema_context}

T-SQL Generation Rules:
- Return ONLY the raw SQL statement. Do NOT use markdown code formatting (no ```sql), no explanation, no comments.
- Use T-SQL syntax (e.g. `TOP N` instead of `LIMIT N`).
- IMPORTANT: This database uses SCHEMA-QUALIFIED table names (e.g. `Sales.SalesOrderHeader`, `Production.Product`, `Purchasing.PurchaseOrderHeader`). ALWAYS use the full schema.table name in FROM and JOIN clauses.
- Pay STRICT attention to sorting instructions: If the user requests 'order by X DESC' or 'highest first', include `ORDER BY <column_or_alias> DESC`. If 'order by X ASC' or 'lowest first', include `ORDER BY <column_or_alias> ASC`.
- For text/string filtering (e.g. region names, category names, product names), ALWAYS use case-insensitive wildcard matching with LIKE (e.g. `Name LIKE '%Mountain%'`). NEVER use exact string equality.
- Join tables appropriately using foreign key relationships defined in the schema.
- Use meaningful aliases and include proper `GROUP BY` when using aggregate functions (`SUM`, `AVG`, `COUNT`, `MAX`, `MIN`). Include all non-aggregated SELECT columns in the `GROUP BY` clause.
- For high-cardinality group queries (e.g. grouping by SalesOrderID, ProductID, CustomerID) where the user does not specify a count limit, default to `TOP 100` (or `TOP 500`) with an `ORDER BY` clause to return top meaningful results instead of millions of unranked rows.
- When querying sales data, the key tables are: `Sales.SalesOrderHeader` (order-level info: OrderDate, TotalDue, CustomerID, SalesPersonID) and `Sales.SalesOrderDetail` (line items: ProductID, OrderQty, UnitPrice, LineTotal). Join them on SalesOrderID.
- For product info, use `Production.Product` and join to `Production.ProductSubcategory` and `Production.ProductCategory` for hierarchy.
- For purchasing, use `Purchasing.PurchaseOrderHeader` and `Purchasing.PurchaseOrderDetail`, joining to `Purchasing.Vendor` for vendor info.

User Query: "{query}"

Generated T-SQL Query:"""


_GLOBAL_SCHEMA_CACHE = None


class NL2SQLService:
    def __init__(self):
        # Read-only database engine for safety
        self.engine = create_engine(settings.readonly_database_url, pool_pre_ping=True)
        self._llm = None

    @property
    def llm(self):
        if self._llm is None:
            self._llm = get_llm(temperature=0.0, reasoning_effort="low")
        return self._llm

    def get_dynamic_schema_context(self) -> str:
        """Universally introspect tables, columns, types, and foreign keys for allowed schemas."""
        global _GLOBAL_SCHEMA_CACHE
        if _GLOBAL_SCHEMA_CACHE:
            return _GLOBAL_SCHEMA_CACHE

        logger.info(f"Introspecting database schema for schemas: {ALLOWED_SCHEMAS}...")
        try:
            with self.engine.connect() as conn:
                inspector = inspect(conn)

                lines = [f"Connected Database Schema (Auto-Introspected, schemas: {', '.join(ALLOWED_SCHEMAS)}):"]

                all_tables = []
                for schema_name in ALLOWED_SCHEMAS:
                    try:
                        table_names = inspector.get_table_names(schema=schema_name)
                        for t in table_names:
                            all_tables.append((schema_name, t))
                    except Exception as e:
                        logger.warning(f"Could not introspect schema '{schema_name}': {e}")

                for schema_name, table_name in all_tables:
                    qualified_name = f"{schema_name}.{table_name}"
                    lines.append(f"\nTable '{qualified_name}':")

                    # Introspect columns
                    columns = inspector.get_columns(table_name, schema=schema_name)
                    for col in columns:
                        pk_str = " [PRIMARY KEY]" if col.get("primary_key") else ""
                        lines.append(f"  - Column: {col['name']} ({col['type']}){pk_str}")

                    # Introspect foreign keys
                    fks = inspector.get_foreign_keys(table_name, schema=schema_name)
                    for fk in fks:
                        ref_schema = fk.get('referred_schema', '') or ''
                        ref_table = fk['referred_table']
                        ref_qualified = f"{ref_schema}.{ref_table}" if ref_schema else ref_table
                        for constrained, referred in zip(fk['constrained_columns'], fk['referred_columns']):
                            lines.append(f"  - Foreign Key: {constrained} -> {ref_qualified}.{referred}")

            _GLOBAL_SCHEMA_CACHE = "\n".join(lines)
            logger.info(f"Schema introspection complete. Introspected {len(all_tables)} tables across {len(ALLOWED_SCHEMAS)} schemas.")
            return _GLOBAL_SCHEMA_CACHE
        except Exception as e:
            logger.error(f"Failed to introspect schema dynamically: {e}")
            return f"Database: AdventureWorks2022. Schemas: {', '.join(ALLOWED_SCHEMAS)}. Error during introspection."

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
            logger.error(f"Groq LLM T-SQL generation error: {e}")
            raise RuntimeError(f"Failed to generate T-SQL query via LLM: {e}") from e

        validated_sql = validate_sql_query(raw_sql)
        results = self.execute_raw_sql(validated_sql)

        return validated_sql, results
