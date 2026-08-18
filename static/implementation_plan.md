# Implementation Plan - Multi-Turn Query Sessions & Drill-Down Engine

Enable multi-turn contextual querying and drill-downs (e.g., *Query 1: "Detailed sales report of 2013"* ➔ *Query 2: "Drill down on Line 17 or product id 741"* or *"Filter that by Western region"*), with an explicit mechanism to toggle between **expanding upon existing query context** vs. **starting a fresh independent query**.

---

## User Review Required

> [!IMPORTANT]
> ### Solution to the "Random/Middle Row Resolution" Challenge
> If a query returns 500 rows and the user refers to a middle/last record (e.g., *"Drill down on row 47"* or *"Show customer details for row 17"*), we do **NOT** rely on a static 5-row snippet. Instead, we use a **two-pronged context resolution architecture**:
> 
> 1. **Client-Side Row Resolution & Payload Injection:** Because the browser holds the complete 500-row result set in memory, if a user clicks a row or references a row index (e.g. "Line 17" / "Row 47"), the client extracts that exact row's primary keys (`ProductID: 862`, `SalesOrderID: 49041`) and sends it directly in the `selected_row_context` field.
> 2. **SQL Subquery & Filter Derivation:** For broad follow-ups (e.g., *"Filter those results by Western region"* or *"Order them by profit margin"*), the LLM uses the **previous generated SQL query** as a derived table / subquery without needing all raw rows in prompt tokens.

---

## Proposed Architecture & Data Flow

```
                               ┌────────────────────────────────────────────────────────┐
                               │                    User Query Input                    │
                               │  [ "Drill down on product 741" ]  (Follow-up Mode: ON) │
                               └───────────────────────────┬────────────────────────────┘
                                                           │
                                           [ Request Payload to /query ]
                                           - query: "Drill down on product 741"
                                           - session_id: "sess_a8b9c0d1"
                                           - is_follow_up: true
                                           - selected_row_context: { ProductID: 741, ... }
                                                           │
                                            ┌──────────────▼─────────────┐
                                            │ Backend Session Manager    │
                                            │ (Retrieves Turn 1 Context: │
                                            │  SQL 1, Schemas, Columns)  │
                                            └──────────────┬─────────────┘
                                                           │
                               ┌───────────────────────────▼───────────────────────────┐
                               │ Context-Aware NL2SQL Prompt                           │
                               │ - Database Schema                                     │
                               │ - Previous Query: "Detailed sales report for 2013"    │
                               │ - Previous SQL: SELECT ... FROM Sales.SalesOrderHeader│
                               │ - Target Row Context: { ProductID: 741, ... }         │
                               │ - Instruction: Generate drill-down T-SQL              │
                               └───────────────────────────┬───────────────────────────┘
                                                           │
                                             ┌─────────────▼────────────┐
                                             │ Generated Drill-Down SQL │
                                             │ SELECT * FROM Production.│
                                             │ ProductInventory WHERE   │
                                             │ ProductID = 741;         │
                                             └──────────────────────────┘
```

---

## Proposed Changes

### 1. Backend API & Core Subsystems

#### [NEW] [services/session_manager.py](file:///d:/Workspace/AdvRAG/services/session_manager.py)
- Thread-safe in-memory LRU session store with TTL (expires sessions after 2 hours of inactivity).
- Methods:
  - `create_session() -> str`: Generates new `session_id`.
  - `get_session_history(session_id) -> List[TurnContext]`: Retrieves query turns.
  - `record_turn(session_id, query, generated_sql, total_rows, sample_rows)`: Stores completed query metadata.
  - `clear_session(session_id)`: Resets session history.

#### [MODIFY] [api_models.py](file:///d:/Workspace/AdvRAG/api_models.py)
- Update `QueryRequest`:
  - `session_id: Optional[str] = None`
  - `is_follow_up: bool = False`
  - `selected_row_context: Optional[Dict[str, Any]] = None`
- Update `QueryResponse`:
  - `session_id: str`
  - `turn_index: int`
  - `parent_query: Optional[str] = None`

#### [MODIFY] [services/nl2sql_service.py](file:///d:/Workspace/AdvRAG/services/nl2sql_service.py)
- Update `generate_and_execute()` to support contextual follow-ups:
  - When `is_follow_up=True`, constructs a `CONTEXTUAL_NL2SQL_PROMPT` containing:
    - Target database schema.
    - Previous query text and previous generated SQL statement.
    - Explicit `selected_row_context` (e.g., target row primary keys, product ID, customer ID).
  - Instructs LLM to generate targeted drill-down SQL or filtered subqueries.

#### [MODIFY] [main.py](file:///d:/Workspace/AdvRAG/main.py)
- Pass session parameters through `/query` and `/query_audio` to `nl2sql_service` and `session_manager`.
- Add `POST /session/new` endpoint to explicitly initialize or reset a session.

---

### 2. Frontend UI Subsystem (`frontend/src/`)

#### [NEW] [frontend/src/components/SessionBreadcrumbs.jsx](file:///d:/Workspace/AdvRAG/frontend/src/components/SessionBreadcrumbs.jsx)
- Horizontal query chain banner displaying the sequence of query turns in the active thread:
  - `[Step 1: "Sales for 2013" (500 rows)] ➔ [Step 2: "Drill down on Product 741" (12 rows)]`
  - Allows clicking on any earlier turn to jump back to that point in the session thread.

#### [MODIFY] [frontend/src/components/QueryInput.jsx](file:///d:/Workspace/AdvRAG/frontend/src/components/QueryInput.jsx)
- Add mode selector directly below search bar:
  - `(•) 🔗 Follow-up on current table` vs. `( ) ➕ New Independent Query`
  - Prominent **"➕ New Session"** button to start a fresh thread with 1 click.

#### [MODIFY] [frontend/src/components/DataGrid.jsx](file:///d:/Workspace/AdvRAG/frontend/src/components/DataGrid.jsx)
- **1-Click Row Drill-down Action:**
  - Clicking any row or cell in the table surfaces an instant action bar: *"🔍 Drill down on Product ID: [val]"* or *"Drill down on Row [index]"*, auto-populating the follow-up prompt and `selected_row_context`.

#### [MODIFY] [frontend/src/services/api.js](file:///d:/Workspace/AdvRAG/frontend/src/services/api.js) & [frontend/src/App.jsx](file:///d:/Workspace/AdvRAG/frontend/src/App.jsx)
- Persist `activeSessionId` and `sessionTurns` in state.
- Route follow-ups with `is_follow_up: true` and `selected_row_context`.

---

## Verification Plan

### Automated Verification
- Create a test script `scratch/test_session_drilldown.py` executing a multi-turn chain:
  1. **Turn 1 (Root):** `"Detailed sales report for 2013"` ➔ Verify 500 rows returned.
  2. **Turn 2 (Follow-up on Middle Row):** Select Row 17 (`ProductID: 862`) and run `"Drill down on inventory and stock levels for this product"` ➔ Verify drill-down SQL executes `SELECT ... FROM Production.ProductInventory WHERE ProductID = 862`.
  3. **Turn 3 (Independent Query):** Start new independent query `"List top 5 vendors"` with `is_follow_up=False` ➔ Verify it ignores previous sales context and queries `Purchasing.Vendor`.

### Manual & UI Verification
1. Open `http://localhost:5173`.
2. Run Query 1: *"Detailed sales report for 2013"*.
3. Click Row #17 or type *"Drill down on Line 17 or product id 862"* with Follow-up Mode ON.
4. Verify AG Grid switches to the drill-down inventory table for Product 862 and the Breadcrumb chain shows Step 1 ➔ Step 2.
5. Click **"➕ New Independent Query"** button ➔ Verify breadcrumb resets and next query executes independently.
