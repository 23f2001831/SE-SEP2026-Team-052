import json
import re

from .base import BaseProvider, ProviderError


def _field(prompt: str, name: str) -> str:
    m = re.search(rf"^{name}:\s*(.*)$", prompt, re.MULTILINE)
    return m.group(1).strip() if m else ""


def _hashtags(prompt: str) -> str:
    m = re.search(r"Preferred hashtags:\s*(.*?)\.", prompt)
    return m.group(1).strip() if m else "#launch #buildinpublic"


class FakeProvider(BaseProvider):
    """Deterministic provider for tests and offline dev.

    Produces readable, channel-shaped placeholder copy so the UI can be
    exercised end-to-end without API keys. Prompts it does not recognise are
    echoed back as "CORE: <prompt snippet>".
    Set fail_with to simulate an HTTP failure (e.g. 429) for fallback tests.
    """

    def __init__(self, fail_with: int | None = None, label: str = "fake"):
        self.fail_with = fail_with
        self.name = label

    async def generate(self, prompt: str, system: str | None = None) -> str:
        if self.fail_with is not None:
            raise ProviderError(
                f"fake provider failure (status={self.fail_with})",
                status=self.fail_with,
            )
        system = system or ""
        if "content strategist. Be concise" in system:
            return self._core(prompt)
        if "revising a draft" in system:
            return self._revise(prompt)
        if "copywriter" in system:
            if "---OPTION---" in prompt:
                return self._options(prompt)
            return self._variant(prompt)
        if "content strategist" in system:
            return self._chat(prompt)
        snippet = " ".join(prompt.split())[:120]
        return f"CORE: {snippet}"

    def _core(self, prompt: str) -> str:
        title = _field(prompt, "Campaign") or "the campaign"
        brief = _field(prompt, "Brief") or "a fresh idea worth sharing"
        return json.dumps({
            "headline": title,
            "key_points": [brief, "why it matters now", "who it helps"],
            "facts": [],
            "audience": "busy teams",
            "cta": "Try it today",
        })

    def _variant(self, prompt: str) -> str:
        channel = _field(prompt, "Channel") or "post"
        headline = _field(prompt, "Headline") or "Something new"
        points = _field(prompt, "Key points")
        angle = points.split(";")[0].strip() if points else "a fresh idea worth sharing"
        tags = _hashtags(prompt)
        if channel == "blog":
            return (
                f"# {headline}\n\n"
                f"## Why this, why now\n{angle[:1].upper() + angle[1:]}. "
                "Teams told us the old way was slow, scattered and hard to trust — so we rebuilt it from the ground up.\n\n"
                "## What you get\n- One brief, every channel\n- Built-in review so nothing ships by accident\n- A calendar that actually reflects reality\n\n"
                "## Try it\nSpin it up today and tell us what breaks. We read every reply."
            )
        if channel == "linkedin":
            return (
                f"{headline} is live. 🚀\n\n"
                f"We built it around one idea: {angle}.\n\n"
                "→ One brief, every channel\n→ Review before anything ships\n→ Scheduling that just works\n\n"
                f"Curious? Drop a comment and we'll share early access.\n\n{tags}"
            )
        if channel == "x":
            return f"{headline}: {angle}. One brief → every channel. {tags.split()[0] if tags else ''}".strip()
        if channel == "email":
            return (
                f"Subject: {headline} is here\n\nHi there,\n\n"
                f"Quick one: {angle}. We built it so your team drafts once and ships everywhere — "
                "with review built in, so nothing goes out by accident.\n\n"
                "Reply to this email with questions, or jump in today.\n\nCheers,\nThe team"
            )
        if channel == "facebook":
            return (
                f"Big news, friends — {headline} is here! 🎉\n\n"
                f"In short: {angle}. Less busywork, more of the fun part.\n\n"
                "Tap the link and give it a spin 👉"
            )
        return f"{headline} just dropped ✨\n{angle}.\nLink in bio 💫\n\n{tags}"

    def _options(self, prompt: str) -> str:
        base = self._variant(prompt)
        hooks = ["", "Hot take: ", "POV: "]
        outs = []
        for hook in hooks:
            lines = base.split("\n", 1)
            first = lines[0].lstrip("# ") if lines[0].startswith("# ") else lines[0]
            head = f"# {hook}{first}" if lines[0].startswith("# ") else f"{hook}{first}"
            outs.append(head + ("\n" + lines[1] if len(lines) > 1 else ""))
        return "\n---OPTION---\n".join(outs)

    def _revise(self, prompt: str) -> str:
        m = re.search(r"Previous version:\n(.*?)\nInstruction:", prompt, re.DOTALL)
        prev = m.group(1).strip() if m else ""
        feedback = _field(prompt, "Instruction").removeprefix("Reviewer feedback:").strip()
        note = f"(Revised: {feedback})" if feedback and feedback != "(none)" else "(Revised)"
        return f"{prev}\n\n{note}".strip()

    def _chat(self, prompt: str) -> str:
        title = _field(prompt, "Campaign") or "this campaign"
        lines = re.findall(r"^user:\s*(.*)$", prompt, re.MULTILINE)
        ask = lines[-1] if lines else "your idea"
        return (
            f"Love it. For “{title}”, here's an angle on “{ask}”: lead with the pain, "
            "show the before/after, and close with a single clear CTA. "
            "Hit Generate when you're ready and I'll draft every channel."
        )
