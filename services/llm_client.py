"""
LLM Client module providing multi-provider inference via LangChain interfaces.
Supports: Groq, OpenRouter, NVIDIA NIM, OpenAI, and custom OpenAI-compatible endpoints.
Includes key-prefix auto-detection for seamless switching.
"""

import logging
from typing import Optional
# pyrefly: ignore [missing-import]
from langchain_core.language_models.chat_models import BaseChatModel
# pyrefly: ignore [missing-import]
from langchain_groq import ChatGroq
from config import settings

logger = logging.getLogger("llm_client")


def get_llm(
    temperature: float = 0.0,
    reasoning_effort: Optional[str] = None,
    provider: Optional[str] = None,
    model: Optional[str] = None
) -> BaseChatModel:
    """Instantiate and return a LangChain chat model based on configured provider.
    
    Args:
        temperature: Sampling temperature (default 0.0 for deterministic classification/SQL).
        reasoning_effort: Reasoning effort tuning parameter (e.g. 'low', 'medium').
        provider: Override configured LLM provider.
        model: Override configured LLM model name.
    """
    selected_provider = (provider or settings.LLM_PROVIDER).lower()
    selected_model = model or settings.LLM_MODEL or settings.GROQ_MODEL
    api_key = settings.effective_llm_api_key

    # Automatic provider detection based on API Key prefix if default 'groq' is set
    if selected_provider == "groq" and api_key:
        if api_key.startswith("sk-or-v1-"):
            logger.info("Detected OpenRouter API key (sk-or-v1-...). Auto-switching provider to 'openrouter'.")
            selected_provider = "openrouter"
        elif api_key.startswith("nvapi-"):
            logger.info("Detected NVIDIA NIM API key (nvapi-...). Auto-switching provider to 'nvidia_nim'.")
            selected_provider = "nvidia_nim"

    logger.info(f"Initializing LLM client (provider={selected_provider}, model={selected_model}, temp={temperature})")

    # 1. Groq Provider
    if selected_provider == "groq":
        extra_kwargs = {}
        effort = reasoning_effort or settings.LLM_REASONING_EFFORT
        if effort:
            extra_kwargs["reasoning_effort"] = effort

        return ChatGroq(
            groq_api_key=api_key if api_key else "placeholder_key",
            model_name=selected_model,
            temperature=temperature,
            max_retries=5,
            **extra_kwargs
        )

    # For OpenAI-compatible providers (OpenRouter, NVIDIA NIM, OpenAI, Custom), lazy import ChatOpenAI
    try:
        # pyrefly: ignore [missing-import]
        from langchain_openai import ChatOpenAI
    except ImportError:
        logger.warning("langchain-openai not installed, attempting fallback to ChatGroq if provider is Groq")
        if selected_provider != "groq":
            raise ImportError("Please install `langchain-openai` to use OpenRouter, NVIDIA NIM, or OpenAI providers.")

    # 2. OpenRouter Provider
    if selected_provider == "openrouter":
        base_url = settings.LLM_BASE_URL or "https://openrouter.ai/api/v1"
        return ChatOpenAI(
            api_key=api_key,
            base_url=base_url,
            model=selected_model,
            temperature=temperature,
            default_headers={
                "HTTP-Referer": "https://github.com/AdvRAG",
                "X-Title": "Advanced RAG POC"
            }
        )

    # 3. NVIDIA NIM Provider
    elif selected_provider == "nvidia_nim":
        base_url = settings.LLM_BASE_URL or getattr(settings, "NVIDIA_URL", None) or "https://integrate.api.nvidia.com/v1"
        nim_model = model or getattr(settings, "NVIDIA_MODEL", None) or settings.LLM_MODEL or "minimaxai/minimax-m3"
        primary_llm = ChatOpenAI(
            api_key=api_key,
            base_url=base_url,
            model=nim_model,
            temperature=temperature,
            max_retries=1
        )
        
        # Attach automatic fallback to Groq if Groq API key is present (handles 429 rate limits gracefully)
        if settings.GROQ_API_KEY:
            fallback_llm = ChatGroq(
                groq_api_key=settings.GROQ_API_KEY,
                model_name=settings.GROQ_MODEL or "openai/gpt-oss-120b",
                temperature=temperature,
                max_retries=3
            )
            logger.info("Configured NVIDIA NIM with automatic Groq fallback for 429 rate limit protection.")
            return primary_llm.with_fallbacks([fallback_llm])
        
        return primary_llm

    # 4. Standard OpenAI Provider
    elif selected_provider == "openai":
        return ChatOpenAI(
            api_key=api_key,
            model=selected_model,
            temperature=temperature
        )

    # 5. Custom / Local OpenAI-Compatible Provider (vLLM, Ollama, LM Studio)
    elif selected_provider in ["custom_openai", "local", "vllm"]:
        base_url = settings.LLM_BASE_URL or "http://localhost:11434/v1"
        return ChatOpenAI(
            api_key=api_key if api_key else "dummy_key",
            base_url=base_url,
            model=selected_model,
            temperature=temperature
        )

    else:
        raise ValueError(
            f"Unsupported LLM provider '{selected_provider}'. "
            f"Supported providers: groq, openrouter, nvidia_nim, openai, custom_openai"
        )
