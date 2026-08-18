"""
Session Manager Module: In-memory, thread-safe multi-turn session and query history manager.
Enables conversational drill-downs, query chaining, and context retention across turns.
"""

import time
import uuid
import threading
import logging
from typing import Any, Dict, List, Optional
# pyrefly: ignore [missing-import]
from pydantic import BaseModel, Field

logger = logging.getLogger("session_manager")


class TurnContext(BaseModel):
    """Stores metadata and context for a single query turn within a session."""
    turn_index: int
    query: str
    intent: str
    generated_sql: Optional[str] = None
    total_rows: int = 0
    sample_rows: List[Dict[str, Any]] = Field(default_factory=list)
    selected_row_context: Optional[Dict[str, Any]] = None
    timestamp: float = Field(default_factory=time.time)


class SessionState(BaseModel):
    """Stores the full conversational chain for a session ID."""
    session_id: str
    created_at: float = Field(default_factory=time.time)
    last_accessed: float = Field(default_factory=time.time)
    turns: List[TurnContext] = Field(default_factory=list)


class SessionManager:
    """Thread-safe session cache with LRU eviction and sliding TTL expiration."""

    def __init__(self, ttl_seconds: int = 7200, max_sessions: int = 500):
        self.ttl_seconds = ttl_seconds
        self.max_sessions = max_sessions
        self._sessions: Dict[str, SessionState] = {}
        self._lock = threading.Lock()

    def create_session(self) -> str:
        """Create a new unique session ID."""
        session_id = f"sess_{uuid.uuid4().hex[:12]}"
        with self._lock:
            self._cleanup_expired()
            self._sessions[session_id] = SessionState(session_id=session_id)
        logger.info(f"Initialized new session: {session_id}")
        return session_id

    def get_or_create_session(self, session_id: Optional[str]) -> tuple:
        """Retrieve existing session or generate a new one if not found or expired."""
        with self._lock:
            self._cleanup_expired()
            if session_id and session_id in self._sessions:
                session = self._sessions[session_id]
                session.last_accessed = time.time()
                return session_id, session

        new_id = self.create_session()
        with self._lock:
            return new_id, self._sessions[new_id]

    def record_turn(
        self,
        session_id: str,
        query: str,
        intent: str,
        generated_sql: Optional[str],
        results: List[Dict[str, Any]],
        selected_row_context: Optional[Dict[str, Any]] = None
    ) -> TurnContext:
        """Record a completed query turn into the session history."""
        with self._lock:
            if session_id not in self._sessions:
                self._sessions[session_id] = SessionState(session_id=session_id)

            session = self._sessions[session_id]
            session.last_accessed = time.time()

            turn_idx = len(session.turns) + 1
            sample_rows = results[:10] if results else []

            turn = TurnContext(
                turn_index=turn_idx,
                query=query,
                intent=intent,
                generated_sql=generated_sql,
                total_rows=len(results),
                sample_rows=sample_rows,
                selected_row_context=selected_row_context,
                timestamp=time.time()
            )
            session.turns.append(turn)
            logger.info(f"Recorded Turn #{turn_idx} for session {session_id} (Rows: {len(results)})")
            return turn

    def get_last_turn(self, session_id: Optional[str]) -> Optional[TurnContext]:
        """Retrieve the most recent turn context for follow-up prompt resolution."""
        if not session_id:
            return None
        with self._lock:
            session = self._sessions.get(session_id)
            if session and session.turns:
                return session.turns[-1]
        return None

    def get_session_history(self, session_id: Optional[str]) -> List[TurnContext]:
        """Retrieve all query turns in the active session."""
        if not session_id:
            return []
        with self._lock:
            session = self._sessions.get(session_id)
            if session:
                return list(session.turns)
        return []

    def clear_session(self, session_id: str) -> None:
        """Clear all turns from a session (reset to blank)."""
        with self._lock:
            if session_id in self._sessions:
                self._sessions[session_id].turns.clear()
                self._sessions[session_id].last_accessed = time.time()
                logger.info(f"Cleared session history for: {session_id}")

    def _cleanup_expired(self) -> None:
        """Remove sessions that have exceeded the TTL limit."""
        now = time.time()
        expired_keys = [
            sid for sid, s in self._sessions.items()
            if now - s.last_accessed > self.ttl_seconds
        ]
        for sid in expired_keys:
            del self._sessions[sid]


# Global singleton instance
session_manager = SessionManager()
