# Advanced RAG System - Project Progress Report

## Executive Summary

The Advanced RAG System is a natural language and voice query retrieval engine operating over relational business databases (SQL Server 2022 / 2025 Express) and qualitative vector embeddings (ChromaDB). 

This document records the completed project phases, file structure, architectural methods, and verification test results.

---

## 1. Project Directory Structure

All files are directly implemented under the main project root `d:\Workspace\AdvRAG\`:

```
d:\Workspace\AdvRAG\
├── .env                       # Active environment variables (GROQ_API_KEY, DB settings)
├── .env.example               # Reference environment template
├── api_models.py              # Pydantic API request & response data models
├── config.py                  # Settings manager (pydantic_settings & connection strings)
├── main.py                    # FastAPI application & pipeline route handlers
├── requirements.txt           # Python dependency specifications
├── README.md                  # Quick-start guide and project overview
├── TECH_STACK.md               # Detailed technical stack specifications
├── IMPLEMENTATION_PLAN.md      # Phased build roadmap
├── PIPELINE_OVERVIEW.md        # Architectural rationale & security design
├── Progress.md                # Detailed project progress report
├── test_groq.py               # Live Groq API test script
├── test_phase2.py             # Intent Router & Semantic Search test script
├── test_pipeline.py           # End-to-end RAG pipeline test script
│
├── db/
│   ├── __init__.py            # Exports Base, Region, Category, Product, Sale
│   └── models.py               # SQLAlchemy 2.0 ORM schema definitions
│
├── data/
│   ├── create_database.sql     # SSMS script to create AdvRAG_DB
│   ├── create_readonly_login.sql # SSMS script creating rag_readonly login
│   ├── bootstrap_schema.py     # Creates database tables from SQLAlchemy models
│   ├── seed_data.py            # Populates synthetic regions, products, and 411 sales
│   └── index_chroma.py         # Indexes product descriptions into Chroma vector store
│
├── services/
│   ├── __init__.py            # Services package initializer
│   ├── llm_client.py           # LangChain ChatGroq LLM client wrapper
│   ├── embedding_service.py    # Local sentence-transformers embeddings (BAAI/bge-base-en-v1.5)
│   ├── intent_router.py        # Groq-powered query classifier with fallback
│   ├── nl2sql_service.py       # LlamaIndex SQL query engine & execution
│   ├── semantic_search_service.py # ChromaDB similarity search engine
│   ├── speech_to_text_service.py # faster-whisper STT transcriber
│   └── sql_guard.py            # Read-only SELECT validator
│
└── static/
    ├── index.html               # Web interface demo
    └── recorder.js               # Browser MediaRecorder audio capture
```

---

## 2. Completed Phases

### Phase 0: Environment Setup & Database Schema Definition
- **Normalized Schema:** Designed and implemented 4 tables in `db/models.py`:
  - `regions`: Reference table (`id`, `name`, `description`).
  - `categories`: Reference table (`id`, `name`, `description`).
  - `products`: Catalog table (`id`, `name`, `category_id`, `price`, `description`, `created_at`). `description` serves as text source for embeddings.
  - `sales`: Fact table (`id`, `product_id`, `region_id`, `sale_date`, `quantity`, `unit_price`, `total_amount`).
- **Database Bootstrapping:**
  - Executed `data/create_database.sql` establishing `AdvRAG_DB` on `.\SQLEXPRESS`.
  - Executed `data/create_readonly_login.sql` establishing `rag_readonly` user with `db_datareader` privileges.
  - Executed `data/bootstrap_schema.py` creating SQL Server tables and indexes with `ON DELETE NO ACTION` constraints.
  - Executed `data/seed_data.py` generating synthetic data and **411 sale transaction records**.

### Phase 1: Standalone NL2SQL Engine & SQL Guard Security
- **Defense in Depth Security:**
  - `services/sql_guard.py`: Validates that every generated SQL query starts with `SELECT` or `WITH`, containing zero destructive DML/DDL keywords (`INSERT`, `UPDATE`, `DELETE`, `DROP`, etc.) or comment markers (`--`, `/*`).
- **Execution Path:**
  - `services/nl2sql_service.py`: Generates and executes T-SQL queries against `AdvRAG_DB`.
- **Verification:** Verified multi-table aggregate query (*"highest sales in northern region"*), returning top revenue product (`Cordless Compact Drill Driver Kit`: `$40,166.88`).

### Phase 2: Intent Router, Vector Store Indexing & Groq Integration
- **Environment & Settings:**
  - Created `.env` and `.env.example` storing `GROQ_API_KEY`, `GROQ_MODEL=openai/gpt-oss-120b`, and `LLM_REASONING_EFFORT=medium`.
- **Vector Indexing (`data/index_chroma.py`):**
  - Fetched products from SQL Server, embedded descriptions using `sentence-transformers` (`BAAI/bge-base-en-v1.5`), and indexed 14 product descriptions into persistent ChromaDB (`./data/chroma_db`).
- **Live Groq Verification (`test_groq.py`):**
  - Confirmed Groq API returns HTTP 200 OK using `openai/gpt-oss-120b`.
- **End-to-End Pipeline Verification (`test_pipeline.py`):**
  - Tested `process_query` endpoint combining Intent Router, SQL Server / Chroma retrieval, and plain-language Groq answer synthesis.

### Phase 3: Speech-to-Text & Voice RAG Pipeline Integration
- **Local Whisper Engine (`services/speech_to_text_service.py`):**
  - Implemented local STT transcription using `faster-whisper` (`small` model).
  - Uses bundled PyAV audio decoders (zero system `ffmpeg` installation needed).
- **Async Execution & FastAPI Integration (`main.py`):**
  - Wrapped audio transcription using `asyncio.to_thread` for non-blocking execution under FastAPI event loops.
  - Implemented `/transcribe` endpoint for raw audio transcription.
  - Implemented `/query_audio` endpoint providing integrated voice pipeline: Audio Upload $\rightarrow$ STT Transcribe $\rightarrow$ Intent Routing $\rightarrow$ DB/Vector Retrieval $\rightarrow$ Groq Answer Synthesis.
- **Verification (`test_phase3.py`):**
  - Verified audio stream transcription, language detection, duration calculation, and integrated `/query_audio` voice pipeline response.

### Phase 4: FastAPI Backend Integration & Verification
- **Static Assets & Home Route:**
  - Mounted `/static` directory and served [index.html](file:///d:/Workspace/AdvRAG/static/index.html) on `GET /`.
- **API Endpoint Suite (`main.py`):**
  - `GET /health`: Reports database & vector store readiness.
  - `POST /query`: Processes natural language text requests through Intent Routing $\rightarrow$ SQL Server/Chroma $\rightarrow$ Groq Answer Synthesis.
  - `POST /transcribe`: Converts uploaded audio streams (`WAV`, `MP3`, `WEBM`) into transcribed text.
  - `POST /query_audio`: Integrated voice query pipeline.
- **Validation & Security:**
  - Enforced 400 Bad Request handling for empty query strings or empty audio uploads.
  - Configured CORS middleware allowing cross-origin requests.
- **Comprehensive API Verification (`test_phase4.py`):**
  - Automated test suite using `TestClient` passed all 6 endpoint tests (HTML serving, Health check, Text query pipeline, 400 Validation error handling, Audio transcription, Integrated voice pipeline).

### Phase 5: Streamlit Frontend & Voice Interface Implementation
- **Streamlit Web Application ([app.py](file:///d:/Workspace/AdvRAG/app.py)):**
  - Built interactive Streamlit UI incorporating Text Query input, live microphone recording (`streamlit-mic-recorder`), and audio file uploading (`WAV`, `MP3`, `WEBM`).
  - Added preset example buttons for quick testing (*"Highest sales in Northern Region"*, *"Noise-canceling travel headphones"*, etc.).
- **Rich Aesthetics & Layout:**
  - Custom glassmorphism card CSS, dark theme styling (`#0f172a` to `#1e293b`), and responsive metric cards.
  - Intent classification badges (`STRUCTURED` in blue vs `SEMANTIC` in emerald green).
  - T-SQL query block syntax highlighting and JSON metadata expander.
- **System Health & API Connection:**
  - Integrated live backend status indicator sidebar communicating with `/health`.
- **Verification (`test_phase5.py`):**
  - Verified script syntax compilation, dependencies, and backend endpoint connectivity.

---

## 3. Key Technical Methods & Rationale

| Method / Design Pattern | Implementation Detail | Rationale |
| :--- | :--- | :--- |
| **Universal Schema Introspection** | Runtime `SQLAlchemy Inspector` (`inspect(engine).get_table_names()`, `get_columns()`, `get_foreign_keys()`). | Eliminates hardcoded table schemas. System adapts to any SQL Server database, table structure, or column schema dynamically. |
| **Strict Ordering Rules** | Prompt enforcement of `ORDER BY <column> DESC / ASC` matching user request. | Guarantees T-SQL queries and raw dataset outputs maintain exact user-requested ranking. |
| **Transparent Synthesis** | `synthesis_prompt` top-K sampling with explicit record count statement. | Prevents LLM context overflow while giving plain-language summaries and displaying total record count transparently. |
| **Dual-Path Retrieval** | `IntentRouter` splits queries into `STRUCTURED` (SQL) vs `SEMANTIC` (Vector). | Single vector search fails on precise aggregations/joins; SQL alone fails on vague descriptive queries. |
| **Defense-in-Depth Safety** | Code-level `sql_guard.py` + DB-level `db_datareader` login. | Dual-layer protection guarantees natural language queries cannot modify or drop data. |
| **Local Embeddings** | `sentence-transformers` (`BAAI/bge-base-en-v1.5`) | Free, local, zero latency external API dependency for embeddings. |
| **Hosted LLM Inference** | Groq `ChatGroq` (`openai/gpt-oss-120b`) | Ultra-fast inference for classification, SQL generation, and synthesis. |
| **Deterministic Fallback** | Keyword-based router fallback in `IntentRouter`. | Ensures system resilience if LLM API credentials or network connections are briefly unavailable. |
