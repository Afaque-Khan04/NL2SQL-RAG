# Technical Stack Specifications

| Layer | Component | Choice | Justification / Notes |
| :--- | :--- | :--- | :--- |
| **LLM Provider** | Groq Hosted API | Free tier hosted inference with low latency |
| **LLM Model** | `openai/gpt-oss-120b` | High capability reasoning model for NL2SQL and query routing |
| **Orchestration** | LangChain (`langchain-groq`) | Provider-agnostic ChatGroq LLM wrapper |
| **NL2SQL Engine** | LlamaIndex (`NLSQLTableQueryEngine`) | Schema introspection and SQL generation |
| **Database** | SQL Server 2022 (Developer Edition) | System of record for normalized relational data |
| **DB Driver** | SQLAlchemy 2.0 + pyodbc | Synchronous ORM and ODBC driver |
| **Vector Store** | Chroma | Local, embeddable vector database for qualitative search |
| **Embeddings** | sentence-transformers (`BAAI/bge-base-en-v1.5`) | Local HuggingFace embedding model |
| **Speech-to-Text** | faster-whisper (`small`) | Local Whisper execution with bundled PyAV |
| **Web Server** | FastAPI + Uvicorn | Async Python API framework |
| **Frontend** | Streamlit / HTML5 MediaRecorder | Interactive web and voice UI |
