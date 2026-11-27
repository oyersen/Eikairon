"""Pluggable LLM providers (Ollama, OpenAI, Anthropic Claude) for SDXL prompt enhancement."""

import logging
from typing import Protocol

import httpx

from social_studio.config import (
    ANTHROPIC_API_KEY,
    ANTHROPIC_MODEL,
    OLLAMA_MODEL,
    OLLAMA_URL,
    OPENAI_API_KEY,
    OPENAI_MODEL,
)
from social_studio.secrets_store import get_secret

logger = logging.getLogger(__name__)

SYSTEM_INSTRUCTION = (
    "You are an expert commercial photographer and Midjourney/SDXL prompt engineer. "
    "The input may contain Turkish or non-English words. ALWAYS translate every concept "
    "into accurate English first, then rewrite the prompt into a vivid, cohesive English SDXL "
    "prompt with rich lighting, surface textures, camera angle, depth of field, and atmosphere. "
    "Return ONLY the final comma-separated English prompt, no explanations or quotes."
)


def _clean_llm_prompt(text: str) -> str:
    cleaned = " ".join(text.strip().splitlines()).strip()
    for prefix in ("Base prompt:", "Prompt:", "Final prompt:", "SDXL prompt:"):
        if cleaned.lower().startswith(prefix.lower()):
            cleaned = cleaned[len(prefix) :].strip()
    return cleaned.strip('"').strip("'").strip()


class PromptEnhancerProvider(Protocol):
    async def enhance(self, base_prompt: str) -> str: ...


class OllamaProvider:
    def __init__(self, base_url: str = OLLAMA_URL, model: str = OLLAMA_MODEL) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model

    async def enhance(self, base_prompt: str) -> str:
        payload = {
            "model": self.model,
            "prompt": f"{SYSTEM_INSTRUCTION}\n\nBase prompt: {base_prompt}",
            "stream": False,
            "keep_alive": 0,
        }
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(f"{self.base_url}/api/generate", json=payload)
            resp.raise_for_status()
            return _clean_llm_prompt(str(resp.json()["response"]))


class OpenAIProvider:
    def __init__(self, api_key: str = OPENAI_API_KEY, model: str = OPENAI_MODEL) -> None:
        self.api_key = api_key
        self.model = model

    async def enhance(self, base_prompt: str) -> str:
        if not self.api_key:
            raise ValueError("OPENAI_API_KEY is not configured")
        headers = {"Authorization": f"Bearer {self.api_key}"}
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": SYSTEM_INSTRUCTION},
                {"role": "user", "content": base_prompt},
            ],
            "temperature": 0.7,
        }
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                "https://api.openai.com/v1/chat/completions", headers=headers, json=payload
            )
            resp.raise_for_status()
            return str(resp.json()["choices"][0]["message"]["content"]).strip()


class AnthropicProvider:
    def __init__(self, api_key: str = ANTHROPIC_API_KEY, model: str = ANTHROPIC_MODEL) -> None:
        self.api_key = api_key
        self.model = model

    async def enhance(self, base_prompt: str) -> str:
        if not self.api_key:
            raise ValueError("ANTHROPIC_API_KEY is not configured")
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
        }
        payload = {
            "model": self.model,
            "max_tokens": 250,
            "system": SYSTEM_INSTRUCTION,
            "messages": [{"role": "user", "content": base_prompt}],
        }
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                "https://api.anthropic.com/v1/messages", headers=headers, json=payload
            )
            resp.raise_for_status()
            return str(resp.json()["content"][0]["text"]).strip()


def get_llm_provider(
    provider_id: str,
    model: str = "",
    api_key: str = "",
) -> PromptEnhancerProvider | None:
    """Return configured LLM enhancer provider or None if disabled."""
    pid = (provider_id or "ollama").strip().lower()
    if pid == "none":
        return None
    if pid == "openai":
        resolved_key = api_key or get_secret("openai_api_key") or OPENAI_API_KEY
        return OpenAIProvider(api_key=resolved_key, model=model or OPENAI_MODEL)
    if pid in ("anthropic", "claude"):
        resolved_key = api_key or get_secret("anthropic_api_key") or ANTHROPIC_API_KEY
        return AnthropicProvider(api_key=resolved_key, model=model or ANTHROPIC_MODEL)
    return OllamaProvider(model=model or OLLAMA_MODEL)


async def enhance_prompt_with_llm(
    base_prompt: str,
    provider_id: str = "ollama",
    model: str = "",
    api_key: str = "",
) -> str:
    """Enhance an SDXL prompt using the selected LLM provider, falling back safely on error."""
    provider = get_llm_provider(provider_id=provider_id, model=model, api_key=api_key)
    if provider is None:
        return base_prompt
    try:
        enhanced = await provider.enhance(base_prompt)
        return enhanced or base_prompt
    except Exception as exc:
        logger.warning(
            "LLM prompt enhancement (%s) failed, using base prompt: %s", provider_id, exc
        )
        return base_prompt
