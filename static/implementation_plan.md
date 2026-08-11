# Hybrid Retrieval Path + Issue Rectifications

## Goal

Add a **hybrid retrieval path** so queries needing both structured data (SQL) and qualitative context (vector search) are handled in a single pipeline pass. Additionally, rectify the implementation issues identified in Opinion.md.

---

## Proposed Changes

### Intent Router — Add HYBRID Intent

#### [MODIFY] [api_models.py](file:///d:/Workspace/AdvRAG/api_models.py)
- Add `HYBRID = "hybrid"` to `IntentType` enum.

#### [MODIFY] [intent_router.py](file:///d:/Workspace/AdvRAG/services/intent_router.py)
- Add a third classification category `hybrid` to the router prompt with clear examples:
  - *"What are the most expensive products and what makes them popular?"* — needs SQL (price ranking) + semantic (popularity reasoning)
  - *"Show electronics products with the best feature descriptions"* — needs SQL (category filter) + semantic (description quality)
- Add `HYBRID` handling in `route()` method and `_fallback_route()`.

---

### Main Pipeline — Handle HYBRID Path

#### [MODIFY] [main.py](file:///d:/Workspace/AdvRAG/main.py)
- In `process_query()`, add a third branch for `IntentType.HYBRID`:
  1. Run **both** `nl2sql_service.generate_and_execute()` and `semantic_search_service.search()`.
  2. Combine results into a unified structure: `{"structured_results": [...], "semantic_results": [...]}`.
  3. Build a synthesis prompt that presents both data sources to the LLM for a combined answer.
- **Fix synthesis prompt formatting**: serialize `sample_data` as `json.dumps(sample_data, indent=2, default=str)` instead of raw Python `repr()`.

---

### NL2SQL Service — Remove Double Validation + Add Connection Timeout

#### [MODIFY] [nl2sql_service.py](file:///d:/Workspace/AdvRAG/services/nl2sql_service.py)
- **Remove double validation**: `generate_and_execute()` validates via `validate_sql_query()` then calls `execute_raw_sql()` which validates *again*. Fix by having `execute_raw_sql()` skip validation (rename to `_execute_sql()` as an internal method that takes already-validated SQL), or by removing the validate call from `generate_and_execute()` and letting `execute_raw_sql()` be the single validation point.
  - Chosen approach: make `execute_raw_sql()` take already-validated SQL and just execute. `generate_and_execute()` handles the single validation call.
- **Add connection timeout**: Add `connect_args={"timeout": 5}` to `create_engine()` so the engine fails fast when SQL Server is unreachable instead of hanging for 30-60 seconds.

---

### Config — Fix Readonly URL Under Windows Auth

#### [MODIFY] [config.py](file:///d:/Workspace/AdvRAG/config.py)
- The current `readonly_database_url` silently returns the **admin** `database_url` when `USE_WINDOWS_AUTH=True`, completely bypassing the read-only safety layer.
- Fix: Add a `SQL_SERVER_READONLY_WINDOWS_USER` option, and log a warning when falling back to admin credentials. At minimum, add a clear log warning so the bypass is visible.

> [!IMPORTANT]
> Since the user is running Windows Auth locally, we can't create a separate Windows-authenticated read-only account without Active Directory setup. The pragmatic fix is to **log a warning** when the fallback happens and add a comment documenting the security implication, rather than breaking the local dev workflow.

---

### Streamlit Frontend — Support HYBRID Badge

#### [MODIFY] [app.py](file:///d:/Workspace/AdvRAG/app.py)
- Add a `badge-hybrid` CSS class (gradient combining blue/green).
- Update the intent display logic to handle `HYBRID` alongside `STRUCTURED` and `SEMANTIC`.
- Add a hybrid example query button.

---

### Test Suite — Add Hybrid Test Cases

#### [MODIFY] [test_diverse_queries.py](file:///d:/Workspace/AdvRAG/test_diverse_queries.py)
- Add 2 hybrid query test cases that verify the system correctly routes to `HYBRID` intent and returns both structured and semantic results.
- Maintain rate-limit pauses.

---

## Verification Plan

### Automated Tests
```bash
d:\Workspace\AdvRAG\venv\Scripts\python.exe test_diverse_queries.py -v
```
- All existing 12 tests must still pass.
- New hybrid tests must pass.

### Manual Verification
- Verify the Streamlit UI displays the hybrid badge correctly.
