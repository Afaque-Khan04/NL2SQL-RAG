"""
Services package containing RAG pipeline modules:
- llm_client: LangChain Groq interface
- embedding_service: Local sentence-transformers embeddings
- intent_router: Query classifier (structured vs semantic)
- nl2sql_service: LlamaIndex SQL query engine against SQL Server
- semantic_search_service: Chroma vector store query engine
- speech_to_text_service: faster-whisper STT transcriber
- sql_guard: Read-only SELECT validator
"""
