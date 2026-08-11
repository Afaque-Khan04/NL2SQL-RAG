# API & LLM Provider Configuration Guide

This guide explains how to extend the **Advanced RAG System** to support multiple LLM API providers—including **Groq**, **OpenRouter**, **NVIDIA NIM**, **OpenAI**, and **Local OpenAI-Compatible Endpoints** (vLLM, Ollama, LM Studio).

---

## 1. Multi-Provider Architecture Overview

The system abstracts LLM interactions using LangChain's unified chat model interfaces (`BaseChatModel`). By implementing a provider factory in `services/llm_client.py`, the rest of the application (`intent_router.py`, `nl2sql_service.py`, `main.py`) remains completely decoupled from provider-specific API details.

```
                         +--------------------------+
                         |       get_llm()          |
                         |  (services/llm_client)   |
                         +------------+-------------+
                                      |
         +-----------------+----------+----------+-----------------+
         |                 |                     |                 |
         v                 v                     v                 v
   +-----------+   +---------------+   +-------------------+   +---------------+
   | ChatGroq  |   | ChatOpenAI    |   | ChatOpenAI        |   | ChatOpenAI    |
   | (Groq)    |   | (OpenRouter)  |   | (NVIDIA NIM v1)   |   | (Local / vLLM)|
   +-----------+   +---------------+   +-------------------+   +---------------+
```

---

## 2. Supported API Providers & Configuration Matrix

| Provider | `LLM_PROVIDER` Value | Default Base URL | Example Models | Key API Header / Notes |
| :--- | :--- | :--- | :--- | :--- |
| **Groq** | `groq` | `https://api.groq.com/openai/v1` | `openai/gpt-oss-120b`<br>`llama-3.3-70b-versatile` | Native `ChatGroq` integration with `reasoning_effort` support. |
| **OpenRouter** | `openrouter` | `https://openrouter.ai/api/v1` | `meta-llama/llama-3.3-70b-instruct`<br>`deepseek/deepseek-r1` | Standard OpenAI endpoint requires `HTTP-Referer` & `X-Title` headers. |
| **NVIDIA NIM** | `nvidia_nim` | `https://integrate.api.nvidia.com/v1` | `meta/llama-3.3-70b-instruct`<br>`nvidia/llama-3.1-nemotron-70b-instruct` | OpenAI-compatible endpoint hosted on NVIDIA API Catalog. |
| **OpenAI** | `openai` | `https://api.openai.com/v1` | `gpt-4o`<br>`gpt-4o-mini` | Direct OpenAI API connection. |
| **Local / vLLM / Ollama** | `custom_openai` | e.g. `http://localhost:11434/v1` | `llama3.3`<br>`qwen2.5-coder` | Self-hosted local inference; API key can be set to `"dummy"`. |

---

## 3. Required Codebase Changes

### Change 1: Add `langchain-openai` to Dependencies

Update `requirements.txt` to include `langchain-openai`. This package provides `ChatOpenAI`, which natively handles OpenRouter, NVIDIA NIM, OpenAI, and local endpoints via `openai_api_base`.

Add line to `requirements.txt`:
```text
langchain-openai>=0.1.0
```

---

### Change 2: Update Environment Variables (`.env` and `.env.example`)

Add provider selection and multi-key support to `.env`:

```env
# -----------------------------------------------------------------------------
# LLM Provider Configuration
# Supported values: groq | openrouter | nvidia_nim | openai | custom_openai
# -----------------------------------------------------------------------------
LLM_PROVIDER=groq
LLM_MODEL=openai/gpt-oss-120b
LLM_REASONING_EFFORT=medium
LLM_BASE_URL=

# Generic API Key (overrides provider-specific keys if set)
LLM_API_KEY=

# Provider-Specific API Keys (fallbacks)
GROQ_API_KEY=gsk_your_groq_api_key_here
OPENROUTER_API_KEY=sk-or-v1-your_openrouter_key_here
NVIDIA_API_KEY=nvapi-your_nvidia_nim_key_here
OPENAI_API_KEY=sk-proj-your_openai_key_here
```

---

### Change 3: Update Settings Manager (`config.py`)

Enhance `config.py` to support provider settings and automatic API key resolution:

```python
class Settings(BaseSettings):
    ...
    # Unified LLM Settings
    LLM_PROVIDER: str = "groq"  # "groq", "openrouter", "nvidia_nim", "openai", "custom_openai"
    LLM_MODEL: str = "openai/gpt-oss-120b"
    LLM_REASONING_EFFORT: str = "medium"
    LLM_API_KEY: str = ""
    LLM_BASE_URL: str = ""

    # Legacy & Provider-Specific API Key Fallbacks
    GROQ_API_KEY: str = ""
    OPENROUTER_API_KEY: str = ""
    NVIDIA_API_KEY: str = ""
    OPENAI_API_KEY: str = ""
    GROQ_MODEL: str = "openai/gpt-oss-120b"

    @property
    def effective_llm_api_key(self) -> str:
        """Resolve API key based on LLM_PROVIDER or LLM_API_KEY override."""
        if self.LLM_API_KEY:
            return self.LLM_API_KEY

        provider = self.LLM_PROVIDER.lower()
        if provider == "groq":
            return self.GROQ_API_KEY or self.LLM_API_KEY
        elif provider == "openrouter":
            return self.OPENROUTER_API_KEY
        elif provider == "nvidia_nim":
            return self.NVIDIA_API_KEY
        elif provider == "openai":
            return self.OPENAI_API_KEY
        return self.LLM_API_KEY or "placeholder_key"
```

---

### Change 4: Refactor LLM Client Factory (`services/llm_client.py`)

Replace `services/llm_client.py` with a multi-provider factory using `ChatGroq` and `ChatOpenAI`:

```python
"""
LLM Client module providing multi-provider inference.
Supports: Groq, OpenRouter, NVIDIA NIM, OpenAI, and custom OpenAI-compatible endpoints.
"""

import logging
from typing import Optional
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_groq import ChatGroq
from langchain_openai import ChatOpenAI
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
        reasoning_effort: Reasoning effort tuning parameter (supported on select models/providers).
        provider: Override configured LLM provider.
        model: Override configured LLM model name.
    """
    selected_provider = (provider or settings.LLM_PROVIDER).lower()
    selected_model = model or settings.LLM_MODEL or settings.GROQ_MODEL
    api_key = settings.effective_llm_api_key

    logger.info(f"Initializing LLM Client (provider={selected_provider}, model={selected_model}, temp={temperature})")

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
            **extra_kwargs
        )

    # 2. OpenRouter Provider
    elif selected_provider == "openrouter":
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
        base_url = settings.LLM_BASE_URL or "https://integrate.api.nvidia.com/v1"
        return ChatOpenAI(
            api_key=api_key,
            base_url=base_url,
            model=selected_model,
            temperature=temperature
        )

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
```

---

## 4. Provider-Specific Setup Instructions

### Option A: OpenRouter Setup

1. Obtain an API key from [OpenRouter](https://openrouter.ai/keys).
2. Configure `.env`:
   ```env
   LLM_PROVIDER=openrouter
   LLM_MODEL=meta-llama/llama-3.3-70b-instruct
   OPENROUTER_API_KEY=sk-or-v1-your_openrouter_api_key
   ```
3. Test with `python test_groq.py` or run `python test_diverse_queries.py`.

---

### Option B: NVIDIA NIM Setup

1. Obtain an API key from [NVIDIA API Catalog](https://build.nvidia.com).
2. Configure `.env`:
   ```env
   LLM_PROVIDER=nvidia_nim
   LLM_MODEL=meta/llama-3.3-70b-instruct
   NVIDIA_API_KEY=nvapi-your_nvidia_api_key
   ```
3. For deep reasoning models on NVIDIA NIM, set `LLM_MODEL=nvidia/llama-3.1-nemotron-70b-instruct`.

---

### Option C: Local vLLM / Ollama Setup

1. Start Ollama locally with an OpenAI-compatible endpoint:
   ```bash
   ollama run llama3.3
   ```
2. Configure `.env`:
   ```env
   LLM_PROVIDER=custom_openai
   LLM_MODEL=llama3.3
   LLM_BASE_URL=http://localhost:11434/v1
   ```

---

## 5. Verification & Testing

After configuring your desired provider in `.env`, run the quick provider test:

```bash
python test_groq.py
```

Or execute the complete non-regression suite:

```bash
python test_diverse_queries.py
```
