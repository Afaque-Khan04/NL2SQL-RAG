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
- For text/string filtering (e.g. region names, product names), use case-insensitive wildcard matching with LIKE (e.g. `Name LIKE '%Mountain%'`). For product categories, the only 4 values in `Production.ProductCategory` are: `'Accessories'`, `'Bikes'`, `'Clothing'`, `'Components'`. When filtering by category, use `pc.Name = 'Accessories'` (or `pc.Name LIKE '%Accessor%'`), `pc.Name = 'Bikes'`, `pc.Name = 'Clothing'`, `pc.Name = 'Components'`. NEVER use `'Accessory'` because it does not match the database string `'Accessories'`.
- Join tables appropriately using foreign key relationships defined in the schema.
- Use meaningful aliases and include proper `GROUP BY` when using aggregate functions (`SUM`, `AVG`, `COUNT`, `MAX`, `MIN`). Include all non-aggregated SELECT columns in the `GROUP BY` clause.
- For high-cardinality group queries (e.g. grouping by SalesOrderID, ProductID, CustomerID) where the user does not specify a count limit, default to `TOP 100` (or `TOP 500`) with an `ORDER BY` clause to return top meaningful results instead of millions of unranked rows.
- When querying sales data, the key tables are: `Sales.SalesOrderHeader` (order-level info: OrderDate, TotalDue, CustomerID, SalesPersonID) and `Sales.SalesOrderDetail` (line items: ProductID, OrderQty, UnitPrice, LineTotal). Join them on SalesOrderID.
- For salesperson names, titles, and performance, use `Sales.vSalesPerson` (contains FirstName, LastName, JobTitle, SalesYTD, TerritoryName) or join `Sales.SalesPerson` to `Sales.vSalesPerson` on BusinessEntityID.
- For customer names and demographic locations, use `Sales.vIndividualCustomer` (contains FirstName, LastName, City, StateProvinceName, CountryRegionName) or `Sales.Customer`.
- For product info, use `Production.Product` and join to `Production.ProductSubcategory` and `Production.ProductCategory` for hierarchy.
- For purchasing, use `Purchasing.PurchaseOrderHeader` and `Purchasing.PurchaseOrderDetail`, joining to `Purchasing.Vendor` for vendor info.
- When combining query results using `UNION` or `UNION ALL` where individual branches have `TOP` or `ORDER BY`, T-SQL strictly requires wrapping each branch inside a derived table / subquery (e.g. `SELECT * FROM (SELECT TOP 5 ... ORDER BY TotalSpent DESC) AS a UNION ALL SELECT * FROM (SELECT TOP 5 ... ORDER BY TotalMade DESC) AS b`). NEVER put `ORDER BY` directly before `UNION`.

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

    # Tables to skip — tiny lookup/junction tables or tables referencing excluded schemas
    SKIP_TABLES = {
        # Production
        "Culture", "Document", "Illustration", "ProductDocument",
        "ProductModelIllustration", "ProductModelProductDescriptionCulture",
        "ProductPhoto", "ProductProductPhoto", "ProductReview",
        # Sales
        "CountryRegionCurrency", "CreditCard", "Currency", "CurrencyRate",
        "PersonCreditCard", "SalesOrderHeaderSalesReason", "SalesPersonQuotaHistory",
        "SalesTaxRate", "SalesTerritoryHistory", "ShoppingCartItem",
        # Purchasing
        "ShipMethod",
    }

    def _clean_type(self, col_type: str) -> str:
        """Strip collation and verbose decorators from SQLAlchemy type repr."""
        import re
        s = str(col_type)
        # Remove COLLATE "..." clauses
        s = re.sub(r'\s*COLLATE\s+"[^"]*"', '', s)
        return s

    def get_dynamic_schema_context(self) -> str:
        """Introspect tables, columns, types, and foreign keys for allowed schemas (compact format)."""
        global _GLOBAL_SCHEMA_CACHE
        if _GLOBAL_SCHEMA_CACHE:
            return _GLOBAL_SCHEMA_CACHE

        logger.info(f"Introspecting database schema for schemas: {ALLOWED_SCHEMAS}...")
        try:
            with self.engine.connect() as conn:
                inspector = inspect(conn)

                lines = [f"Database: AdventureWorks2022 (schemas: {', '.join(ALLOWED_SCHEMAS)})"]

                all_tables = []
                for schema_name in ALLOWED_SCHEMAS:
                    try:
                        table_names = inspector.get_table_names(schema=schema_name)
                        for t in table_names:
                            if t not in self.SKIP_TABLES:
                                all_tables.append((schema_name, t))
                    except Exception as e:
                        logger.warning(f"Could not introspect schema '{schema_name}': {e}")

                # Include high-value business views for human names
                ALLOWED_VIEWS = [("Sales", "vSalesPerson"), ("Sales", "vIndividualCustomer")]
                for schema_name, view_name in ALLOWED_VIEWS:
                    all_tables.append((schema_name, view_name))

                for schema_name, table_name in all_tables:
                    qualified_name = f"{schema_name}.{table_name}"

                    # Introspect columns — compact single-line format
                    columns = inspector.get_columns(table_name, schema=schema_name)
                    col_parts = []
                    for col in columns:
                        # Skip internal columns (rowguid, ModifiedDate) to reduce noise
                        if col['name'] in ('rowguid', 'ModifiedDate'):
                            continue
                        pk_str = " PK" if col.get("primary_key") else ""
                        col_parts.append(f"{col['name']}({self._clean_type(col['type'])}){pk_str}")

                    lines.append(f"\n{qualified_name}: {', '.join(col_parts)}")

                    # Introspect foreign keys — compact
                    fks = inspector.get_foreign_keys(table_name, schema=schema_name)
                    fk_parts = []
                    for fk in fks:
                        ref_schema = fk.get('referred_schema', '') or ''
                        ref_table = fk['referred_table']
                        ref_qualified = f"{ref_schema}.{ref_table}" if ref_schema else ref_table
                        for constrained, referred in zip(fk['constrained_columns'], fk['referred_columns']):
                            fk_parts.append(f"{constrained}->{ref_qualified}.{referred}")
                    if fk_parts:
                        lines.append(f"  FKs: {', '.join(fk_parts)}")

            _GLOBAL_SCHEMA_CACHE = "\n".join(lines)
            logger.info(f"Schema introspection complete. {len(all_tables)} tables, {len(_GLOBAL_SCHEMA_CACHE)} chars.")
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
