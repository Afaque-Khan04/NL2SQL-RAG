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
        self.llm = get_llm(temperature=0.0, reasoning_effort="low")

    def route(self, query: str) -> IntentType:
        """Classify user query into structured or semantic intent."""
        logger.info(f"Routing intent for query: '{query}'")
        
        prompt = ROUTER_PROMPT.format(query=query)
        response = self.llm.invoke(prompt)
        content = response.content.strip().lower()

        if "structured" in content:
            logger.info("Classified intent: STRUCTURED")
            return IntentType.STRUCTURED
        elif "semantic" in content:
            logger.info("Classified intent: SEMANTIC")
            return IntentType.SEMANTIC
        else:
            # Fallback to structured if ambiguous
            logger.warning(f"Unclear router output '{content}', defaulting to STRUCTURED")
            return IntentType.STRUCTURED
