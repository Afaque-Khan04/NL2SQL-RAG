"""
Intent Router Service: Classifies natural language user queries as 'structured' vs 'semantic'.
Uses Groq LLM (openai/gpt-oss-120b) with low reasoning_effort for fast classification.
"""

import logging
from api_models import IntentType
from services.llm_client import get_llm

logger = logging.getLogger("intent_router")

ROUTER_PROMPT = """You are an expert query classification router for a enterprise business intelligence system.
Analyze the user query and classify it into exactly one of two categories:

1. 'structured': Choose this if the query requires precise calculations, aggregations (highest, total, average, sum, max, min, count), filtering by region/category/price/date, ordering, ranking, or relational table joins.
   Examples:
   - "Find me the product with the highest sales in the northern region"
   - "What was total revenue for electronics last month?"
   - "List top 5 products ordered by quantity sold"

2. 'semantic': Choose this if the query asks for conceptual, descriptive, qualitative similarity search, product features, or general unstructured descriptions.
   Examples:
   - "Tell me about noise-canceling headphones for travel"
   - "Which products are good for ergonomic home office setups?"
   - "Describe items with long battery life"

User Query: "{query}"

Respond with EXACTLY ONE word: either 'structured' or 'semantic'. Do not include any punctuation, quotes, or additional explanation."""


class IntentRouter:
    def __init__(self):
        self._llm = None

    @property
    def llm(self):
        if self._llm is None:
            self._llm = get_llm(temperature=0.0, reasoning_effort="low")
        return self._llm

    def _fallback_route(self, query: str) -> IntentType:
        """Rule-based keyword fallback when LLM API is unavailable."""
        q = query.lower()
        structured_keywords = [
            "highest", "lowest", "total", "revenue", "sales", "average", "sum",
            "count", "top", "bottom", "max", "min", "region", "category", "order by",
            "quantity", "price", "drill down", "drill-down", "drilldown", "drill into",
            "details of", "details for", "details on", "breakdown", "information on this",
            "information about this", "about this product", "about this row", "this entity"
        ]
        if any(kw in q for kw in structured_keywords):
            logger.info("Fallback classified intent: STRUCTURED")
            return IntentType.STRUCTURED
        else:
            logger.info("Fallback classified intent: SEMANTIC")
            return IntentType.SEMANTIC

    def route(self, query: str) -> IntentType:
        """Classify user query into structured or semantic intent using fast LLM classification."""
        logger.info(f"Routing intent for query: '{query}'")

        # Fast keyword check for obvious quantitative, aggregation, or drill-down queries
        q_lower = query.lower()
        strict_structured_markers = [
            "top ", "top-", "highest", "lowest", "total sales", "total revenue", "revenue in",
            "sum(", "count(", "order by", "most expensive", "cheapest", "how many", "quantity sold",
            "sales in 20", "orders placed", "list price", "total spent", "drill down", "drilldown",
            "drill-down", "drill into", "breakdown", "details of this", "details on this",
            "details for this", "details of product", "details for product", "information about this",
            "information on this", "about this product", "about this item"
        ]
        if any(marker in q_lower for marker in strict_structured_markers):
            logger.info("Classified intent via fast rule: STRUCTURED")
            return IntentType.STRUCTURED

        # Dynamic LLM-based routing
        prompt = ROUTER_PROMPT.format(query=query)
        try:
            response = self.llm.invoke(prompt)
            content = response.content.strip().lower()

            if "structured" in content:
                logger.info(f"LLM classified intent: STRUCTURED (response: '{content}')")
                return IntentType.STRUCTURED
            elif "semantic" in content:
                logger.info(f"LLM classified intent: SEMANTIC (response: '{content}')")
                return IntentType.SEMANTIC
            else:
                logger.warning(f"Unclear router output '{content}', using rule-based fallback")
                return self._fallback_route(query)
        except Exception as e:
            logger.warning(f"LLM intent routing unavailable ({e}). Using rule-based fallback router.")
            return self._fallback_route(query)
