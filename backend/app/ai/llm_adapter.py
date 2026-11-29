"""Optional LLM adapter (UNTESTED against live APIs). Demo never depends on it: NullClient is default."""
import json
from abc import ABC, abstractmethod
from app.core.config import get_settings


class LLMClient(ABC):
    @abstractmethod
    def complete(self, system: str, user: str, max_tokens: int = 300) -> str: ...


class NullClient(LLMClient):
    def complete(self, system, user, max_tokens=300): raise RuntimeError("no LLM configured")


class AnthropicClient(LLMClient):
    def __init__(self, key, model="claude-haiku-4-5"): self.key, self.model = key, model
    def complete(self, system, user, max_tokens=300):
        import httpx
        r = httpx.post("https://api.anthropic.com/v1/messages", timeout=15,
                       headers={"x-api-key": self.key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                       json={"model": self.model, "max_tokens": max_tokens, "system": system, "messages": [{"role": "user", "content": user}]})
        r.raise_for_status()
        return r.json()["content"][0]["text"]


class OpenAIClient(LLMClient):
    def __init__(self, key, model="gpt-4o-mini"): self.key, self.model = key, model
    def complete(self, system, user, max_tokens=300):
        import httpx
        r = httpx.post("https://api.openai.com/v1/chat/completions", timeout=15, headers={"Authorization": f"Bearer {self.key}"},
                       json={"model": self.model, "max_tokens": max_tokens, "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]})
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]


def get_client() -> LLMClient:
    s = get_settings()
    if s.LLM_PROVIDER == "anthropic" and s.LLM_API_KEY: return AnthropicClient(s.LLM_API_KEY)
    if s.LLM_PROVIDER == "openai" and s.LLM_API_KEY: return OpenAIClient(s.LLM_API_KEY)
    return NullClient()
