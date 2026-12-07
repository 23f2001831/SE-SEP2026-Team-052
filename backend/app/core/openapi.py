"""What the API document says beyond the routes: user stories, tags and the outside APIs it calls.

The user stories are quoted exactly from the Milestone 1 report. Every
operation names the stories it serves in ``x-user-stories``; the document's
top-level ``x-user-stories`` lists each story with its acceptance criteria and
the operations that serve it, worked out from the routes so it can't drift.
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi

USER_STORIES: dict[str, dict[str, str]] = {
    "US1": {
        "story": "As a Marketing Executive, I want to provide a campaign brief, so that I can generate content "
                 "without repeatedly providing the same information.",
        "acceptance": "Brief form captures goal, audience, offer, CTA and platforms; missing required fields are "
                      "flagged before generation.",
        "priority": "Must",
        "sprint": "Sprint 1 (M3)",
    },
    "US2": {
        "story": "As a Marketing Executive, I want to receive multiple copy options, so that I can select the most "
                 "suitable message before creating the final creative.",
        "acceptance": "3 distinct copy options are generated per brief.",
        "priority": "Must",
        "sprint": "Sprint 2 (M4)",
    },
    "US3": {
        "story": "As a Marketing Executive, I want the system to follow my brand guidelines, so that generated "
                 "content remains consistent with the brand.",
        "acceptance": "Only Brand Kit logos, colours and fonts are used; 90%+ brand consistency on the test set.",
        "priority": "Must",
        "sprint": "Sprint 1 (M3)",
    },
    "US4": {
        "story": "As a Marketing Executive, I want to edit generated text and images in the same platform, so that "
                 "I do not need external editing tools.",
        "acceptance": "Text, position, colour and image can be edited in-app; a minor edit takes under 1 minute.",
        "priority": "Must",
        "sprint": "Sprint 2 (M4)",
    },
    "US5": {
        "story": "As a Marketing Executive, I want to regenerate only the part I dislike, so that approved parts "
                 "are not changed unnecessarily.",
        "acceptance": "A single element (headline, image, caption) can be regenerated while other elements stay "
                      "unchanged.",
        "priority": "Should",
        "sprint": "Sprint 2 (M4)",
    },
    "US6": {
        "story": "As a Marketing Executive, I want to generate content in different platform formats, so that I do "
                 "not have to manually resize every creative.",
        "acceptance": "LinkedIn, Instagram and Facebook variants are produced within 2 minutes.",
        "priority": "Must",
        "sprint": "Sprint 2 (M4)",
    },
    "US7": {
        "story": "As a Marketing Executive, I want platform-specific captions, so that I can prepare the complete "
                 "post in one place.",
        "acceptance": "Each variant gets a caption within that platform's length limit, with hashtags where "
                      "relevant.",
        "priority": "Should",
        "sprint": "Sprint 2 (M4)",
    },
    "US8": {
        "story": "As an Approver, I want to review and approve or reject a creative, so that content is not "
                 "finalised without human approval.",
        "acceptance": "0 items reach Final status without an approval record; rejections require a reason.",
        "priority": "Must",
        "sprint": "Sprint 2 (M4); review decisions on the database moved up to Sprint 1",
    },
    "US9": {
        "story": "As a Team Member, I want to comment on a creative, so that my feedback is available to the rest "
                 "of the team.",
        "acceptance": "Comments are attached to the creative version and visible to all members of the campaign.",
        "priority": "Should",
        "sprint": "Sprint 2 (M4); comments on the database moved up to Sprint 1",
    },
    "US10": {
        "story": "As an Administrator, I want to manage brand information, so that marketing users do not have to "
                 "repeatedly enter brand guidelines.",
        "acceptance": "Admin can add and update logos, colours, fonts and tone; changes apply to new generations "
                      "immediately.",
        "priority": "Must",
        "sprint": "Sprint 1 (M3)",
    },
    "US11": {
        "story": "As an Administrator, I want different user roles and permissions, so that users can access only "
                 "relevant functions.",
        "acceptance": "At least 4 roles (Admin, Creator, Approver, Member); restricted actions are blocked for "
                      "other roles.",
        "priority": "Should",
        "sprint": "Sprint 1 (M3)",
    },
    "US12": {
        "story": "As a Content Creator, I want the system to remember previous campaign context, so that I do not "
                 "have to repeatedly explain the same requirements.",
        "acceptance": "Saved corrections and campaign details are reused in later generations of the same brand.",
        "priority": "Could",
        "sprint": "Sprint 1 (M3)",
    },
}

INTEGRATED_APIS: list[dict[str, str]] = [
    {
        "name": "OpenRouter",
        "kind": "GenAI (chat completions)",
        "endpoint": "https://openrouter.ai/api/v1/chat/completions",
        "default_model": "nvidia/nemotron-3.5-lightning:free",
        "used_for": "The campaign copilot and post generation; tried first. Needs OPENROUTER_API_KEY; OPENROUTER_MODEL changes the model.",
    },
    {
        "name": "Groq",
        "kind": "GenAI (chat completions)",
        "endpoint": "https://api.groq.com/openai/v1/chat/completions",
        "default_model": "openai/gpt-oss-20b",
        "used_for": "The copilot and post generation when OpenRouter fails or has no key. Needs GROQ_API_KEY; GROQ_MODEL "
                    "changes the model.",
    },
    {
        "name": "Gemini",
        "kind": "GenAI (chat completions, OpenAI-compatible endpoint)",
        "endpoint": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
        "default_model": "gemini-3.6-flash",
        "used_for": "The copilot and post generation when the others fail or have no key. Needs GEMINI_API_KEY; GEMINI_MODEL "
                    "changes the model.",
    },    {
        "name": "Cloudflare Workers AI",
        "kind": "GenAI (text-to-image)",
        "endpoint": "https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{model}",
        "default_model": "@cf/black-forest-labs/flux-1-schnell",
        "used_for": "Post images (POST /api/v1/pieces/{id}/image). Needs CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN; "
                    "IMAGE_MODEL changes the model.",
    },
]

TAGS: list[dict[str, str]] = [
    {"name": "auth", "description": "Sign-up, sign-in, token refresh and sign-out, and who you are (US11)."},
    {"name": "team", "description": "Members, roles, invites and the activity feed (US11)."},
    {"name": "workspace settings", "description": "Workspace settings and the default brand kit (US10)."},
    {"name": "brand kits", "description": "Brand guidelines, logo files, saved corrections and the brand check "
                                          "(US3, US10, US12)."},
    {"name": "campaigns", "description": "Campaign briefs and the check for what generation still needs (US1)."},
    {"name": "copilot", "description": "The campaign copilot, pinned facts and the exact context a model is given "
                                       "(US12). Calls the GenAI APIs in x-integrated-apis."},
    {"name": "generation", "description": "Writing posts: the core message, three options per channel, then select, edit, refine, regenerate and send for review (US2, US4 to US8). Calls the GenAI APIs in x-integrated-apis."},
    {"name": "review", "description": "The review board: decisions with reasons, comments and brand flags "
                                      "(US8, US9)."},
    {"name": "notifications", "description": "The notification bell: review requests, decisions and comments "
                                             "for the signed-in person (US9)."},
    {"name": "calendar", "description": "Sample data for the demo workspace until scheduling moves onto the "
                                        "database in Sprint 2 (M4)."},
    {"name": "insights", "description": "Sample data for the demo workspace until reporting moves onto the "
                                        "database in Sprint 2 (M4)."},
    {"name": "health", "description": "Liveness check."},
]

METHODS = ("get", "post", "put", "patch", "delete")


def build(app: FastAPI) -> dict:
    schema = get_openapi(title=app.title, version=app.version, description=app.description, routes=app.routes,
                         tags=TAGS)
    served: dict[str, list[str]] = {story: [] for story in USER_STORIES}
    for path, operations in schema["paths"].items():
        for method in METHODS:
            for story in operations.get(method, {}).get("x-user-stories", []):
                served[story].append(f"{method.upper()} {path}")
    schema["x-user-stories"] = {
        story: {**details, "operations": served[story]} for story, details in USER_STORIES.items()
    }
    schema["x-integrated-apis"] = INTEGRATED_APIS
    return schema


def install(app: FastAPI) -> None:
    """Serve the document above at /openapi.json and /docs, built once."""

    def openapi() -> dict:
        if app.openapi_schema is None:
            app.openapi_schema = build(app)
        return app.openapi_schema

    app.openapi = openapi
