from typing import Any

MAX_TURNS = 10
SUMMARY_LIMIT = 500


def get_context(campaign) -> dict[str, Any]:
    ctx = dict(campaign.context or {})
    ctx.setdefault("summary", "")
    ctx.setdefault("pinned_facts", [])
    ctx.setdefault("turns", [])
    return ctx


def append_turn(ctx: dict[str, Any], role: str, content: str) -> dict[str, Any]:
    turns = list(ctx.get("turns", []))
    turns.append({"role": role, "content": content})
    ctx["turns"] = turns
    return compact(ctx)


def compact(ctx: dict[str, Any]) -> dict[str, Any]:
    turns = list(ctx.get("turns", []))
    if len(turns) > MAX_TURNS:
        dropped = turns[: len(turns) - MAX_TURNS]
        turns = turns[-MAX_TURNS:]
        dropped_text = " ".join(t.get("content", "") for t in dropped)
        summary = (ctx.get("summary", "") + " " + dropped_text).strip()
        ctx["summary"] = summarize_text(summary)
        ctx["turns"] = turns
    return ctx


def summarize_text(text: str) -> str:
    """Cheap summarizer: keep the first SUMMARY_LIMIT chars (or fake-LLM output)."""
    text = " ".join(text.split())
    if len(text) <= SUMMARY_LIMIT:
        return text
    return text[:SUMMARY_LIMIT].rsplit(" ", 1)[0]


def pin_fact(ctx: dict[str, Any], fact: str) -> dict[str, Any]:
    facts = list(ctx.get("pinned_facts", []))
    if fact and fact not in facts:
        facts.append(fact)
    ctx["pinned_facts"] = facts
    return ctx
