# Implementation Plan - Fix Critical Concurrency, SQL Security Guard, and LLM Fallback Bugs

Address and fix 4 critical functional, performance, and security bugs reported across `main.py`, `services/sql_guard.py`, and `services/nl2sql_service.py`.

## User Review Required

> [!IMPORTANT]
> - **Issue 1 (Concurrency)**: `/query` will now run non-blocking using `asyncio.to_thread` for all synchronous LLM, DB, and vector search operations.
> - **Issue 2 (SQL Guard Statement Chaining)**: `validate_sql_query` will strip markdown code blocks first, then trailing semicolons, and strictly reject any SQL query with embedded semicolons (`;`).
> - **Issue 3 (SQL Guard False Positives)**: Bare keywords `TABLE` and `DATABASE` will be removed from `FORBIDDEN_KEYWORDS` so valid queries containing string values (e.g. `'Dining Table'`) or aliases are allowed. Destructive operations remain fully protected by `DROP`, `ALTER`, `CREATE`, `TRUNCATE`.
> - **Issue 4 (NL2SQL Silent Fallback)**: The hardcoded top-10 revenue fallback query in `nl2sql_service.py` will be removed. If LLM SQL generation fails, an exception will be raised so `main.py` returns an error rather than misleading top revenue data for unrelated user questions.

## Open Questions

None.

## Proposed Changes

### Core API (`main.py`)

#### [MODIFY] [main.py](file:///d:/Workspace/AdvRAG/main.py)
- Wrap synchronous blocking calls in `process_query` with `await asyncio.to_thread(...)`:
  - `intent_router.route(query_str)` -> `await asyncio.to_thread(intent_router.route, query_str)`
  - `nl2sql_service.generate_and_execute(query_str)` -> `await asyncio.to_thread(nl2sql_service.generate_and_execute, query_str)`
  - `semantic_search_service.search(query_str, top_k=3)` -> `await asyncio.to_thread(semantic_search_service.search, query_str, 3)`
  - `synthesis_llm.invoke(synthesis_prompt)` -> `await asyncio.to_thread(synthesis_llm.invoke, synthesis_prompt)`

---

### SQL Guard Service (`services/sql_guard.py`)

#### [MODIFY] [sql_guard.py](file:///d:/Workspace/AdvRAG/services/sql_guard.py)
- Remove `"TABLE"` and `"DATABASE"` from `FORBIDDEN_KEYWORDS`.
- In `validate_sql_query`:
  1. Strip markdown code fencing (` ```sql `, ` ``` `) first.
  2. Call `.strip().rstrip(";")`.
  3. Check `if ";" in cleaned_sql:` and raise `SQLGuardValidationError` if true to block multi-statement chaining.

---

### NL2SQL Service (`services/nl2sql_service.py`)

#### [MODIFY] [nl2sql_service.py](file:///d:/Workspace/AdvRAG/services/nl2sql_service.py)
- In `generate_and_execute(self, query_str: str)`:
  - Remove the silent fallback block returning the hardcoded top-10 revenue query (`SELECT TOP 10 p.name AS product_name...`).
  - Log LLM failure and raise `RuntimeError(f"Failed to generate T-SQL query via LLM: {e}")` (or re-raise exception) so callers receive an explicit error instead of misleading data.

---

### Automated Tests (`tests/test_bugs_fix.py`)

#### [NEW] [test_bugs_fix.py](file:///d:/Workspace/AdvRAG/test_bugs_fix.py)
- Unit tests to verify:
  1. Embedded semicolon in SQL query raises `SQLGuardValidationError`.
  2. Queries containing the word "Table" or "Database" in literal strings/aliases pass SQL Guard validation.
  3. Destructive queries (`DROP TABLE`, `DELETE FROM`, `ALTER TABLE`) are still rejected by SQL Guard.
  4. Non-blocking `process_query` execution.
  5. `NL2SQLService` does not return hardcoded top-10 revenue data on LLM exception.

## Verification Plan

### Automated Tests
- Create and run `test_bugs_fix.py` covering:
  - SQL Guard embedded semicolon detection (`SELECT 1; SELECT 2`)
  - SQL Guard valid query with word "Table" (`SELECT product_name FROM products WHERE description = 'Dining Table'`)
  - SQL Guard forbidden keywords (`DROP TABLE`, `DELETE`, `TRUNCATE`)
  - NL2SQL error propagation test
  - FastAPI non-blocking route test

### Manual Verification
- Execute `python test_bugs_fix.py` to confirm all assertions pass.
