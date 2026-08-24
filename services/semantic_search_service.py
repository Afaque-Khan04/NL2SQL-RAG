"""
Semantic Search Service: Interfaces with local Chroma vector store sidecar
using sentence-transformers embeddings (BAAI/bge-base-en-v1.5) for qualitative product queries.
Supports Sub-Query Decomposition for composite multi-entity queries.
"""

import re
import json
import logging
from typing import Any, Dict, List, Tuple
from config import settings
from services.embedding_service import LocalEmbeddingService
from services.llm_client import get_llm

logger = logging.getLogger("semantic_search_service")

SUBQUERY_DECOMPOSE_PROMPT = """You are a search query optimizer for a product catalog database.
Analyze the user's natural language query.
If the query asks for multiple distinct items, categories, or concepts (e.g., "best bike and best helmet", "compare gloves and tires"), decompose it into 2 or 3 focused, independent search phrases.
If the query is already about a single product or topic (e.g., "long distance touring bikes"), return just the original query.

User Query: "{query}"

Respond with ONLY a valid JSON array of strings (no explanation, no markdown fencing):
["sub-query 1", "sub-query 2"]"""


class SemanticSearchService:
    def __init__(self):
        self.embedding_service = LocalEmbeddingService()
        self._chroma_client = None
        self._collection = None
        self._llm = None

    @property
    def llm(self):
        if self._llm is None:
            self._llm = get_llm(temperature=0.0, reasoning_effort="low")
        return self._llm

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

    def decompose_query(self, query: str) -> List[str]:
        """Decompose composite/multi-entity queries into discrete sub-queries.
        Uses fast rule heuristics first, falling back to fast LLM decomposition.
        """
        clean_q = query.strip()
        clean_q = re.sub(r'[?.!]+$', '', clean_q).strip()

        # 1. Fast rule-based decomposition on explicit conjunctions
        split_pattern = r'\s+(?:and also|as well as|along with|and\s+the|and\s+a|and\s+an|and|&|plus)\s+'
        parts = re.split(split_pattern, clean_q, flags=re.IGNORECASE)

        if len(parts) > 1:
            # Extract adjective markers like "best", "top", "cheapest", "popular" from first part
            adj_match = re.search(
                r'\b(best|top|cheapest|most expensive|durable|lightweight|popular|ergonomic|affordable)\b',
                parts[0],
                re.IGNORECASE
            )
            adj = adj_match.group(0).strip() if adj_match else ""

            sub_queries = []
            for i, p in enumerate(parts):
                cleaned = re.sub(r'^(the|a|an)\s+', '', p.strip(), flags=re.IGNORECASE).strip()
                if not cleaned:
                    continue
                # Attach adjective if missing on subsequent parts (e.g. "best helmet")
                if i > 0 and adj and not re.search(r'\b' + re.escape(adj) + r'\b', cleaned, re.IGNORECASE):
                    sub_queries.append(f"{adj} {cleaned}")
                else:
                    sub_queries.append(cleaned)

            filtered = [sq for sq in sub_queries if len(sq) >= 2]
            if len(filtered) > 1:
                logger.info(f"Fast rule decomposed query '{query}' -> {filtered}")
                return filtered

        # 2. Check if query contains compare/versus pattern
        compare_match = re.match(r'^(?:compare|difference between)\s+(.+?)\s+(?:and|with|to|vs\.?|versus)\s+(.+)$', clean_q, re.IGNORECASE)
        if compare_match:
            sub_1 = compare_match.group(1).strip()
            sub_2 = compare_match.group(2).strip()
            if sub_1 and sub_2:
                logger.info(f"Compare pattern decomposed query '{query}' -> {[sub_1, sub_2]}")
                return [sub_1, sub_2]

        return [clean_q]

    def _execute_single_search(self, query_text: str, top_k: int) -> List[Dict[str, Any]]:
        """Perform raw cosine similarity search against Chroma for a single query string."""
        query_embedding = self.embedding_service.embed_query(query_text)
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

    def search(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """Perform semantic search with automatic sub-query decomposition for composite requests."""
        logger.info(f"Performing semantic search for: '{query}' (requested top_k={top_k})")

        sub_queries = self.decompose_query(query)

        # Single Query Path (Instant single vector search)
        if len(sub_queries) <= 1:
            return self._execute_single_search(sub_queries[0], top_k)

        # Composite Multi-Query Path
        logger.info(f"Executing composite multi-query retrieval across {len(sub_queries)} sub-queries: {sub_queries}")
        k_per_subquery = max(2, (top_k + len(sub_queries) - 1) // len(sub_queries))

        sub_results: List[List[Dict[str, Any]]] = []
        for sq in sub_queries:
            res = self._execute_single_search(sq, k_per_subquery)
            sub_results.append(res)

        # Balanced round-robin interleaving with deduplication
        interleaved_results: List[Dict[str, Any]] = []
        seen_ids = set()
        max_len = max(len(r) for r in sub_results) if sub_results else 0

        for i in range(max_len):
            for sub_list in sub_results:
                if i < len(sub_list):
                    item = sub_list[i]
                    meta = item.get("metadata", {})
                    # Deduplicate based on product_id or document text
                    unique_key = meta.get("product_id") or item.get("document")
                    if unique_key not in seen_ids:
                        seen_ids.add(unique_key)
                        interleaved_results.append(item)

        # Ensure we return at least top_k, or all interleaved results if multi-entity
        total_limit = max(top_k, len(sub_queries) * 2)
        final_results = interleaved_results[:total_limit]
        logger.info(f"Sub-query decomposition merged {len(final_results)} balanced records across {len(sub_queries)} categories.")
        return final_results

