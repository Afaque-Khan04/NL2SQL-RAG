"""
Semantic Search Service: Interfaces with local Chroma vector store sidecar
using sentence-transformers embeddings (BAAI/bge-base-en-v1.5) for qualitative product queries.
"""

import logging
from typing import Any, Dict, List
from config import settings
from services.embedding_service import LocalEmbeddingService

logger = logging.getLogger("semantic_search_service")


class SemanticSearchService:
    def __init__(self):
        self.embedding_service = LocalEmbeddingService()
        self._chroma_client = None
        self._collection = None

    @property
    def collection(self):
        if self._collection is None:
            # pyrefly: ignore [missing-import]
            import chromadb
            logger.info(f"Initializing ChromaDB client at: {settings.CHROMA_PERSIST_DIRECTORY}")
            self._chroma_client = chromadb.PersistentClient(path=settings.CHROMA_PERSIST_DIRECTORY)
            self._collection = self._chroma_client.get_or_create_collection(
                name=settings.CHROMA_COLLECTION_NAME,
                metadata={"hnsw:space": "cosine"}
            )
        return self._collection

    def search(self, query: str, top_k: int = 3) -> List[Dict[str, Any]]:
        """Perform cosine similarity search against Chroma product description collection."""
        logger.info(f"Performing semantic search for: '{query}' (top_k={top_k})")
        
        query_embedding = self.embedding_service.embed_query(query)
        
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=top_k
        )

        formatted_results = []
        if results and "documents" in results and results["documents"]:
            docs = results["documents"][0]
            metadatas = results["metadatas"][0] if "metadatas" in results else [{}] * len(docs)
            distances = results["distances"][0] if "distances" in results else [0.0] * len(docs)

            for doc, meta, dist in zip(docs, metadatas, distances):
                formatted_results.append({
                    "document": doc,
                    "metadata": meta,
                    "distance": dist
                })

        return formatted_results
