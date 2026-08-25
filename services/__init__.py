"""
Services package containing RAG pipeline modules:
- llm_client: Multi-tier Circuit Breaker LLM inference client
- embedding_service: Local sentence-transformers embeddings (BAAI/bge-base-en-v1.5)
- intent_router: Query classifier (structured vs semantic)
- nl2sql_service: Universal dynamic schema reflection & T-SQL generator against SQL Server
- session_manager: Multi-turn conversational session history & entity context manager
- semantic_search_service: Chroma vector store query engine with Sub-Query Decomposition
- speech_to_text_service: faster-whisper STT audio transcription
- sql_guard: Read-only SELECT validator & defense-in-depth safety guard
"""
