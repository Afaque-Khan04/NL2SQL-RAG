# Advanced RAG System (SQL-based) — Project Summary & Architecture Blueprint

---

## 1. Executive Summary

**Advanced RAG System (SQL-based)** is an enterprise-grade, natural language and voice-driven data retrieval platform. It enables business users, analysts, and developers to explore relational database records and semantic product catalogs using plain English text or spoken voice—eliminating the need to manually write complex SQL queries.

The platform combines a **Universal Text-to-SQL (NL2SQL) engine** over **Microsoft SQL Server 2022 (`AdventureWorks2022`)**, a **local ChromaDB vector store** for qualitative catalog descriptions, an **intelligent 4-tier LLM Circuit Breaker**, and **local speech-to-text transcription via Faster-Whisper**.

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
                                          │ (AG-Grid / Data Studio) │
                                          └─────────────────────────┘
```

---

## 3. Key Components & Subsystems

### 3.1. Universal NL2SQL Engine (`services/nl2sql_service.py`)
- **Dynamic Schema Introspection:** Reflects active database tables, columns, primary keys, and foreign keys across `Sales`, `Production`, and `Purchasing` schemas at runtime into a compact ~2,150-token schema context.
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
- **Latency:** Transcribes audio files (WAV, MP3, WEBM) in **< 500 ms** with automatic language detection.

---

## 4. Multi-Provider LLM Tier & Circuit Breaker

The system features a **dynamic, multi-cause Circuit Breaker** (`services/llm_client.py`) that monitors provider health and rate limits in real time.

```
[Incoming Request] ──► [Tier 0: Groq] (Active) ──► Ultra-Fast Execution (~2.67s)
                             │ (On 429 / 503 / Failure)
                             ▼ Trips 45s Cooldown (<5ms)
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
| **1** | **OpenRouter** (`nemotron-3-ultra:free`) | **11 / 12 (91.7%)** | 26.77s | Free tier (needs 15s pacing) | 🥈 **Tier-1 Fallback** |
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

## 6. UI Scope & Modernization Roadmap

### 6.1. Shift to Pure Data Studio Model
The target interface shifts away from verbose natural language summaries toward a **high-productivity SQL Data Explorer / Studio** (resembling a modern, web-based TablePlus / DBeaver / Metabase driven by Natural Language).

```
┌──────────────────────────────────────────────────────────────────────────────────────────┐
│  [ Top Bar ]: Search Bar (Natural Language + Voice Mic 🎙️) | Query Latency | Row Count    │
├────────────────────────────┬─────────────────────────────────────────────────────────────┤
│  [ Left Sidebar ]          │  [ Top Panel ]: Generated T-SQL Inspector (Monaco Editor)   │
│  - Query History           ├─────────────────────────────────────────────────────────────┤
│  - Starred / Saved Queries │  [ Bottom Panel ]: High-Performance SQL Data Grid (AG-Grid) │
│  - Database Schema Tree    │    - 50,000+ row virtualized scroll                         │
│  - Quick Preset Queries    │    - Column Pinning (Freeze), Column Filters, Multi-Sort    │
│                            │    - 1-Click Excel / CSV / Clipboard Export                 │
└────────────────────────────┴─────────────────────────────────────────────────────────────┘
```

### 6.2. Recommended UI Technology Stack

| Layer | Recommended Technology | Why Chosen |
|---|---|---|
| **Frontend Framework** | **React (Vite) + Tailwind CSS + shadcn/ui** | Clean, dark-mode developer aesthetics; rich ecosystem for AI and developer tooling. |
| **Tabular Data Grid** | **`ag-grid-react` (`ag-grid-community` MIT)** | **Industry standard** for database clients; virtualized DOM renders 50k+ rows at 60 FPS; built-in column pinning, multi-sort, resizing, and CSV export. |
| **SQL Syntax Editor** | **`@monaco-editor/react`** | The VS Code editor engine; provides read-only T-SQL syntax highlighting, line numbers, and format copy. |
| **Audio Recording** | **`RecordRTC` / `wavesurfer.js`** | Microphone recording with live audio waveform visualization before sending to `/query_audio`. |
| **Data Export** | **`xlsx` (SheetJS) / `file-saver`** | Client-side 1-click export to `.xlsx`, `.csv`, or formatted JSON. |

---

## 7. Backend API Specification

| Method | Endpoint | Description | Request Body | Response Payload |
|---|---|---|---|---|
| `POST` | `/query` | Execute natural language query | `{"query": "string"}` | `intent`, `generated_sql`, `results` (JSON array), `execution_time_ms` |
| `POST` | `/transcribe` | Audio file to text | `multipart/form-data` (file) | `text`, `language`, `duration` |
| `POST` | `/query_audio` | Direct voice to data | `multipart/form-data` (file) | `transcribed_text`, `intent`, `generated_sql`, `results`, `execution_time_ms` |
| `GET` | `/health` | System health probe | *None* | `status`, `database`, `vector_store`, `active_llm_provider` |

---

## 8. Directory & File Structure

```
d:\Workspace\AdvRAG\
├── .env.example                     # Sanitized configuration template for GitHub
├── .gitignore                       # Git exclusion rules (protects .env, chroma_db, venv)
├── PROJECT_SUMMARY.md               # This project architecture & scope document
├── References/
│   └── benchmark_comparison.md      # Multi-provider benchmark & performance report
├── api_models.py                    # Pydantic request/response schemas
├── app.py                           # Streamlit interactive UI prototype
├── config.py                        # Centralized Pydantic application settings
├── main.py                          # FastAPI application backend entrypoint
├── requirements.txt                 # Python dependency specifications
├── data/
│   ├── index_chroma.py              # ChromaDB vector indexer for AdventureWorks2022
│   ├── create_database.sql          # DB initialization script
│   └── create_readonly_login.sql    # Security role script for rag_readonly login
├── services/
│   ├── embedding_service.py         # Local SentenceTransformer (BAAI/bge-base-en-v1.5)
│   ├── intent_router.py             # Dynamic query intent router (Structured vs Semantic)
│   ├── llm_client.py                # 4-tier Circuit Breaker LLM client
│   ├── nl2sql_service.py            # Universal schema reflection, contextual drill-downs & T-SQL generator
│   ├── session_manager.py           # Multi-turn conversational session history & context manager
│   ├── semantic_search_service.py   # ChromaDB vector search interface
│   ├── speech_to_text_service.py    # Faster-Whisper audio transcription engine
│   └── sql_guard.py                 # Code-level T-SQL safety validator & comment stripper
├── frontend/                        # React + Vite Data Studio
│   ├── src/components/DataGrid.jsx  # High-performance Data Studio Table with 1-click drill-downs
│   ├── src/components/SessionBreadcrumbs.jsx # Thread sequence tracker & step navigation
│   ├── src/components/QueryInput.jsx # Natural language input, voice STT & Follow-up mode switcher
│   ├── src/components/MetricsBar.jsx # Execution latency, intent badge & CSV export
│   ├── src/components/Navbar.jsx    # Widescreen header with Wide Mode toggle & API status
│   └── src/components/Sidebar.jsx   # Collapsible query history & categorized query presets
└── DB_integration.md                # Step-by-step database migration and embedding guide
```

---

## 9. Multi-Turn Session & Conversational Drill-Downs

The system supports multi-turn database exploration chains (e.g. *Query 1: "Detailed sales report of 2013"* ➔ *Query 2: "Drill down on product 794"*):

1. **Context-Aware Prompting**: Follow-up queries inject the parent query's SQL statement, schema context, and targeted row entities into the LLM prompt.
2. **Deterministic Row Resolution**: When a user clicks a row in the table (or refers to a row), the client passes the exact primary key entity (`selected_row_context`) in the request payload.
3. **Safety Guarantee**: Every follow-up query flows through the full LLM synthesis, `sql_guard` validation (comment stripping, keyword blacklists, single-statement enforcement), and executes via the restricted `rag_readonly` database role.
4. **Session Breadcrumb Navigation**: Users can track the query chain (`#1` ➔ `#2` ➔ `#3`), jump back to any previous turn, or click **"New Session"** to start a clean independent query.

---

## 10. Getting Started / Quick Run

```bash
# 1. Activate Virtual Environment
.\venv\Scripts\activate

# 2. Start FastAPI Backend (Port 8000)
uvicorn main:app --reload

# 3. Start React + Vite Data Studio (Port 5173)
cd frontend && npm run dev
```
