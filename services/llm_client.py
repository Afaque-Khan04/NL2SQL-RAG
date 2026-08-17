"""
LLM Client module providing multi-provider inference with an intelligent, dynamic Circuit Breaker.
Supports: NVIDIA NIM, Groq, OpenRouter, Google Gemini, OpenAI, and local endpoints.

Key Capabilities:
- Dynamic cooldown tracking with 'Retry-After' header and error text parsing (15s - 60s).
- Multi-cause fallback triggers: 429 (Rate Limit), 404 (Model Not Found), 400 (Bad Request / Token Limit),
  503/502 (Service Outage), and connection timeouts.
- Zero-latency bypass: Skips providers currently in active cooldown so queries don't waste round-trips.
- Seamless automatic cascade across up to 4 provider tiers.
"""

import logging
import re
import time
from typing import Any, Dict, List, Optional, Tuple

# pyrefly: ignore [missing-import]
from langchain_core.language_models.chat_models import BaseChatModel
# pyrefly: ignore [missing-import]
from langchain_core.messages import BaseMessage
# pyrefly: ignore [missing-import]
from langchain_core.runnables import Runnable, RunnableConfig
# pyrefly: ignore [missing-import]
from langchain_groq import ChatGroq
from config import settings

logger = logging.getLogger("llm_client")

# Global health & cooldown tracker for all LLM providers
# Format: { provider_name: { "cooldown_until": float, "reason": str, "failure_count": int } }
_PROVIDER_HEALTH: Dict[str, Dict[str, Any]] = {}


def _parse_retry_after(error_str: str, default_seconds: float = 15.0) -> float:
    """Extract retry-after seconds from exception message or headers."""
    # Pattern 1: "retry after X seconds" or "retry-after: X" or "try again in X.Xs"
    match = re.search(r'(?:retry[\s_-]?after|try again in|wait)\s*:?\s*(\d+(?:\.\d+)?)\s*(?:s|sec|seconds)?', error_str, re.IGNORECASE)
    if match:
        try:
            val = float(match.group(1))
            return max(5.0, min(val, 120.0))  # Clamp between 5s and 120s
        except ValueError:
            pass
    return default_seconds


def _classify_error_and_cooldown(error: Exception) -> Tuple[float, str]:
    """Determine dynamic cooldown duration and category based on the exception."""
    err_msg = str(error).lower()
    
    # 1. Rate Limit (429)
    if "429" in err_msg or "too many requests" in err_msg or "rate limit" in err_msg or "quota" in err_msg:
        cd = _parse_retry_after(err_msg, default_seconds=15.0)
        return cd, f"Rate Limit 429 (cooldown: {cd:.1f}s)"

    # 2. Model Not Found / Deprecated (404)
    if "404" in err_msg or "model not found" in err_msg or "does not exist" in err_msg:
        return 300.0, "Model Not Found 404 (cooldown: 300s)"

    # 3. Bad Request / Context Too Large (400)
    if "400" in err_msg or "context_length_exceeded" in err_msg or "maximum context length" in err_msg:
        return 60.0, "Bad Request / Context Limit 400 (cooldown: 60s)"

    # 4. Service Unavailable / Gateway Error (500, 502, 503, 504)
    if any(code in err_msg for code in ["500", "502", "503", "504", "service unavailable", "overloaded", "bad gateway"]):
        return 30.0, "Service Unavailable 50x (cooldown: 30s)"

    # 5. Connection Error / Timeout
    if "timeout" in err_msg or "connection" in err_msg or "timed out" in err_msg:
        return 20.0, "Connection Timeout (cooldown: 20s)"

    # Default fallback cooldown
    return 15.0, f"General Error (cooldown: 15s): {str(error)[:60]}"


def _is_provider_available(provider_name: str) -> bool:
    """Check if provider is healthy or if its cooldown window has expired."""
    health = _PROVIDER_HEALTH.get(provider_name)
    if not health:
        return True
    
    now = time.time()
    if now < health["cooldown_until"]:
        remaining = health["cooldown_until"] - now
        logger.debug(f"Provider '{provider_name}' in active cooldown ({remaining:.1f}s remaining, reason: {health['reason']}). Bypassing.")
        return False
    
    # Cooldown has expired, allow probe request
    return True


def _record_provider_failure(provider_name: str, error: Exception):
    """Record failure and activate dynamic circuit-breaker cooldown."""
    cooldown_secs, reason = _classify_error_and_cooldown(error)
    now = time.time()
    
    health = _PROVIDER_HEALTH.get(provider_name, {"failure_count": 0})
    health["failure_count"] = health.get("failure_count", 0) + 1
    health["cooldown_until"] = now + cooldown_secs
    health["reason"] = reason
    _PROVIDER_HEALTH[provider_name] = health
    
    logger.warning(f"⚠️ Circuit Breaker Triggered for '{provider_name}': {reason}. Tripping cooldown for {cooldown_secs:.1f}s.")


def _record_provider_success(provider_name: str):
    """Clear failure counts on successful response."""
    if provider_name in _PROVIDER_HEALTH:
        _PROVIDER_HEALTH[provider_name]["failure_count"] = 0
        _PROVIDER_HEALTH[provider_name]["cooldown_until"] = 0.0


# ─── Individual Provider Factory Functions ───────────────────────────────────

def _get_nvidia_nim_llm(temperature: float = 0.0, model: Optional[str] = None) -> Optional[Tuple[str, BaseChatModel]]:
    api_key = settings.NVIDIA_API_KEY or (settings.LLM_API_KEY if settings.LLM_PROVIDER.lower() == "nvidia_nim" else None)
    if not api_key:
        return None
    try:
        # pyrefly: ignore [missing-import]
        from langchain_openai import ChatOpenAI
        base_url = settings.NVIDIA_URL or settings.LLM_BASE_URL or "https://integrate.api.nvidia.com/v1"
        nim_model = model or settings.NVIDIA_MODEL or "minimaxai/minimax-m3"
        return "nvidia_nim", ChatOpenAI(
            api_key=api_key,
            base_url=base_url,
            model=nim_model,
            temperature=temperature,
            max_retries=1
        )
    except Exception as e:
        logger.warning(f"Could not initialize NVIDIA NIM: {e}")
        return None


def _get_groq_llm(temperature: float = 0.0, reasoning_effort: Optional[str] = None, model: Optional[str] = None) -> Optional[Tuple[str, BaseChatModel]]:
    api_key = settings.GROQ_API_KEY or (settings.LLM_API_KEY if settings.LLM_PROVIDER.lower() == "groq" else None)
    if not api_key:
        return None
    
    extra_kwargs = {}
    effort = reasoning_effort or settings.LLM_REASONING_EFFORT
    if effort:
        extra_kwargs["reasoning_effort"] = effort

    groq_model = model or settings.GROQ_MODEL or "openai/gpt-oss-120b"
    return "groq", ChatGroq(
        groq_api_key=api_key,
        model_name=groq_model,
        temperature=temperature,
        max_retries=2,
        **extra_kwargs
    )


def _get_openrouter_llm(temperature: float = 0.0, model: Optional[str] = None) -> Optional[Tuple[str, BaseChatModel]]:
    api_key = settings.OPENROUTER_API_KEY or (settings.LLM_API_KEY if settings.LLM_PROVIDER.lower() == "openrouter" else None)
    if not api_key:
        return None
    try:
        # pyrefly: ignore [missing-import]
        from langchain_openai import ChatOpenAI
        base_url = settings.OPENROUTER_URL or settings.LLM_BASE_URL or "https://openrouter.ai/api/v1"
        or_model = model or settings.OPENROUTER_MODEL or "nvidia/nemotron-3-ultra-550b-a55b:free"
        return "openrouter", ChatOpenAI(
            api_key=api_key,
            base_url=base_url,
            model=or_model,
            temperature=temperature,
            max_retries=1,
            default_headers={
                "HTTP-Referer": "https://github.com/AdvRAG",
                "X-Title": "Advanced RAG POC"
            }
        )
    except Exception as e:
        logger.warning(f"Could not initialize OpenRouter: {e}")
        return None


def _get_gemini_llm(temperature: float = 0.0, model: Optional[str] = None) -> Optional[Tuple[str, BaseChatModel]]:
    api_key = getattr(settings, "GOOGLE_API_KEY", "") or (settings.LLM_API_KEY if settings.LLM_PROVIDER.lower() == "google" else None)
    if not api_key:
        return None
    try:
        # pyrefly: ignore [missing-import]
        from langchain_openai import ChatOpenAI
        # Use Google's OpenAI-compatible v1beta endpoint
        gemini_model = model or getattr(settings, "GEMINI_MODEL", "gemini-2.0-flash")
        return "google_gemini", ChatOpenAI(
            api_key=api_key,
            base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
            model=gemini_model,
            temperature=temperature,
            max_retries=1
        )
    except Exception as e:
        logger.warning(f"Could not initialize Google Gemini: {e}")
        return None


# ─── Dynamic Circuit Breaker LLM Wrapper ──────────────────────────────────────

class CircuitBreakerLLM(Runnable):
    """Dynamic multi-tier fallback LLM manager with per-provider circuit breaking."""
    
    def __init__(self, provider_chain: List[Tuple[str, BaseChatModel]]):
        self.provider_chain = provider_chain  # List of (provider_name, chat_model)
        
    def invoke(self, input: Any, config: Optional[RunnableConfig] = None, **kwargs: Any) -> Any:
        errors = []
        
        # 1. Filter providers: Try active (non-cooldown) providers first
        available_providers = [(name, model) for name, model in self.provider_chain if _is_provider_available(name)]
        
        # 2. If all providers are in cooldown, fall back to testing the entire chain as a last resort
        candidates = available_providers if available_providers else self.provider_chain
        
        for name, model in candidates:
            try:
                logger.info(f"Invoking LLM via provider: '{name}'")
                response = model.invoke(input, config=config, **kwargs)
                _record_provider_success(name)
                return response
            except Exception as e:
                _record_provider_failure(name, e)
                errors.append(f"[{name}]: {str(e)}")
                logger.warning(f"Provider '{name}' failed. Cascading to next fallback tier in chain...")
                continue
        
        # If all candidates fail, raise consolidated error
        err_summary = " | ".join(errors)
        raise RuntimeError(f"All LLM providers in fallback chain failed. Errors: {err_summary}")


def get_llm(
    temperature: float = 0.0,
    reasoning_effort: Optional[str] = None,
    provider: Optional[str] = None,
    model: Optional[str] = None
) -> BaseChatModel:
    """Instantiate and return a CircuitBreakerLLM with dynamic cooldown and multi-provider fallbacks.
    
    Args:
        temperature: Sampling temperature (default 0.0 for deterministic classification/SQL).
        reasoning_effort: Reasoning effort tuning parameter (e.g. 'low', 'medium').
        provider: Override configured LLM provider.
        model: Override configured LLM model name.
    """
    selected_provider = (provider or settings.LLM_PROVIDER).lower()
    selected_model = model or settings.LLM_MODEL or settings.GROQ_MODEL
    api_key = settings.effective_llm_api_key

    # Automatic provider detection based on API Key prefix
    if selected_provider == "groq" and api_key:
        if api_key.startswith("sk-or-v1-"):
            selected_provider = "openrouter"
        elif api_key.startswith("nvapi-"):
            selected_provider = "nvidia_nim"
        elif api_key.startswith("AQ.") or api_key.startswith("AIza"):
            selected_provider = "google"

    logger.info(f"Configuring Circuit Breaker LLM (Primary Provider: '{selected_provider}', Model: '{selected_model}')")

    # Build prioritized provider instances
    chain: List[Tuple[str, BaseChatModel]] = []
    
    # 1. Add primary provider
    if selected_provider == "nvidia_nim":
        primary = _get_nvidia_nim_llm(temperature=temperature, model=selected_model)
        if primary: chain.append(primary)
    elif selected_provider == "groq":
        primary = _get_groq_llm(temperature=temperature, reasoning_effort=reasoning_effort, model=selected_model)
        if primary: chain.append(primary)
    elif selected_provider == "openrouter":
        primary = _get_openrouter_llm(temperature=temperature, model=selected_model)
        if primary: chain.append(primary)
    elif selected_provider in ["google", "gemini"]:
        primary = _get_gemini_llm(temperature=temperature, model=selected_model)
        if primary: chain.append(primary)

    # 2. Add remaining available fallbacks in priority order
    for getter in [_get_groq_llm, _get_openrouter_llm, _get_nvidia_nim_llm, _get_gemini_llm]:
        # pyrefly: ignore [unexpected-keyword]
        cand = getter(temperature=temperature) if getter != _get_groq_llm else getter(temperature=temperature, reasoning_effort=reasoning_effort)
        if cand and cand[0] not in [c[0] for c in chain]:
            chain.append(cand)

    if not chain:
        raise RuntimeError("No valid LLM providers could be configured. Please check your API keys in .env.")

    logger.info(f"Circuit Breaker initialized with {len(chain)} active tier(s): {[c[0] for c in chain]}")
    return CircuitBreakerLLM(chain)
