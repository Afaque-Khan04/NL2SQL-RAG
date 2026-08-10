# Implementation Plan - Phased Build Roadmap

## Phase 0: Project Setup & Schema Definition (Completed)
- Environment configuration and `requirements.txt` update.
- SQLAlchemy 2.0 ORM schema implementation (`db/models.py`).
- Data scripts for creation, read-only login, and seeding (`data/`).

## Phase 1: Standalone NL2SQL Engine Verification
- Verify LlamaIndex `NLSQLTableQueryEngine` against SQL Server 2022.
- Test T-SQL dialect quirks and join generation across `regions`, `categories`, `products`, `sales`.
- Validate SQL Guard validation rules.

## Phase 2: Intent Router & Semantic Vector Search
- Implement and benchmark `IntentRouter` using Groq `openai/gpt-oss-120b`.
- Index product descriptions into Chroma using `BAAI/bge-base-en-v1.5`.

## Phase 3: Speech-to-Text Integration
- Wire `faster-whisper` (`small` model) for audio byte transcription.

## Phase 4: FastAPI Backend Integration
- Wire `/query`, `/transcribe`, and `/health` endpoints in `main.py`.

## Phase 5: Streamlit Frontend & Voice Interface
- Implement Streamlit UI with `streamlit-mic-recorder` component.
