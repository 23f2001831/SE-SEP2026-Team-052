"""Talking to language models: providers, fallback, quotas and the call log (LLMRouter in the M2 design).

Providers are tried in the order of LLM_PROVIDERS. One that has no API key is
skipped. One that fails (timeout, rate limit, server error) is set aside for
a minute and the next is tried. The offline "fake" provider always answers
last, so the app keeps working with no keys and no network (M1, A7). Every
attempt is written to llm_calls, and each successful call uses one of the
workspace's generations.

OpenRouter, Groq and Gemini all accept the OpenAI chat-completions format, so
one HTTP provider class serves all three. Calls that want JSON turn on the
providers' JSON mode, so a small free model can't send back broken JSON.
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

COOLDOWN_SECONDS = 60

RETRY_TOKEN_CAP = 4000  # the most room a retry after an empty, out-of-room answer gets

ENDPOINTS = {
    "openrouter": "https://openrouter.ai/api/v1/chat/completions",
    "groq": "https://api.groq.com/openai/v1/chat/completions",
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
    "groq_critic": "https://api.groq.com/openai/v1/chat/completions",  # Groq again, with the critic's model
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
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status

WRITING_TEMPERATURE = 0.7  # some variety for writing
SCORING_TEMPERATURE = 0.2  # steady scores: the same post should get the same verdict


class Provider(Protocol):
    name: str
    model: str

    def complete(self, messages: list[Message], max_tokens: int, *, json_mode: bool = False,
                 temperature: float = WRITING_TEMPERATURE) -> Completion: ...


class OpenAICompatibleProvider:
    """Any API that speaks the OpenAI chat-completions format."""

    def __init__(self, name: str, url: str, api_key: str, model: str, client: httpx2.Client | None = None):
        self.name, self.url, self.model = name, url, model
        self._api_key = api_key
        self._client = client or httpx2.Client(timeout=settings.llm_timeout_seconds)

    def complete(self, messages: list[Message], max_tokens: int, *, json_mode: bool = False,
                 temperature: float = WRITING_TEMPERATURE, retried: bool = False) -> Completion:
        payload = {
            "model": self.model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "max_tokens": max_tokens,
            "temperature": temperature,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}  # the provider makes sure the answer is valid JSON
        # Reasoning ("thinking") models can spend every token thinking and leave the answer empty, so keep the
        # thinking short. OpenRouter's free router may pick one at any time, so it always gets the setting.
        if self.name == "openrouter":
            payload["reasoning"] = {"effort": "low", "exclude": True}  # OpenRouter's own field; ignored by others
        elif "gpt-oss" in self.model:
            payload["reasoning_effort"] = "low"
        elif "qwen3" in self.model:
            payload["reasoning_effort"] = "none"  # Qwen 3 on Groq: answer straight away, no thinking
        try:
            res = self._client.post(self.url, json=payload, headers={"Authorization": f"Bearer {self._api_key}"})
        except httpx2.HTTPError as exc:
            raise ProviderError(f"{self.name}: {type(exc).__name__}") from exc
        failed = _failed_generation(res) if json_mode else None
        if failed:
            # JSON mode on Groq: the model wrote something that isn't JSON (often a refusal). Its words still
            # matter, so they are passed on as the answer, and the caller explains what happened.
            return Completion(text=failed, provider=self.name, model=self.model)
        if res.status_code != 200:
            raise ProviderError(f"{self.name} answered {res.status_code}: {_reason(res)}", status=res.status_code)
        try:
            data = res.json()
            choice = data["choices"][0]
            text = (choice["message"].get("content") or "").strip()
        except (ValueError, KeyError, IndexError, TypeError, AttributeError) as exc:
            raise ProviderError(f"{self.name} sent an unexpected response") from exc
        if not text:
            out_of_room = choice.get("finish_reason") == "length"
            if out_of_room and not retried:
                # A thinking model ran out of room before answering: one more try with three times the room.
                return self.complete(messages, min(max_tokens * 3, RETRY_TOKEN_CAP), json_mode=json_mode,
                                     retried=True)
            why = " (it used every token before answering)" if out_of_room else ""
            raise ProviderError(f"{self.name} sent an empty answer{why}")
        usage = data.get("usage") or {}
        return Completion(text=text, provider=self.name, model=data.get("model") or self.model,
                          prompt_tokens=int(usage.get("prompt_tokens") or 0),
                          completion_tokens=int(usage.get("completion_tokens") or 0))


def _failed_generation(res: httpx2.Response) -> str | None:
    """What the model wrote when JSON mode rejected it (Groq's 400 json_validate_failed), else None."""
    if res.status_code != 400:
        return None
    try:
        error = res.json()["error"]
        return str(error["failed_generation"]).strip() or None if error.get("code") == "json_validate_failed" else None
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


def _reason(res: httpx2.Response) -> str:
    """The provider's own error message (e.g. "API key not valid"), short; it never contains the key."""
    try:
        body = res.json()
        body = body[0] if isinstance(body, list) and body else body
        message = body["error"]["message"] if isinstance(body.get("error"), dict) else body.get("error") or body
    except (ValueError, KeyError, TypeError, AttributeError):
        message = res.text
    return " ".join(str(message).split())[:200]


class FakeProvider:
    """Offline and deterministic: answers from the prompt itself. Used in tests and when no provider works."""

    name = "fake"
    model = "offline"

    def complete(self, messages: list[Message], max_tokens: int, *, json_mode: bool = False,
                 temperature: float = WRITING_TEMPERATURE) -> Completion:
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
    _cooling_until: dict[str, float] = field(default_factory=dict)

    @classmethod
    def from_settings(cls) -> LLMRouter:
        providers: list[Provider] = []
        # The usual providers, then any the critic names that aren't among them (such as groq_critic).
        names = [*settings.llm_providers, *(n for n in settings.critic_providers if n not in settings.llm_providers)]
        for name in names:
            key = settings.provider_keys.get(name, "")
            if name in ENDPOINTS and key:
                providers.append(OpenAICompatibleProvider(name, ENDPOINTS[name], key, settings.provider_models[name]))
        return cls(providers=providers)

    def health(self) -> list[dict]:
        now = time.monotonic()
        return [{"provider": p.name, "model": p.model, "cooling": self._cooling_until.get(p.name, 0) > now}
                for p in [*self.providers, self.fallback]]

    def complete(
        self,
        db: Session,
        workspace: Workspace,
        messages: list[Message],
        *,
        purpose: str,
        campaign_id: int | None = None,
        max_tokens: int = 400,
        prefer: list[str] | None = None,
        json_mode: bool = False,
        temperature: float = WRITING_TEMPERATURE,
    ) -> Completion:
        """Answer from the first provider that works, logging every attempt. 429 when the quota is used up.

        ``json_mode`` asks for a JSON answer; ``temperature`` is lower for scoring than for writing.
        Only a real model's answer uses a generation: the offline model is free. ``prefer`` names providers to try first, in that order (the writer and the critic each have their own);
        the rest follow in the usual order, and the offline model is always last.
        """
        if workspace.generations_used >= workspace.generation_quota:
            raise HTTPException(429, "This workspace has used its generation quota; ask the platform admin for more")
        attempts = 0
        for provider in [*self._ordered(prefer), self.fallback]:
            if provider is not self.fallback and self._cooling_until.get(provider.name, 0) > time.monotonic():
                attempts += 1  # skipped while cooling down, so whoever answers next is a fallback
                continue
            started = time.monotonic()
            try:
                result = provider.complete(messages, max_tokens, json_mode=json_mode, temperature=temperature)
            except ProviderError as exc:
                self._cooling_until[provider.name] = time.monotonic() + COOLDOWN_SECONDS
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
                workspace.generations_used += 1  # the offline model wrote nothing new, so it costs nothing
            return result
        raise HTTPException(502, "No AI provider could answer; try again shortly")

    def _ordered(self, prefer: list[str] | None) -> list[Provider]:
        if not prefer:
            return list(self.providers)
        rank = {name: i for i, name in enumerate(prefer)}
        return sorted(self.providers, key=lambda p: rank.get(p.name, len(rank)))  # stable: ties keep their order


def _ms(started: float) -> int:
    return int((time.monotonic() - started) * 1000)


router = LLMRouter.from_settings()


def get_llm() -> LLMRouter:
    """FastAPI dependency, so tests can swap in their own router."""
    return router
