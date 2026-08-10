# Project Structure

advanced\_rag\_poc/

├── api\_models.py              \# Pydantic API request/response models

├── config.py                  \# Settings — SQL Server conn string, Groq, embeddings, whisper

├── main.py                    \# FastAPI app — ⚠️ STALE, still Postgres/Ollama wiring

├── requirements.txt           \# Up to date — SQL Server / Groq / LangChain / LlamaIndex stack

├── README.md

├── TECH\_STACK.md               \# Full technology list with use notes

├── IMPLEMENTATION\_PLAN.md      \# Phased build plan

├── PIPELINE\_OVERVIEW.md        \# Architecture goal and design rationale

│

├── db/

│   ├── \_\_init\_\_.py

│   └── models.py               \# SQLAlchemy ORM — regions, categories, products, sales

│                                \#   (source of truth for the schema; distinct from

│                                \#    api\_models.py above)

│

├── data/

│   ├── create\_database.sql     \# Run in SSMS — creates the empty database

│   ├── bootstrap\_schema.py     \# Creates tables from db/models.py

│   ├── seed\_data.py            \# Seeds synthetic regions/categories/products/sales

│   └── create\_readonly\_login.sql  \# DB-level read-only login for the NL2SQL path

│

├── services/                   \# ⚠️ ALL STALE — Phase 0 versions, built against

│   ├── llm\_client.py           \#   Postgres \+ Ollama, predate the Groq/LangChain/

│   ├── embedding\_service.py    \#   LlamaIndex/Chroma decisions. Rebuild in Phase 1\.

│   ├── intent\_router.py

│   ├── nl2sql\_service.py

│   ├── semantic\_search\_service.py

│   ├── speech\_to\_text\_service.py

│   └── sql\_guard.py            \#   Logic itself (read-only validation) still holds —

│                                \#   just needs rewiring to the new LLM/DB clients.

│

└── static/

    ├── index.html               \# Working demo page (superseded by Streamlit UI, Phase 5\)

    └── recorder.js               \# Working browser MediaRecorder capture

## What's actually current vs. pending

**Current and correct as of this point in the build:**

- `config.py`, `requirements.txt` — reflect the SQL Server / Groq / no-Docker stack  
- `db/models.py` and everything in `data/` — the normalized schema and seeding  
- `api_models.py` — API contract, unaffected by the backend rewrite still to come

**Stale — written against the earlier Postgres \+ Ollama iteration, not yet updated:**

- `main.py` and every file in `services/` — these still import `asyncpg`, call Ollama's HTTP API directly, and reference the old flat `products` table. This is intentional debt, not an oversight — Phase 1 (LlamaIndex \+ SQLAlchemy \+ pyodbc \+ Groq) rewrites these from the current normalized schema outward, rather than patching them forward piecemeal.  
- `static/` — functional as a plain HTML/JS demo, but Phase 5 replaces this with the Streamlit UI. Worth keeping until the Streamlit version is proven, as a working reference for how the recording flow behaves.

One naming note: `api_models.py` (root) and `db/models.py` were both plausibly named `models.py` — renamed the root one to avoid the collision and the confusion of two same-named files describing two unrelated things (API shapes vs. table structure).  
