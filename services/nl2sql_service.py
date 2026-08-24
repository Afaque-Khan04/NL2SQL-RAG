"""
NL2SQL Service: Universally introspects any connected SQL Server database schema at runtime,
dynamically extracts tables, columns, types, and foreign keys via SQLAlchemy Inspector,
and uses Groq LLM to generate accurate T-SQL queries validated via sql_guard.
Supports multi-turn conversational drill-downs and query chaining.
"""

import json
import logging
from typing import Any, Dict, List, Optional, Tuple

# pyrefly: ignore [missing-import]
from sqlalchemy import create_engine, text, inspect
from config import settings
from services.sql_guard import validate_sql_query
from services.llm_client import get_llm
from services.session_manager import TurnContext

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
- Row Limit & TOP Rules: Use `TOP N` (e.g. `TOP 5`, `TOP 10`, `TOP 20`) ONLY when the user explicitly requests a specific count, limit, or ranking (e.g., "top 5 products", "highest 10 sales", "first 3 vendors"). For general reporting, listing, or detail queries without an explicit count (e.g., "detailed sales report for 2013", "all customers in Texas", "inventory list"), do NOT add an artificial TOP limit—return all matching records with an appropriate `ORDER BY` clause.
- When querying sales data, the key tables are: `Sales.SalesOrderHeader` (order-level info: OrderDate, TotalDue, CustomerID, SalesPersonID) and `Sales.SalesOrderDetail` (line items: ProductID, OrderQty, UnitPrice, LineTotal). Join them on SalesOrderID.
- For salesperson names, titles, and performance, use `Sales.vSalesPerson` (contains FirstName, LastName, JobTitle, SalesYTD, TerritoryName) or join `Sales.SalesPerson` to `Sales.vSalesPerson` on BusinessEntityID.
- For customer names and demographic locations, use `Sales.vIndividualCustomer` (contains FirstName, LastName, City, StateProvinceName, CountryRegionName) or `Sales.Customer`.
- For product info, use `Production.Product` and join to `Production.ProductSubcategory` and `Production.ProductCategory` for hierarchy.
- Important note on ProductCategory names in AdventureWorks: The 4 categories are 'Accessories', 'Bikes', 'Clothing', 'Components'. When the user queries for 'accessories' or 'accessory', ALWAYS use `LIKE '%Access%'` or `LIKE '%Accessories%'` (never singular `%Accessory%`). When querying for 'clothing', use `LIKE '%Cloth%'`.
- For 'most popular', 'top selling', or 'highest sales' products/categories, join `Sales.SalesOrderDetail` and rank by `SUM(OrderQty) DESC` or `SUM(LineTotal) DESC`.
- For purchasing, use `Purchasing.PurchaseOrderHeader` and `Purchasing.PurchaseOrderDetail`, joining to `Purchasing.Vendor` for vendor info.
- When combining query results using `UNION` or `UNION ALL` where individual branches have `TOP` or `ORDER BY`, T-SQL strictly requires wrapping each branch inside a derived table / subquery (e.g. `SELECT * FROM (SELECT TOP 5 ... ORDER BY TotalSpent DESC) AS a UNION ALL SELECT * FROM (SELECT TOP 5 ... ORDER BY TotalMade DESC) AS b`). NEVER put `ORDER BY` directly before `UNION`.

User Query: "{query}"

Generated T-SQL Query:"""


CONTEXTUAL_NL2SQL_PROMPT = """You are a T-SQL expert for Microsoft SQL Server.
The user is having an interactive multi-turn session exploring the database.
You are given the dynamic database schema, the PREVIOUS QUERY, the PREVIOUS GENERATED T-SQL, and optional TARGET ROW/ENTITY CONTEXT.

Generate a single, valid, read-only T-SQL SELECT statement to answer the user's follow-up request.

{schema_context}

=== PREVIOUS SESSION CONTEXT ===
Previous Query: "{previous_query}"
Previous Generated T-SQL:
{previous_sql}

{row_context_section}
================================

T-SQL Follow-Up & Drill-Down Rules:
- Return ONLY the raw SQL statement. Do NOT use markdown code formatting (no ```sql), no explanation, no comments.
- Use T-SQL syntax (e.g. `TOP N` instead of `LIMIT N`).
- Schema-Qualified Names: ALWAYS use full schema.table names (e.g. `Production.ProductInventory`, `Production.Product`, `Sales.SalesOrderDetail`, `Sales.SalesOrderHeader`).
- Context Resolution Guidelines:
  1. If the user asks to "drill down on [Entity/ID]" (e.g., ProductID 862, CustomerID 29620, SalesOrderID 49041), query the related detail, inventory, or order tables for that specific entity using `WHERE <EntityID> = <Value>` (e.g. `SELECT * FROM Production.ProductInventory WHERE ProductID = 862`).
  2. If the user refers to a positional row (e.g., "Line 1", "Line 17", "Row 47", "the top item"), use the target entity IDs from the TARGET ROW CONTEXT section.
  3. If the user asks to "filter further", "group by", or "order by" the previous dataset, wrap the Previous Generated T-SQL in a derived table (subquery) or append the appropriate WHERE/HAVING clause.
- Ensure all string filters use `LIKE '%term%'` with case-insensitive matching.
- Row Limit Rules: Use `TOP N` only when the user explicitly asks for a count/rank (e.g. "top 5"). For general filter or detail drill-downs without a count, do not add an artificial TOP clause.
- Category Names Note: In AdventureWorks, categories are 'Accessories', 'Bikes', 'Clothing', 'Components'. Always use `LIKE '%Access%'` or `LIKE '%Accessories%'` (never singular `%Accessory%`).

Follow-Up Query: "{query}"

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

    def generate_and_execute(
        self,
        query_str: str,
        previous_turn: Optional[TurnContext] = None,
        selected_row_context: Optional[Dict[str, Any]] = None,
        is_follow_up: bool = False
    ) -> Tuple[str, List[Dict[str, Any]]]:
        """Generate T-SQL statement (independently or with follow-up context) and execute it."""
        schema_context = self.get_dynamic_schema_context()

        # Check if this is a contextual follow-up turn or has targeted row context
        if (is_follow_up and previous_turn and previous_turn.generated_sql) or selected_row_context:
            parent_turn_info = f"Parent Turn #{previous_turn.turn_index}" if previous_turn else "Row Entity Drilldown"
            logger.info(f"Generating contextual follow-up T-SQL for query: '{query_str}' ({parent_turn_info})")
            
            # Format row context section
            row_context_section = ""
            if selected_row_context:
                row_context_section = f"Target Row Context (Selected by User):\n{json.dumps(selected_row_context, indent=2, default=str)}"
            elif previous_turn and previous_turn.sample_rows:
                # Include compact top-3 sample rows as reference
                row_context_section = f"Sample Retrieved Rows from Previous Turn:\n{json.dumps(previous_turn.sample_rows[:3], indent=2, default=str)}"

            prompt = CONTEXTUAL_NL2SQL_PROMPT.format(
                schema_context=schema_context,
                previous_query=previous_turn.query if previous_turn else "Targeted database entity row selection",
                previous_sql=previous_turn.generated_sql if previous_turn else "SELECT * FROM previous_table",
                row_context_section=row_context_section,
                query=query_str
            )
        else:
            logger.info(f"Generating independent universal T-SQL for query: '{query_str}'")
            prompt = UNIVERSAL_NL2SQL_PROMPT.format(schema_context=schema_context, query=query_str)

        try:
            response = self.llm.invoke(prompt)
            raw_sql = response.content.strip()
        except Exception as e:
            logger.error(f"LLM T-SQL generation error: {e}")
            raise RuntimeError(f"Failed to generate T-SQL query via LLM: {e}") from e

        # Layer 1 Safety Validation via SQL Guard (comment stripping, statement chaining check, keyword blacklist)
        validated_sql = validate_sql_query(raw_sql)
        
        # Layer 2 Read-Only Database Execution
        results = self.execute_raw_sql(validated_sql)

        return validated_sql, results