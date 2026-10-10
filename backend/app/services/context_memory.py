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
        dropped_text = " ".join(f"{t.get('role')}: {t.get('content', '')}" for t in dropped)
        summary = (ctx.get("summary", "") + " " + dropped_text).strip()
        ctx["summary"] = summarize_text(summary)
        # Raw material for an LLM summary; see summarize_with_llm().
        ctx["pending_summary"] = summary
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


async def summarize_with_llm(ctx: dict[str, Any], llm, campaign_id: str | None = None, db=None) -> dict[str, Any]:
    """Replace the truncated summary with a real LLM summary when turns were dropped.
    Falls back to the truncated text if the LLM call fails."""
    raw = ctx.pop("pending_summary", None)
    if not raw:
        return ctx
    try:
        text = await llm.generate(
            "Summarise this campaign conversation in at most 80 words. Keep decisions, "
            f"audience, tone, key facts and open questions.\n\n{raw}",
            system="You compress conversation history for a content strategist.",
            campaign_id=campaign_id,
            db=db,
        )
        ctx["summary"] = summarize_text(text)
    except Exception:
        pass
    return ctx
