"""
FastAPI application main entry point for Advanced RAG System (SQL-based) pipeline.
Wires together Intent Routing, NL2SQL, Semantic Vector Search, and Speech-to-Text.
"""

import asyncio
import time
import logging
# pyrefly: ignore [missing-import]
from fastapi import FastAPI, HTTPException, UploadFile, File
# pyrefly: ignore [missing-import]
from fastapi.middleware.cors import CORSMiddleware
# pyrefly: ignore [missing-import]
from fastapi.staticfiles import StaticFiles
# pyrefly: ignore [missing-import]
from fastapi.responses import FileResponse

from api_models import QueryRequest, QueryResponse, TranscribeResponse, AudioQueryResponse, HealthResponse, IntentType
from services.intent_router import IntentRouter
from services.nl2sql_service import NL2SQLService
from services.semantic_search_service import SemanticSearchService
from services.speech_to_text_service import SpeechToTextService
from services.llm_client import get_llm

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("main")

app = FastAPI(
    title="Advanced RAG System (SQL-based) API",
    description="Natural language and voice retrieval engine over SQL Server 2022 and Chroma vector store",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static folder for web UI assets
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/", include_in_schema=False)
async def serve_index():
    """Serve demo Web UI home page."""
    return FileResponse("static/index.html")


# Initialize service instances
intent_router = IntentRouter()
nl2sql_service = NL2SQLService()
semantic_search_service = SemanticSearchService()
stt_service = SpeechToTextService()
synthesis_llm = get_llm(temperature=0.3, reasoning_effort="low")


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint for API and service availability."""
    return HealthResponse(
        status="ok",
        database="AdventureWorks2022 (SQL Server 2022)",
        vector_store="configured (ChromaDB)"
    )


@app.post("/query", response_model=QueryResponse)
async def process_query(request: QueryRequest):
    """Process natural language query through intent router -> retrieval -> response synthesis."""
    start_time = time.time()
    query_str = request.query.strip()

    if not query_str:
        raise HTTPException(status_code=400, detail="Query string cannot be empty.")

    logger.info(f"Incoming query request: '{query_str}'")

    # 1. Route intent (non-blocking)
    try:
        intent = await asyncio.to_thread(intent_router.route, query_str)
    except Exception as e:
        logger.error(f"Intent routing error: {e}")
        raise HTTPException(status_code=500, detail=f"Intent routing failed: {str(e)}")

    generated_sql = None
    results = []

    # 2. Execute retrieval path (non-blocking)
    if intent == IntentType.STRUCTURED:
        try:
            generated_sql, results = await asyncio.to_thread(nl2sql_service.generate_and_execute, query_str)
        except Exception as e:
            logger.error(f"NL2SQL execution error: {e}")
            raise HTTPException(status_code=500, detail=f"Structured retrieval error: {str(e)}")
    else:
        # Dynamically determine top_k requested in query (default 5, capped at 20)
        import re
        top_k = 5
        top_match = re.search(r'\btop\s*(\d+)\b', query_str, re.IGNORECASE)
        if top_match:
            top_k = min(int(top_match.group(1)), 20)

        try:
            results = await asyncio.to_thread(semantic_search_service.search, query_str, top_k)
        except Exception as e:
            logger.error(f"Semantic search execution error: {e}")
            raise HTTPException(status_code=500, detail=f"Semantic retrieval error: {str(e)}")

    # 3. Synthesize natural language answer via Groq LLM (non-blocking)
    total_records = len(results)
    sample_data = results[:20] if total_records > 20 else results
    synthesis_prompt = (
        f"You are a helpful business intelligence assistant.\n"
        f"User Query: {query_str}\n"
        f"Total Retrieved Records Count: {total_records}\n"
        f"Retrieved Data ({intent.value} path, sample/top items): {sample_data}\n\n"
        f"Synthesis Rules:\n"
        f"1. Strictly maintain the exact ranking/sorting order present in the retrieved data (e.g. highest to lowest if DESC).\n"
        f"2. Summarize key insights clearly in plain language using markdown bullets or tables.\n"
        f"3. If total records > 10, highlight the top 10 items in your answer and explicitly state the total count (e.g., 'Showing top 10 out of {total_records} total records retrieved; full dataset viewable below').\n"
        f"4. Do NOT speculate or claim that an attribute (such as gender) is missing if the retrieved data is produced from a filtered SQL query. Trust the database query results.\n"
    )
    try:
        synthesis_response = await asyncio.to_thread(synthesis_llm.invoke, synthesis_prompt)
        answer = synthesis_response.content.strip()
    except Exception as e:
        logger.error(f"LLM synthesis error: {e}")
        raise HTTPException(status_code=500, detail=f"Response synthesis failed: {str(e)}")

    # Bounded UI results cap to prevent Streamlit MessageSizeError (max 200MB WebSocket payload limit)
    MAX_UI_RESULTS = 500
    display_results = results[:MAX_UI_RESULTS] if len(results) > MAX_UI_RESULTS else results

    elapsed_ms = (time.time() - start_time) * 1000.0

    return QueryResponse(
        query=query_str,
        intent=intent,
        generated_sql=generated_sql,
        results=display_results,
        answer=answer,
        execution_time_ms=round(elapsed_ms, 2)
    )


@app.post("/transcribe", response_model=TranscribeResponse)
async def transcribe_audio(file: UploadFile = File(...)):
    """Transcribe audio file (WAV/MP3/WEBM) into text via faster-whisper (non-blocking)."""
    try:
        audio_bytes = await file.read()
        if not audio_bytes:
            raise HTTPException(status_code=400, detail="Empty audio file provided.")
        text, lang, duration = await asyncio.to_thread(stt_service.transcribe_audio_bytes, audio_bytes)
        return TranscribeResponse(
            text=text,
            language=lang,
            duration=round(duration, 2)
        )
    except Exception as e:
        logger.error(f"Audio transcription error: {e}")
        raise HTTPException(status_code=500, detail=f"Audio transcription failed: {str(e)}")


@app.post("/query_audio", response_model=AudioQueryResponse)
async def process_audio_query(file: UploadFile = File(...)):
    """Integrated voice pipeline: Audio Upload -> STT -> Intent Routing -> Retrieval -> Groq Synthesis."""
    start_time = time.time()
    try:
        audio_bytes = await file.read()
        if not audio_bytes:
            raise HTTPException(status_code=400, detail="Empty audio file provided.")

        # 1. Transcribe audio to text asynchronously
        transcribed_text, lang, duration = await asyncio.to_thread(stt_service.transcribe_audio_bytes, audio_bytes)
        if not transcribed_text.strip():
            raise HTTPException(status_code=400, detail="No speech detected in audio file.")

        # 2. Execute natural language query pipeline
        query_req = QueryRequest(query=transcribed_text)
        query_resp = await process_query(query_req)

        elapsed_ms = (time.time() - start_time) * 1000.0

        return AudioQueryResponse(
            transcribed_text=transcribed_text,
            language=lang,
            audio_duration_seconds=round(duration, 2),
            intent=query_resp.intent,
            generated_sql=query_resp.generated_sql,
            results=query_resp.results,
            answer=query_resp.answer,
            execution_time_ms=round(elapsed_ms, 2)
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Voice query pipeline error: {e}")
        raise HTTPException(status_code=500, detail=f"Voice query processing failed: {str(e)}")


if __name__ == "__main__":
    # pyrefly: ignore [missing-import]
    import uvicorn
    from config import settings
    uvicorn.run("main:app", host=settings.API_HOST, port=settings.API_PORT, reload=True)
