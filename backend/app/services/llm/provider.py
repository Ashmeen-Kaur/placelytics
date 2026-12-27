"""Configurable LLM providers (REST via httpx; no vendor SDK required).

Environment: LLM_PROVIDER=none|openai|anthropic, LLM_MODEL, OPENAI_API_KEY / ANTHROPIC_API_KEY.
When nothing is configured `get_llm()` raises LLMUnavailable and the rest of the platform keeps working.
"""
from abc import ABC, abstractmethod

from app.core.config import settings


class LLMUnavailable(Exception):
    """No provider/key/model configured."""


class LLMError(Exception):
    """Provider call failed (timeout, HTTP error, malformed reply). Message is safe to show; never contains keys."""


class LLMProvider(ABC):
    name = "base"

    @abstractmethod
    def complete(self, system: str, user: str, max_tokens: int = 700) -> str: ...


def _post(url: str, headers: dict, payload: dict) -> dict:
    import httpx
    try:
        r = httpx.post(url, headers=headers, json=payload, timeout=settings.LLM_TIMEOUT_SECONDS)
    except httpx.TimeoutException:
        raise LLMError("The AI provider timed out.")
    except httpx.HTTPError:
        raise LLMError("The AI provider could not be reached.")
    if r.status_code != 200:
        raise LLMError(f"The AI provider returned HTTP {r.status_code}.")
    try:
        return r.json()
    except ValueError:
        raise LLMError("The AI provider returned an unreadable response.")


class OpenAIProvider(LLMProvider):
    name = "openai"

    def __init__(self, api_key: str, model: str):
        self.api_key, self.model = api_key, model

    def complete(self, system: str, user: str, max_tokens: int = 700) -> str:
        data = _post("https://api.openai.com/v1/chat/completions", {"Authorization": f"Bearer {self.api_key}"},
                     {"model": self.model, "max_tokens": max_tokens, "temperature": 0.2,
                      "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
        try:
            return data["choices"][0]["message"]["content"].strip()
        except (KeyError, IndexError, TypeError, AttributeError):
            raise LLMError("The AI provider returned an unexpected response format.")


class AnthropicProvider(LLMProvider):
    name = "anthropic"

    def __init__(self, api_key: str, model: str):
        self.api_key, self.model = api_key, model

    def complete(self, system: str, user: str, max_tokens: int = 700) -> str:
        data = _post("https://api.anthropic.com/v1/messages", {"x-api-key": self.api_key, "anthropic-version": "2023-06-01"},
                     {"model": self.model, "max_tokens": max_tokens, "temperature": 0.2, "system": system,
                      "messages": [{"role": "user", "content": user}]})
        try:
            return "".join(b.get("text", "") for b in data["content"] if b.get("type") == "text").strip()
        except (KeyError, TypeError, AttributeError):
            raise LLMError("The AI provider returned an unexpected response format.")


def llm_status() -> dict:
    p = (settings.LLM_PROVIDER or "none").lower()
    key = {"openai": settings.OPENAI_API_KEY, "anthropic": settings.ANTHROPIC_API_KEY}.get(p, "")
    ok = p in ("openai", "anthropic") and bool(key) and bool(settings.LLM_MODEL)
    msg = None if ok else ("AI text generation is not configured. Set LLM_PROVIDER, LLM_MODEL and the matching API key in .env. "
                           "Database facts and document search still work.")
    return {"available": ok, "provider": p if ok else None, "model": settings.LLM_MODEL if ok else None, "message": msg}


def get_llm() -> LLMProvider:
    st = llm_status()
    if not st["available"]:
        raise LLMUnavailable(st["message"])
    if st["provider"] == "openai":
        return OpenAIProvider(settings.OPENAI_API_KEY, settings.LLM_MODEL)
    return AnthropicProvider(settings.ANTHROPIC_API_KEY, settings.LLM_MODEL)
