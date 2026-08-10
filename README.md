# Advanced RAG System

Natural language and voice query engine over structured business databases (SQL Server 2022) and qualitative product catalog embeddings (Chroma vector store).

## Architecture Overview

The system processes natural language queries (text or microphone recording) via a two-path architecture:

1. **Structured Path (NL2SQL):** Questions involving quantitative metrics, aggregations, date filtering, or table joins are routed to LlamaIndex + SQL Server 2022.
2. **Semantic Path (Vector Search):** Qualitative product feature or description queries are routed to local Chroma vector store powered by sentence-transformers (`BAAI/bge-base-en-v1.5`).

## Project Structure

```
AdvRAG/
├── api_models.py              # Pydantic API request/response models
├── config.py                  # Environment & connection settings
├── main.py                    # FastAPI application & route handlers
├── requirements.txt           # Python dependencies
├── README.md                  # Project overview and setup instructions
├── TECH_STACK.md               # Detailed technical stack specifications
├── IMPLEMENTATION_PLAN.md      # Phased build roadmap
├── PIPELINE_OVERVIEW.md        # Deep-dive architecture design
├── db/
│   ├── __init__.py
│   └── models.py               # SQLAlchemy ORM database models (regions, categories, products, sales)
├── data/
│   ├── create_database.sql     # SQL Server DB creation script
│   ├── bootstrap_schema.py     # Database table generation script
│   ├── seed_data.py            # Synthetic data generation script
│   └── create_readonly_login.sql # Read-only DB login creation script
├── services/
│   ├── __init__.py
│   ├── llm_client.py           # Groq ChatGroq LLM client wrapper
│   ├── embedding_service.py    # Local sentence-transformers embeddings
│   ├── intent_router.py        # LLM query intent classification
│   ├── nl2sql_service.py       # LlamaIndex SQL query engine
│   ├── semantic_search_service.py # Chroma vector search
│   ├── speech_to_text_service.py # faster-whisper STT transcriber
│   └── sql_guard.py            # Read-only SELECT validator
└── static/
    ├── index.html               # Demo Web UI
    └── recorder.js               # Browser MediaRecorder audio capture
```

## Quick Start

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure Database:**
   - Execute `data/create_database.sql` in SSMS.
   - Execute `data/create_readonly_login.sql` in SSMS.
   - Run schema generator:
     ```bash
     python data/bootstrap_schema.py
     ```
   - Seed synthetic data:
     ```bash
     python data/seed_data.py
     ```

3. **Run API Server:**
   ```bash
   uvicorn main:app --reload
   ```
