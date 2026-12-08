"""Talking to language models: providers, fallback, quotas and the call log (LLMRouter in the M2 design).

Every model of every provider in LLM_PROVIDERS that has an API key is one
slot, and the slots take turns: each call starts at the next slot, so the
requests spread over several free models and no single rate limit stops the
app. A slot that fails is set aside (for as long as a 429's Retry-After asks,
an hour when the model is gone, a minute otherwise) and the next is tried.
On OpenRouter each request also names up to two more free models, so
OpenRouter itself falls back between them before answering.

The offline "fake" provider answers only when no slot can, so the app keeps
working with no keys and no network (M1, A7). Its answers don't use the
workspace's generations. Every attempt is written to llm_calls.

OpenRouter, Groq, Gemini, Cerebras and Mistral all accept the OpenAI
chat-completions format, so one HTTP provider class serves them all.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Protocol

import httpx2
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import LLMCall, Workspace

COOLDOWN_SECONDS = 60  # after a timeout or a server error
GONE_COOLDOWN_SECONDS = 3600  # the model no longer exists (404), e.g. a free model that was withdrawn
MAX_RETRY_AFTER_SECONDS = 600
OPENROUTER_BACKUPS = 2  # extra models named in each OpenRouter request

ENDPOINTS = {
    "openrouter": "https://openrouter.ai/api/v1/chat/completions",
    "groq": "https://api.groq.com/openai/v1/chat/completions",
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
    "cerebras": "https://api.cerebras.ai/v1/chat/completions",
    "mistral": "https://api.mistral.ai/v1/chat/completions",
}


@dataclass
class Message:
    role: str  # "system", "user" or "assistant"
    content: str


@dataclass
class Completion:
    text: str
    provider: str
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    fallback_used: bool = False


class ProviderError(Exception):
    def __init__(self, message: str, status: int | None = None, retry_after: float | None = None):
        super().__init__(message)
        self.status = status
        self.retry_after = retry_after

    def cooldown(self) -> float:
        """Seconds to leave this model alone."""
        if self.retry_after is not None:
            return min(max(self.retry_after, 1.0), MAX_RETRY_AFTER_SECONDS)
        return GONE_COOLDOWN_SECONDS if self.status == 404 else COOLDOWN_SECONDS


def _retry_after(value: str | None) -> float | None:
    try:
        return float(value) if value else None
    except ValueError:
        return None  # an HTTP date; the default cooldown is close enough


class Provider(Protocol):
    name: str
    model: str

    def complete(self, messages: list[Message], max_tokens: int) -> Completion: ...


class OpenAICompatibleProvider:
    """Any API that speaks the OpenAI chat-completions format."""

    def __init__(self, name: str, url: str, api_key: str, model: str, client: httpx2.Client | None = None,
                 backups: list[str] | None = None):
        self.name, self.url, self.model = name, url, model
        self.backups = list(backups or [])  # OpenRouter only: models it may answer with instead
        self._api_key = api_key
        self._client = client or httpx2.Client(timeout=settings.llm_timeout_seconds)

    @property
    def key(self) -> str:
        """Which slot this is, for cooldowns: the provider and its model."""
        return f"{self.name}/{self.model}"

    def complete(self, messages: list[Message], max_tokens: int) -> Completion:
        payload = {
            "model": self.model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "max_tokens": max_tokens,
            "temperature": 0.7,
        }
        if self.name == "openrouter":
            # Free reasoning models otherwise spend the whole token budget thinking and return no content.
            payload["reasoning"] = {"enabled": False}
            if self.backups:
                # OpenRouter tries these in order when the first is rate-limited or down (model fallbacks).
                payload["models"] = [self.model, *self.backups]
        try:
            res = self._client.post(self.url, json=payload, headers={"Authorization": f"Bearer {self._api_key}"})
        except httpx2.HTTPError as exc:
            raise ProviderError(f"{self.name}: {type(exc).__name__}") from exc
        if res.status_code != 200:
            raise ProviderError(f"{self.key} answered {res.status_code}", status=res.status_code,
                                retry_after=_retry_after(res.headers.get("retry-after")))
        try:
            data = res.json()
            text = data["choices"][0]["message"]["content"].strip()
        except (ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
            raise ProviderError(f"{self.name} sent an unexpected response") from exc
        if not text:
            raise ProviderError(f"{self.name} sent an empty answer")
        usage = data.get("usage") or {}
        return Completion(text=text, provider=self.name, model=data.get("model") or self.model,
                          prompt_tokens=int(usage.get("prompt_tokens") or 0),
                          completion_tokens=int(usage.get("completion_tokens") or 0))


class FakeProvider:
    """Offline and deterministic: answers from the prompt itself. Used in tests and when no provider works."""

    name = "fake"
    model = "offline"
    key = "fake/offline"

    def complete(self, messages: list[Message], max_tokens: int) -> Completion:
        system = next((m.content for m in messages if m.role == "system"), "")
        question = next((m.content for m in reversed(messages) if m.role == "user"), "")
        gaps = [line.removeprefix("Missing: ").strip() for line in system.splitlines() if line.startswith("Missing: ")]
        if gaps:
            reply = (f"Before drafting, the brief still needs {gaps[0]}. "
                     "Add it to the campaign, or pin a line here if every draft should repeat it.")
        else:
            reply = (f"Noted: “{_clip(question, 120)}”. The brief has what drafts need. "
                     "Pin anything every draft must keep, so later generations reuse it.")
        words = sum(len(m.content.split()) for m in messages)
        return Completion(text=reply, provider=self.name, model=self.model,
                          prompt_tokens=words, completion_tokens=len(reply.split()))


def _clip(text: str, limit: int) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


@dataclass
class LLMRouter:
    providers: list[Provider]
    fallback: Provider = field(default_factory=FakeProvider)
    rotate: bool = True  # start each call at the next slot, spreading calls over the free models
    _cooling_until: dict[str, float] = field(default_factory=dict)
    _turn: int = 0

    @classmethod
    def from_settings(cls) -> LLMRouter:
        providers: list[Provider] = []
        for name in settings.llm_providers:
            key = settings.provider_keys.get(name, "")
            if name not in ENDPOINTS or not key:
                continue
            models = settings.provider_model_lists.get(name) or [settings.provider_models[name]]
            for i, model in enumerate(models):
                others = models[i + 1:] + models[:i]
                backups = others[:OPENROUTER_BACKUPS] if name == "openrouter" else []
                providers.append(OpenAICompatibleProvider(name, ENDPOINTS[name], key, model, backups=backups))
        return cls(providers=providers)

    def health(self) -> list[dict]:
        now = time.monotonic()
        return [{"provider": p.name, "model": p.model, "cooling": self._cooling_until.get(_key(p), 0) > now}
                for p in [*self.providers, self.fallback]]

    def _order(self) -> list[Provider]:
        """The slots in the order this call tries them, then the offline fallback."""
        slots = list(self.providers)
        if self.rotate and slots:
            start = self._turn % len(slots)
            self._turn += 1
            slots = slots[start:] + slots[:start]
        return [*slots, self.fallback]

    def complete(
        self,
        db: Session,
        workspace: Workspace,
        messages: list[Message],
        *,
        purpose: str,
        campaign_id: int | None = None,
        max_tokens: int = 400,
    ) -> Completion:
        """Answer from the first slot that works, logging every attempt. 429 when the quota is used up."""
        if workspace.generations_used >= workspace.generation_quota:
            raise HTTPException(429, "This workspace has used its generation quota; ask the platform admin for more")
        attempts = 0
        for provider in self._order():
            if provider is not self.fallback and self._cooling_until.get(_key(provider), 0) > time.monotonic():
                attempts += 1  # skipped while cooling down, so whoever answers next is a fallback
                continue
            started = time.monotonic()
            try:
                result = provider.complete(messages, max_tokens)
            except ProviderError as exc:
                self._cooling_until[_key(provider)] = time.monotonic() + exc.cooldown()
                db.add(LLMCall(workspace_id=workspace.id, campaign_id=campaign_id, purpose=purpose,
                               provider=provider.name, model=provider.model, latency_ms=_ms(started),
                               fallback_used=attempts > 0, success=False, error=str(exc)[:500]))
                attempts += 1
                continue
            result.fallback_used = attempts > 0
            db.add(LLMCall(workspace_id=workspace.id, campaign_id=campaign_id, purpose=purpose,
                           provider=result.provider, model=result.model, prompt_tokens=result.prompt_tokens,
                           completion_tokens=result.completion_tokens, latency_ms=_ms(started),
                           fallback_used=result.fallback_used, success=True))
            if provider is not self.fallback:
                charge(db, workspace)  # the offline answer is free
            return result
        raise HTTPException(502, "No AI provider could answer; try again shortly")


def _key(provider: Provider) -> str:
    return getattr(provider, "key", provider.name)


def charge(db: Session, workspace: Workspace) -> None:
    """Use one of the workspace's generations, as one UPDATE so two requests at once both count."""
    workspace.generations_used = Workspace.generations_used + 1
    db.flush()  # runs the UPDATE now; the attribute reloads from the database when next read


def _ms(started: float) -> int:
    return int((time.monotonic() - started) * 1000)


router = LLMRouter.from_settings()


def get_llm() -> LLMRouter:
    """FastAPI dependency, so tests can swap in their own router."""
    return router
