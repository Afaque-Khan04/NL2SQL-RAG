# Advanced RAG System (SQL-based) — Project Summary & Architecture Blueprint

---

## 1. Executive Summary

**Advanced RAG System (SQL-based)** is an enterprise-grade, natural language and voice-driven data retrieval platform. It enables business users, analysts, and developers to explore relational database records and semantic product catalogs using plain English text or spoken voice—eliminating the need to manually write complex SQL queries.

The platform combines a **Universal Text-to-SQL (NL2SQL) engine** over **Microsoft SQL Server 2022 (`AdventureWorks2022`)**, a **local ChromaDB vector store** for qualitative catalog descriptions, an **intelligent 4-tier LLM Circuit Breaker**, **local speech-to-text transcription via Faster-Whisper**, and a **modern React 19 + Vite Data Studio interface** with multi-turn session chaining and 1-click contextual drill-downs.

---

## 2. Core Architectural Pillars

```
                                  ┌─────────────────────────────────────────┐
                                  │      User Input: Text or Voice 🎙️       │
                                  └────────────────────┬────────────────────┘
                                                       │
                                        [ Speech-to-Text: Whisper ]
                                                       │
                                            [ Dynamic Intent Router ]
                                             /                     \
                                            /                       \
                          [Structured Intent]                       [Semantic Intent]
                                          /                                   \
                 ┌───────────────────────▼────────┐               ┌────────────▼──────────────────┐
                 │ Universal NL2SQL Engine        │               │ Semantic Vector Retrieval     │
                 │  - Dynamic Schema Reflection   │               │  - ChromaDB Vector Store      │
                 │  - T-SQL Synthesis via Groq    │               │  - BAAI/bge-base-en-v1.5      │
                 │  - Defense-in-Depth SQL Guard  │               │  - 294 Product Descriptions   │
                 └───────────────┬────────────────┘               └────────────┬──────────────────┘
                                 │                                             │
                 ┌───────────────▼────────────────┐                            │
                 │ SQL Server 2022 DB             │                            │
                 │ (AdventureWorks2022)           │                            │
                 └───────────────┬────────────────┘                            │
                                 └─────────────────────┬───────────────────────┘
                                                       │
                                          [ Raw Tabular SQL Records ]
                                                       │
                                          ┌────────────▼────────────┐
                                          │ High-Performance Grid   │
                                          │ (React 19 Data Studio)  │
                                          └─────────────────────────┘
```

---

## 3. Key Components & Subsystems

### 3.1. Universal NL2SQL Engine (`services/nl2sql_service.py`)
- **Dynamic Schema Introspection:** Reflects active database tables, columns, primary keys, and foreign keys across `Sales`, `Production`, and `Purchasing` schemas at runtime into a compact ~2,150-token schema context with in-memory caching.
- **Enterprise Views Inclusion:** Automatically indexes high-value human-readable business views (`Sales.vSalesPerson`, `Sales.vIndividualCustomer`).
- **Dialect Optimization:** Enforces Microsoft SQL Server rules (e.g. `TOP N`, derived table subqueries for `UNION ALL` with `ORDER BY`, exact category naming rules for `Accessories`, `Bikes`, `Clothing`, `Components`).

### 3.2. Defense-in-Depth Security (`services/sql_guard.py`)
- **Layer 1 (Code-Level AST & Regex Guard):**
  - Strips and sanitizes single-line (`--`) and multi-line (`/* */`) comments.
  - Rejects statement chaining (blocks embedded `;`).
  - Enforces queries to strictly begin with `SELECT` or `WITH`.
  - Blacklists data mutation keywords (`INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `TRUNCATE`, `EXEC`, `XP_CMDSHELL`).
- **Layer 2 (Database-Level Access Control):**
  - Executes queries using a dedicated read-only database credential (`rag_readonly`) with `CONNECT` and `SELECT` permissions only.

### 3.3. Semantic Vector Store (`services/semantic_search_service.py` & `data/index_chroma.py`)
- **Indexed Catalog:** 294 distinct product descriptions, specifications, models, and price data extracted from `AdventureWorks2022`.
- **Embeddings:** Local `BAAI/bge-base-en-v1.5` embeddings (768-dim) running on CPU.
- **Dynamic Top-K:** Automatically extracts requested item count from user query (e.g., "top 5" ➔ `top_k=5`).

### 3.4. Speech-to-Text Service (`services/speech_to_text_service.py`)
- **Engine:** `faster-whisper` (`small` model, `int8` CPU quantization).
- **Latency:** Transcribes audio streams (WAV, MP3, WEBM) in **< 500 ms** in-memory with automatic language detection.

### 3.5. Multi-Turn Session Manager (`services/session_manager.py`)
- **In-Memory Thread-Safe Session Store:** Tracks conversational history, previous query SQL, sample retrieved rows, and targeted entity contexts with sliding TTL expiration.
- **Contextual Query Chaining:** Automatically bridges multi-turn drill-downs (e.g., Query 1: *"Detailed sales report 2013"* ➔ Query 2: *"Drill down on product 794"*).

---

## 4. Multi-Provider LLM Tier & Circuit Breaker

The system features a **dynamic, multi-cause Circuit Breaker** (`services/llm_client.py`) that monitors provider health and rate limits in real time.

```
[Incoming Request] ──► [Tier 0: Groq] (Active) ──► Ultra-Fast Execution (~2.67s)
                             │ (On 429 / 503 / Failure)
                             ▼ Trips Dynamic Cooldown (<5ms)
                       [Tier 1: OpenRouter Nemotron] ──► Fallback Execution
                             │ (On Failure)
                             ▼ Trips Cooldown
                       [Tier 2: NVIDIA NIM Minimax] ──► Fallback Execution
                             │ (On Failure)
                             ▼ Trips Cooldown
                       [Tier 3: Google Gemini 3.7 Flash] ──► Emergency Failover
```

### Provider Matrix & Benchmark Results (12-Query Benchmark Suite)

| Tier | Provider & Model | Standalone Score | Avg Latency | Rate Limit Profile | Role |
|:---:|---|:---:|:---:|---|---|
| **0** | **Groq** (`openai/gpt-oss-120b`) | **11 / 12 (91.7%)** | **18.54s** *(2.67s fast-path)* | **High RPM / 0 rate limit errors** | 🥇 **Primary Engine** |
| **1** | **OpenRouter** (`nvidia/nemotron-3-ultra-550b-a55b:free`) | **11 / 12 (91.7%)** | 26.77s | Free tier (needs 15s pacing) | 🥈 **Tier-1 Fallback** |
| **2** | **NVIDIA NIM** (`minimaxai/minimax-m3`) | **3 / 12** *(10/12 w/ breaker)* | 35.06s *(8.89s fast-path)* | Strict ~4k TPM / 2–4 RPM limit | 🥉 **Tier-2 Fallback** |
| **3** | **Google Gemini** (`gemini-3.7-flash`) | *Connected* | ~3.0s | **5 RPM & 20 RPD hard cap** | 🚨 **Emergency Failover** |

---

## 5. Token Economics per Query Execution

- **Schema Context:** ~2,150 tokens (Compact table columns + FK relations).
- **System Rules & Few-Shots:** ~850 tokens.
- **User Query Input:** ~25 tokens.
- **Generated T-SQL Statement Output:** ~30–80 tokens.
- **Total Single Query Cost:** **~3,100 – 3,300 prompt tokens** (zero unnecessary token bloat).

---

## 6. Frontend UI Architecture (React 19 Data Studio)

The system includes an operational, developer-centric **SQL Data Studio** built with **React 19, Vite, and Tailwind CSS 4**:

```
┌──────────────────────────────────────────────────────────────────────────────────────────┐
│  [ Navbar ]: Brand Title | API & DB Status Pill | Sidebar Toggle | Wide Mode Canvas      │
├──────────────────────────────────────────────────────────────────────────────────────────┤
│  [ Session Breadcrumbs ]: Turn #1 ➔ Turn #2 ➔ Turn #3 | Active Step Jump | New Session  │
├──────────────────────────────────────────────────────────────────────────────────────────┤
│  [ Top Query Bar ]: Natural Language Input | Live Mic 🎙️ | Follow-up Mode | Presets     │
├────────────────────────────┬─────────────────────────────────────────────────────────────┤
│  [ Main Data Studio ]      │  [ Collapsible Right Sidebar ]                              │
│  - Live Thinking Skeleton  │  - Interactive Query History (with 1-click rerun)          │
│  - Execution Metrics Bar   │  - Categorized Query Presets (Sales, Products, Vendors)     │
│  - Generated T-SQL Drawer  │                                                             │
│  - 1-Click Drill-Down Bar  │                                                             │
│  - Interactive Data Grid:  │                                                             │
│    * Dynamic Cell Types    │                                                             │
│    * Multi-Column Sort     │                                                             │
│    * Instant Table Search  │                                                             │
│    * Compact View Switcher │                                                             │
│    * 1-Click CSV Export    │                                                             │
│    * Pagination Controls   │                                                             │
└────────────────────────────┴─────────────────────────────────────────────────────────────┘
```

### UI Components & Implementations:
- **`DataGrid.jsx`**: High-performance interactive tabular grid featuring smart cell formatting (emerald currency, cyan numeric metrics, ID pill badges, similarity scores, date formatters), multi-column sorting, text filtering, view density toggle, and 1-click drill-down actions (`Drill Down Inventory`, `Drill Down Purchasing`, `Customer History`).
- **`SessionBreadcrumbs.jsx`**: Visual query turn chain enabling users to trace multi-turn query history, jump back to any previous turn state, or start a fresh session.
- **`QueryInput.jsx`**: Dual input bar with text typing, audio recording via browser `MediaRecorder`, follow-up query toggle, and selected row context indicator.
- **`MetricsBar.jsx` & `SqlInspector.jsx`**: Execution latency badges (ms), intent tags, total row counters, generated T-SQL inspector, and CSV export.
- **`ThinkingIndicator.jsx`**: Animated loading state with progress phases during query execution.
- **`Sidebar.jsx`**: Collapsible drawer holding local query history and curated preset queries by business domain.

---

## 7. Backend API Specification

| Method | Endpoint | Description | Request Body / Parameters | Response Payload |
|---|---|---|---|---|
| `POST` | `/query` | Execute natural language query (independent or follow-up) | `QueryRequest` (`query`, `session_id`, `is_follow_up`, `selected_row_context`) | `query`, `intent`, `generated_sql`, `results`, `answer`, `execution_time_ms`, `session_id`, `turn_index`, `parent_query` |
| `POST` | `/query_audio` | Voice-to-Data pipeline (STT ➔ Routing ➔ Retrieval) | `multipart/form-data` (`file`, `session_id`, `is_follow_up`) | `transcribed_text`, `language`, `audio_duration_seconds`, `intent`, `generated_sql`, `results`, `answer`, `execution_time_ms`, `session_id`, `turn_index` |
| `POST` | `/transcribe` | Transcribe speech audio to text only | `multipart/form-data` (`file`) | `text`, `language`, `duration` |
| `POST` | `/session/new` | Initialize fresh multi-turn conversational session | *None* | `session_id`, `status` |
| `GET` | `/session/{session_id}/history` | Retrieve full query turn sequence for a session | `session_id` path param | `session_id`, `turns` (array of `TurnContext`) |
| `GET` | `/health` | System health and data source status probe | *None* | `status`, `database`, `vector_store` |
| `GET` | `/` | Serve static Web UI home page | *None* | HTML file response (`static/index.html`) |

---

## 8. Directory & File Structure

```
d:\Workspace\AdvRAG\
├── .env.example                     # Sanitized configuration template for GitHub
├── .gitignore                       # Git exclusion rules (protects .env, chroma_db, venv)
├── DB_integration.md                # Comprehensive database migration and dialect guide
├── PROJECT_SUMMARY.md               # Master project architecture & summary blueprint
├── References/
│   └── benchmark_comparison.md      # Multi-provider benchmark & performance report
├── api_models.py                    # Pydantic request/response schemas for FastAPI
├── app.py                           # Streamlit interactive UI prototype
├── config.py                        # Centralized Pydantic application settings & connection builders
├── main.py                          # FastAPI application backend entrypoint
├── requirements.txt                 # Python backend dependency specifications
├── static/
│   └── index.html                   # Lightweight standalone demo UI
├── data/
│   ├── bootstrap_schema.py          # Database schema bootstrapping script
│   ├── chroma_db/                   # Persistent local Chroma vector database directory
│   ├── create_database.sql          # SQL Server database creation script
│   ├── create_readonly_login.sql    # Security script for rag_readonly login
│   ├── index_chroma.py              # ChromaDB vector indexer for AdventureWorks2022
│   └── seed_data.py                 # Data seeding utility script
├── db/
│   ├── __init__.py                  # DB package initialization
│   └── models.py                    # SQLAlchemy ORM models for AdventureWorks tables
├── services/
│   ├── __init__.py                  # Services package initialization
│   ├── embedding_service.py         # Local SentenceTransformer (BAAI/bge-base-en-v1.5)
│   ├── intent_router.py             # Dynamic query intent router (Structured vs Semantic)
│   ├── llm_client.py                # 4-tier Circuit Breaker LLM client
│   ├── nl2sql_service.py            # Universal schema reflection, contextual drill-downs & T-SQL generator
│   ├── session_manager.py           # Multi-turn conversational session history & context manager
│   ├── semantic_search_service.py   # ChromaDB vector search interface
│   ├── speech_to_text_service.py    # Faster-Whisper audio transcription engine
│   └── sql_guard.py                 # Code-level T-SQL safety validator & comment stripper
└── frontend/                        # React 19 + Vite Data Studio
    ├── index.html                   # HTML template
    ├── package.json                 # Frontend dependencies (React 19, Tailwind 4, AG-Grid)
    ├── vite.config.js               # Vite configuration with backend proxy
    └── src/
        ├── App.jsx                  # Main Data Studio layout & session orchestration
        ├── index.css                # Global Tailwind CSS 4 design tokens
        ├── main.jsx                 # React root mounting
        ├── components/
        │   ├── DataGrid.jsx         # High-performance Data Studio Table with 1-click drill-downs
        │   ├── ErrorBanner.jsx      # Error alert notification banner
        │   ├── MetricsBar.jsx       # Execution latency, intent badge & CSV export
        │   ├── Navbar.jsx           # Widescreen header with API health status
        │   ├── QueryInput.jsx       # Natural language input, voice STT & Follow-up mode switcher
        │   ├── SessionBreadcrumbs.jsx # Thread sequence tracker & step navigation
        │   ├── Sidebar.jsx          # Collapsible query history & categorized query presets
        │   ├── SqlInspector.jsx     # Generated T-SQL syntax viewer drawer
        │   └── ThinkingIndicator.jsx # Live pipeline execution progress skeleton
        └── services/
            └── api.js               # Frontend API client module for FastAPI backend
```

---

## 9. Multi-Turn Session & Conversational Drill-Downs

The system supports multi-turn database exploration chains (e.g. *Query 1: "Detailed sales report of 2013"* ➔ *Query 2: "Drill down on product 794"*):

1. **Context-Aware Prompting**: Follow-up queries inject the parent query's SQL statement, schema context, and targeted row entities into the LLM prompt.
2. **Deterministic Row Resolution**: When a user clicks a row in the table (or refers to a row), the client passes the exact primary key entity (`selected_row_context`) in the request payload.
3. **Safety Guarantee**: Every follow-up query flows through the full LLM synthesis, `sql_guard` validation (comment stripping, keyword blacklists, single-statement enforcement), and executes via the restricted `rag_readonly` database role.
4. **Session Breadcrumb Navigation**: Users can track the query chain (`#1` ➔ `#2` ➔ `#3`), jump back to any previous turn, or click **"New Session"** to start a clean independent query.

---

## 10. Getting Started & Running

### 10.1. Local Development Run

```bash
# 1. Activate Virtual Environment
.\venv\Scripts\activate

# 2. Start FastAPI Backend (Port 8000)
uvicorn main:app --reload

# 3. Start React + Vite Data Studio (Port 5173)
cd frontend && npm run dev
```

### 10.2. Production Build

```bash
# 1. Build React Frontend
cd frontend && npm run build

# 2. Run Production Backend with Gunicorn/Uvicorn
gunicorn main:app -w 4 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000
```
