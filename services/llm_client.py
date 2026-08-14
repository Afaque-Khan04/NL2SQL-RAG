"""
LLM Client module providing multi-provider inference via LangChain interfaces.
Supports: NVIDIA NIM, Groq, OpenRouter, OpenAI, and custom OpenAI-compatible endpoints.
Includes key-prefix auto-detection and multi-tier automatic fallback chaining.
"""

import logging
from typing import List, Optional
# pyrefly: ignore [missing-import]
from langchain_core.language_models.chat_models import BaseChatModel
# pyrefly: ignore [missing-import]
from langchain_groq import ChatGroq
from config import settings

logger = logging.getLogger("llm_client")


def _get_groq_llm(temperature: float = 0.0, reasoning_effort: Optional[str] = None) -> Optional[BaseChatModel]:
    """Instantiate Groq ChatModel if GROQ_API_KEY is available."""
    api_key = settings.GROQ_API_KEY or (settings.LLM_API_KEY if settings.LLM_PROVIDER.lower() == "groq" else None)
    if not api_key:
        return None
    
    extra_kwargs = {}
    effort = reasoning_effort or settings.LLM_REASONING_EFFORT
    if effort:
        extra_kwargs["reasoning_effort"] = effort

    return ChatGroq(
        groq_api_key=api_key,
        model_name=settings.GROQ_MODEL or "openai/gpt-oss-120b",
        temperature=temperature,
        max_retries=3,
        **extra_kwargs
    )


def _get_openrouter_llm(temperature: float = 0.0, model: Optional[str] = None) -> Optional[BaseChatModel]:
    """Instantiate OpenRouter ChatModel if OPENROUTER_API_KEY is available."""
    api_key = settings.OPENROUTER_API_KEY or (settings.LLM_API_KEY if settings.LLM_PROVIDER.lower() == "openrouter" else None)
    if not api_key:
        return None
    try:
        from langchain_openai import ChatOpenAI
        base_url = settings.OPENROUTER_URL or settings.LLM_BASE_URL or "https://openrouter.ai/api/v1"
        or_model = model or settings.OPENROUTER_MODEL or "nvidia/nemotron-3-ultra-550b-a55b:free"
        return ChatOpenAI(
            api_key=api_key,
            base_url=base_url,
            model=or_model,
            temperature=temperature,
            max_retries=2,
            default_headers={
                "HTTP-Referer": "https://github.com/AdvRAG",
                "X-Title": "Advanced RAG POC"
            }
        )
    except Exception as e:
        logger.warning(f"Could not initialize OpenRouter fallback: {e}")
        return None


def _get_nvidia_nim_llm(temperature: float = 0.0, model: Optional[str] = None) -> Optional[BaseChatModel]:
    """Instantiate NVIDIA NIM ChatModel if NVIDIA_API_KEY is available."""
    api_key = settings.NVIDIA_API_KEY or (settings.LLM_API_KEY if settings.LLM_PROVIDER.lower() == "nvidia_nim" else None)
    if not api_key:
        return None
    try:
        from langchain_openai import ChatOpenAI
        base_url = settings.NVIDIA_URL or settings.LLM_BASE_URL or "https://integrate.api.nvidia.com/v1"
        nim_model = model or settings.NVIDIA_MODEL or "minimaxai/minimax-m3"
        return ChatOpenAI(
            api_key=api_key,
            base_url=base_url,
            model=nim_model,
            temperature=temperature,
            max_retries=1
        )
    except Exception as e:
        logger.warning(f"Could not initialize NVIDIA NIM: {e}")
        return None


def get_llm(
    temperature: float = 0.0,
    reasoning_effort: Optional[str] = None,
    provider: Optional[str] = None,
    model: Optional[str] = None
) -> BaseChatModel:
    """Instantiate and return a LangChain chat model with multi-tier automatic fallback.
    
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

    logger.info(f"Initializing LLM client (primary provider={selected_provider}, model={selected_model}, temp={temperature})")

    # Build primary LLM and ordered fallback chain
    primary_llm: Optional[BaseChatModel] = None
    fallback_chain: List[BaseChatModel] = []

    # 1. Primary: NVIDIA NIM
    if selected_provider == "nvidia_nim":
        primary_llm = _get_nvidia_nim_llm(temperature=temperature, model=selected_model)
        # Tier-1 Fallback: Groq (high speed, daily quota)
        groq_fb = _get_groq_llm(temperature=temperature, reasoning_effort=reasoning_effort)
        if groq_fb:
            fallback_chain.append(groq_fb)
        # Tier-2 Fallback: OpenRouter (Nemotron / Laguna / Llama)
        openrouter_fb = _get_openrouter_llm(temperature=temperature)
        if openrouter_fb:
            fallback_chain.append(openrouter_fb)

    # 2. Primary: OpenRouter
    elif selected_provider == "openrouter":
        primary_llm = _get_openrouter_llm(temperature=temperature, model=selected_model)
        # Tier-1 Fallback: Groq
        groq_fb = _get_groq_llm(temperature=temperature, reasoning_effort=reasoning_effort)
        if groq_fb:
            fallback_chain.append(groq_fb)
        # Tier-2 Fallback: NVIDIA NIM
        nim_fb = _get_nvidia_nim_llm(temperature=temperature)
        if nim_fb:
            fallback_chain.append(nim_fb)

    # 3. Primary: Groq
    elif selected_provider == "groq":
        primary_llm = _get_groq_llm(temperature=temperature, reasoning_effort=reasoning_effort)
        # Tier-1 Fallback: NVIDIA NIM
        nim_fb = _get_nvidia_nim_llm(temperature=temperature)
        if nim_fb:
            fallback_chain.append(nim_fb)
        # Tier-2 Fallback: OpenRouter
        openrouter_fb = _get_openrouter_llm(temperature=temperature)
        if openrouter_fb:
            fallback_chain.append(openrouter_fb)

    # 4. Standard OpenAI
    elif selected_provider == "openai":
        from langchain_openai import ChatOpenAI
        primary_llm = ChatOpenAI(api_key=api_key, model=selected_model, temperature=temperature)

    # 5. Custom / Local OpenAI-Compatible Provider
    elif selected_provider in ["custom_openai", "local", "vllm"]:
        from langchain_openai import ChatOpenAI
        base_url = settings.LLM_BASE_URL or "http://localhost:11434/v1"
        primary_llm = ChatOpenAI(api_key=api_key if api_key else "dummy_key", base_url=base_url, model=selected_model, temperature=temperature)

    else:
        raise ValueError(f"Unsupported LLM provider '{selected_provider}'. Supported: groq, openrouter, nvidia_nim, openai, custom_openai")

    if primary_llm is None:
        raise RuntimeError(f"Failed to initialize primary LLM provider '{selected_provider}'. Check your API keys and configuration.")

    if fallback_chain:
        logger.info(f"Attached {len(fallback_chain)} fallback tier(s) to primary provider '{selected_provider}'.")
        return primary_llm.with_fallbacks(fallback_chain)

    return primary_llm
