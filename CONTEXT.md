# Advanced RAG System — Project Context

Use this to bring a new chat up to speed. Reflects the current decided stack only.

## Goal

A retrieval layer beneath a presentation layer (web now, mobile app intended later) that lets users query business data in natural language — text or voice — without knowing SQL or the schema. Interprets the query, retrieves the answer via the right path, responds in plain language. Retrieval only — data mutation (insert/update/delete via NL) was explored and deliberately dropped from scope.

**Example query:** *"Find me the product with the highest sales in the northern region, order by revenue."*

## Architecture

Two retrieval paths, chosen because the example query above needs precise SQL (filters, aggregates, sorts), not semantic similarity — classic vector RAG is the wrong tool for it:

1. **Input** — Streamlit UI, text or mic recording (via `streamlit-mic-recorder`, which wraps the browser's `MediaRecorder` API and returns WAV bytes)  
2. **Intent routing** — LLM classifies the query as structured or semantic (LangChain's `ChatGroq`, low `reasoning_effort` — this is a simple classification task)  
3. **Retrieval**  
   - *Structured path:* LlamaIndex's `NLSQLTableQueryEngine` generates T-SQL against the schema, validated as read-only before execution, run against SQL Server  
   - *Semantic path:* query embedded (sentence-transformers), compared via cosine similarity against Chroma (a local, free, embeddable vector store — SQL Server 2022 has no native vector type, so this is a deliberate sidecar, not a workaround)  
4. **Response synthesis** — retrieved data summarized into a plain-language answer (Groq again)

**Safety:** every LLM-generated SQL statement passes through a code-level guard (rejects anything that isn't a clean `SELECT`) plus a DB-level read-only login — defense in depth, since either alone could have a gap.

## Tech stack

| Component | Choice | Use |
| :---- | :---- | :---- |
| LLM provider | **Groq** | Hosted inference, free tier |
| LLM model | **openai/gpt-oss-120b** | Routing, NL2SQL generation, synthesis. Reasoning model — tune `reasoning_effort` per stage |
| LLM orchestration | **LangChain** (`langchain-groq`) | Consistent `ChatGroq` interface, easy provider/model swaps |
| NL2SQL | **LlamaIndex** | `NLSQLTableQueryEngine` — schema introspection \+ SQL generation |
| Database | **SQL Server 2022** (Developer Edition) | System of record for structured data. No Docker |
| DB access | **SQLAlchemy** \+ **pyodbc** | ORM/dialect layer \+ driver. pyodbc is sync — needs `asyncio.to_thread` under FastAPI |
| Vector store | **Chroma** | Local, embeddable — semantic search sidecar |
| Embeddings | **sentence-transformers** (`BAAI/bge-base-en-v1.5`) | Local, free |
| Speech-to-text | **faster-whisper** (`small`) | Local, free — no system `ffmpeg` needed, PyAV bundles it |
| Frontend | **Streamlit** \+ `streamlit-mic-recorder` | POC UI, text and voice input |
| Backend | **FastAPI** | Hosts `/query`, wires the pipeline together |

## Database schema

Normalized on purpose — deliberately requires joins so NL2SQL generation gets a real test, not just single-table filters:

- `regions` (reference)  
- `categories` (reference)  
- `products` — includes `description` (what gets embedded for the semantic path)  
- `sales` — fact table, many rows per product across regions/dates; what aggregation questions ("highest revenue in the northern region") actually need to join across

Defined once via SQLAlchemy ORM models (`db/models.py`) — same source LlamaIndex introspects for NL2SQL, so schema and NL2SQL context can't drift out of sync.

## Project state

- **Done:** environment setup, DB schema \+ seed data (synthetic products/sales via Faker), read-only DB login, project structure cleaned up  
- **Not yet built:** the actual pipeline code (intent router, NL2SQL service, semantic search service, FastAPI wiring) against this current stack — exists as architecture and file scaffolding, not yet as working, tested code  
- **Next up:** Phase 1 — prove LlamaIndex \+ SQLAlchemy \+ pyodbc \+ SQL Server 2022 actually generates correct T-SQL, standalone, before building anything on top of it

## Known risks / open questions going in

- LlamaIndex's SQL generation is better-precedented against Postgres than SQL Server — expect some T-SQL dialect friction  
- gpt-oss-120b's NL2SQL quality on complex joins/ambiguous aggregations is unproven  
- Chroma is synced from SQL Server via a manual/batch script — semantic answers can go stale between syncs, a real functional gap for a live demo  
- `streamlit-mic-recorder`'s PyPI package is currently unmaintained — fine for a POC, worth a maintenance check before depending on it in production  
- If the client's own SQL Server data ever needs to be queried directly (vs. this system having its own store), the client's SQL Server version determines whether Postgres-style native vectors are even an option — still unresolved, client's version unknown

