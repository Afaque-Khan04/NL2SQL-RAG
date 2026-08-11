# Review: Hybrid Retrieval Path Plan — Concerns & Recommended Changes

Response to the "Hybrid Retrieval Path \+ Issue Rectifications" plan. Three items are strong enough to keep as-is; one needs to be sent back before implementation (it weakens a security guarantee the project is built around); four are gaps worth deciding explicitly now rather than discovering after the fact.

## Keep as-is — these are correct

1. **`repr()` → `json.dumps(sample_data, indent=2, default=str)`.** Not just formatting — `repr()` of `Decimal` values (e.g. `sales.total_amount`) produces strings like `Decimal('40166.88')` inside the synthesis prompt, which is confusing input for the LLM to parse. `default=str` handles this correctly.  
2. **Double SQL validation removal**, with `execute_raw_sql()` renamed to `_execute_sql()`. The underscore prefix correctly signals "assumes pre-validated input" — keeps the footgun that a plain rename would introduce from actually being one.  
3. **Connection timeout** — reasonable defensive addition. One caveat to be aware of, not a blocker: for `mssql+pyodbc`, `connect_args={"timeout": 5}` bounds *login* time, not query *execution* time. It won't help against a pathological generated query that connects fine but then runs long — separate problem if it ever comes up.

## Send back before implementing: the Windows Auth read-only "fix" isn't actually necessary

The plan states a separate Windows-authenticated read-only account "can't" be created without Active Directory, and proposes logging a warning when the read-only connection silently falls back to admin credentials instead.

This treats a solved problem as unsolvable. `rag_readonly` is already a **SQL Server login** (`CREATE LOGIN [rag_readonly] WITH PASSWORD = ...`), not a Windows-integrated one — it's been created and tested this way from the start. SQL Server's mixed-mode auth means a SQL login and Windows Auth can coexist on the same instance without any AD involvement. There's no reason the read-only connection needs to inherit whatever auth mode the *admin* connection happens to use.

**Correct fix:** `readonly_database_url` in `config.py` should unconditionally build a SQL-auth connection string from `SQL_SERVER_READONLY_USER` / `SQL_SERVER_READONLY_PASSWORD`, with no `USE_WINDOWS_AUTH` branching applied to that property at all. This closes the gap completely instead of just logging that it exists — please implement this instead of the warning-log compromise.

## Decide explicitly before building the hybrid path

1. **3-way intent parsing is more fragile than 2-way was.** The router does substring matching (`if "structured" in content`). A verbose or reasoning-leaked response describing a hybrid query is likely to contain the words "structured" *and* "semantic" both — meaning `if`/`elif` order, not the actual classification, could decide the outcome. Switch to exact equality on the stripped response, and check for `"hybrid"` first regardless of ordering.  
     
2. **`_fallback_route()`'s hybrid behavior needs a real decision, not just "add handling."** Distinguishing hybrid from the other two via keyword heuristic is a genuinely harder judgment call than the binary case was. Recommendation: the fallback should **never** return `HYBRID` — degrade to whichever single path best matches when the LLM is unavailable, rather than asking a keyword list to detect a query that needs both.  
     
3. **Run the hybrid sub-retrievals concurrently, not sequentially.** Both `generate_and_execute()` and `semantic_search_service.search()` are already wrapped in `asyncio.to_thread` from the concurrency fix. Running them one after another inside the hybrid branch means hybrid queries take roughly double the latency of either path alone. Use `asyncio.gather(asyncio.to_thread(...), asyncio.to_thread(...))` instead — easier to build correctly now than retrofit later.  
     
4. **Partial-failure behavior for hybrid needs to be decided, and it conflicts with the NL2SQL strict-failure fix from the previous round.** We deliberately made NL2SQL failures raise loudly instead of silently degrading — correct for the structured-only path. But if a hybrid query's SQL half fails while the semantic half succeeds, should the whole hybrid response fail even though useful results exist? Recommendation: hybrid should degrade partially — return what succeeded, note what didn't — rather than inheriting the stricter all-or-nothing behavior built for the single-path case.

## Verification plan needs to be broader

- Re-running only `test_diverse_queries.py` isn't enough — this plan touches `main.py`, `nl2sql_service.py`, and `config.py`, all also modified in the prior two rounds. Re-run `test_bugs_fix.py` and `test_inconsistencies_fix.py` too, to catch cross-round regressions.  
- Two hybrid test cases is thin for a 3-way classification boundary. The failure-prone cases are the ambiguous ones near the structured/hybrid and semantic/hybrid boundaries, not clean textbook examples — add at least one deliberately ambiguous case per boundary.  
- No test currently covers the read-only bypass fix. Given how quietly it was broken, it deserves its own regression test: assert the readonly connection string is never equal to the admin one, and ideally a live check confirming the readonly connection actually cannot execute a write.

## Summary for implementation

Proceed with the plan as written for the JSON serialization fix, the validation cleanup, and the connection timeout. Replace the Windows Auth section with the unconditional SQL-auth `readonly_database_url` fix described above. Before writing the hybrid routing code, resolve the four open decisions above (exact-match classification, fallback behavior, concurrent sub-retrieval execution, partial-failure handling) — these shape the actual implementation, not just cleanup afterward. Expand the verification plan per the gaps noted.  
