# Implementation Plan - Phased Build Roadmap

## Phase 0: Project Setup & Schema Definition (Completed)
- Environment configuration and `requirements.txt` update.
- SQLAlchemy 2.0 ORM schema implementation (`db/models.py`).
- Data scripts for creation, read-only login, and seeding (`data/`).

## Phase 1: Standalone NL2SQL Engine Verification
- Verify LlamaIndex `NLSQLTableQueryEngine` against SQL Server 2022.
- Test T-SQL dialect quirks and join generation across `regions`, `categories`, `products`, `sales`.
- Validate SQL Guard validation rules.

## Phase 2: Intent Router & Semantic Vector Search (Completed)
- Configured `.env` and `.env.example` with `GROQ_API_KEY` settings bound to `config.py`.
- Implemented `IntentRouter` using Groq `openai/gpt-oss-120b` with deterministic heuristic fallback.
- Created [data/index_chroma.py](file:///d:/Workspace/AdvRAG/data/index_chroma.py) and indexed product catalog into ChromaDB using `BAAI/bge-base-en-v1.5`.
- Verified classification accuracy and similarity search precision via [test_phase2.py](file:///d:/Workspace/AdvRAG/test_phase2.py).

## Phase 3: Speech-to-Text Integration (Completed)
- Integrated `faster-whisper` (`small` model) in `services/speech_to_text_service.py`.
- Wrapped audio transcription with `asyncio.to_thread` for non-blocking execution under FastAPI.
- Built `/transcribe` and `/query_audio` voice-to-RAG endpoints in `main.py`.
- Verified audio byte processing, transcription, intent routing, and answer synthesis via [test_phase3.py](file:///d:/Workspace/AdvRAG/test_phase3.py).

## Phase 4: FastAPI Backend Integration (Completed)
- Mounted static file directory and root HTML home route (`GET /`) serving demo Web UI.
- Implemented `/health`, `/query`, `/transcribe`, and `/query_audio` endpoints in `main.py`.
- Enforced input validation, error handling, CORS headers, and async thread execution.
- Verified all endpoints and error cases via automated suite [test_phase4.py](file:///d:/Workspace/AdvRAG/test_phase4.py).

## Phase 5: Streamlit Frontend & Voice Interface (Completed)
- Built interactive Streamlit Web UI in [app.py](file:///d:/Workspace/AdvRAG/app.py).
- Integrated Text input, pre-set example queries, live microphone recorder (`streamlit-mic-recorder`), and audio file upload (`WAV`, `MP3`, `WEBM`).
- Applied custom CSS styling (dark glassmorphism, responsive metric cards, colored intent badges for `STRUCTURED` / `SEMANTIC`, T-SQL syntax highlighting, and JSON result expanders).
- Connected UI to FastAPI backend endpoints (`/query`, `/query_audio`, `/health`).
