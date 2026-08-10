"""
Embedding service using local sentence-transformers (BAAI/bge-base-en-v1.5).
Used for semantic vector indexing into Chroma.
"""

import logging
from typing import List
# pyrefly: ignore [missing-import]
from langchain_core.embeddings import Embeddings
from config import settings

logger = logging.getLogger("embedding_service")


class LocalEmbeddingService(Embeddings):
    """Local SentenceTransformer embedding wrapper."""

    def __init__(self, model_name: str = None):
        self.model_name = model_name or settings.EMBEDDING_MODEL_NAME
        self._model = None

    @property
    def model(self):
        if self._model is None:
            # pyrefly: ignore [missing-import]
            from sentence_transformers import SentenceTransformer
            logger.info(f"Loading SentenceTransformer model: {self.model_name}")
            self._model = SentenceTransformer(self.model_name)
        return self._model

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        embeddings = self.model.encode(texts, show_progress_bar=False)
        return embeddings.tolist()

    def embed_query(self, text: str) -> List[float]:
        embedding = self.model.encode(text, show_progress_bar=False)
        return embedding.tolist()
