"""
LLM Client module providing Groq hosted inference via LangChain's ChatGroq interface.
Model: openai/gpt-oss-120b
"""

import logging
from typing import Optional
# pyrefly: ignore [missing-import]
from langchain_groq import ChatGroq
from config import settings

logger = logging.getLogger("llm_client")


def get_llm(temperature: float = 0.0, reasoning_effort: Optional[str] = None) -> ChatGroq:
    """Instantiate and return a ChatGroq client.
    
    Args:
        temperature: Sampling temperature (default 0.0 for deterministic classification/SQL).
        reasoning_effort: Reasoning effort tuning parameter (e.g. 'low', 'medium').
    """
    model_name = settings.GROQ_MODEL
    api_key = settings.GROQ_API_KEY

    extra_kwargs = {}
    if reasoning_effort or settings.LLM_REASONING_EFFORT:
        extra_kwargs["reasoning_effort"] = reasoning_effort or settings.LLM_REASONING_EFFORT

    logger.info(f"Initializing ChatGroq client (model={model_name}, temp={temperature})")
    
    return ChatGroq(
        groq_api_key=api_key if api_key else "placeholder_key",
        model_name=model_name,
        temperature=temperature,
        **extra_kwargs
    )
