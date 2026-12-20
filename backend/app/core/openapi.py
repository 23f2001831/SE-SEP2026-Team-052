"""What the API document says beyond the routes: user stories, tags and the outside APIs it calls.

The user stories come from the Milestone 1 report. Where the product changed a story, the story says so in
``revised``, and its text describes what was built. Every
operation names the stories it serves in ``x-user-stories``; the document's
top-level ``x-user-stories`` lists each story with its acceptance criteria and
the operations that serve it, worked out from the routes so it can't drift.
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi

from app.core.errors import ERROR_MEANINGS
from app.core.ids import MAX_DATABASE_ID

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
        "story": "As a Marketing Executive, I want an AI draft for each channel that I can have critiqued and "
                 "rewritten on request, so that I can select the most suitable message before creating the final "
                 "creative.",
        "acceptance": "One post per selected channel. On request, a writer model drafts a post and a second model "
                      "scores it on brand tone, clarity, channel fit, facts from the brief and call to action (every "
                      "score 4 of 5 or more, up to 3 rounds). Any post can be regenerated with feedback, and 3 picture "
                      "ideas are offered for its image.",
        "priority": "Must",
        "sprint": "Sprint 2 (M4)",
        "revised": "M5: one checked post per channel, regenerated on request, replaced 3 copy options per brief; the "
                   "3 options are now picture ideas.",
    },
    "US3": {
        "story": "As a Marketing Executive, I want the system to follow my brand guidelines, so that generated "
                 "content remains consistent with the brand.",
        "acceptance": "Every post is checked against its Brand Kit's banned words, hashtags and channel length, and "
                      "the writer-critic loop scores brand tone; logos and fonts are used exactly as uploaded, never "
                      "generated; AI images are scored for the brand's colours.",
        "priority": "Must",
        "sprint": "Sprint 1 (M3)",
        "revised": "M5: checks that run on every post and image replaced the 90% consistency target on a test set.",
    },
    "US4": {
        "story": "As a Marketing Executive, I want to edit generated text and images in the same platform, so that "
                 "I do not need external editing tools.",
        "acceptance": "Post text is edited directly, each save a new version with no AI call; the image editor crops "
                      "to each network's size, adjusts colours, and places text, logos and shapes as movable layers.",
        "priority": "Must",
        "sprint": "Sprint 2 (M4)",
        "revised": "M5: the image editor's layers replaced the 1-minute timing target.",
    },
    "US5": {
        "story": "As a Marketing Executive, I want to regenerate only the part I dislike, so that approved parts "
                 "are not changed unnecessarily.",
        "acceptance": "One channel's post, or one post's image, can be regenerated or refined while every other post "
                      "and image stays unchanged.",
        "priority": "Should",
        "sprint": "Sprint 2 (M4)",
        "revised": "M5: the post and its image are the units regenerated; a post's text is one element.",
    },
    "US6": {
        "story": "As a Marketing Executive, I want to generate content in different platform formats, so that I do "
                 "not have to manually resize every creative.",
        "acceptance": "One generation writes a post for each selected channel (blog, LinkedIn, Instagram, Facebook, "
                      "Bluesky) from one core message; images are cropped to each network's sizes in the editor.",
        "priority": "Must",
        "sprint": "Sprint 2 (M4)",
        "revised": "M5: Bluesky and the blog were added; the 2-minute timing target was dropped.",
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
        "acceptance": "0 items are approved, scheduled or published without an Approver's approval and a Manager's "
                      "sign-off, each recorded against the version reviewed; every decision requires a reason.",
        "priority": "Must",
        "sprint": "Sprint 2 (M4); review decisions on the database moved up to Sprint 1",
        "revised": "M5: a Manager's sign-off follows the Approver's approval, and publishing needs both.",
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
        "acceptance": "A Manager, the workspace's administrator, can add and update logos, colours, fonts, tone, "
                      "banned words and hashtags; changes apply to new generations immediately.",
        "priority": "Must",
        "sprint": "Sprint 1 (M3)",
        "revised": "M5: the workspace Manager is the brand administrator.",
    },
    "US11": {
        "story": "As an Administrator, I want different user roles and permissions, so that users can access only "
                 "relevant functions.",
        "acceptance": "4 roles (Platform Admin, Manager, Approver, Creator), with helping Creators and Approvers per "
                      "campaign; restricted actions are refused by the server for other roles.",
        "priority": "Should",
        "sprint": "Sprint 1 (M3)",
        "revised": "M5: Manager and Platform Admin replaced Admin, and campaign helpers replaced Member.",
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
        "default_model": "nvidia/nemotron-3-ultra-550b-a55b:free",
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
    },
    {
        "name": "Cloudflare Workers AI",
        "kind": "Image generation",
        "endpoint": "https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{model}",
        "default_model": "@cf/black-forest-labs/flux-1-schnell",
        "used_for": "AI post images; tried first, free up to a daily allowance. Needs CLOUDFLARE_ACCOUNT_ID and "
                    "CLOUDFLARE_API_TOKEN.",
    },
    {
        "name": "Together AI",
        "kind": "Image generation",
        "endpoint": "https://api.together.xyz/v1/images/generations",
        "default_model": "black-forest-labs/FLUX.1-schnell-Free",
        "used_for": "AI post images when Cloudflare fails or has no key. Needs TOGETHER_API_KEY.",
    },
    {
        "name": "OpenRouter images",
        "kind": "Image generation (chat completions with image output)",
        "endpoint": "https://openrouter.ai/api/v1/chat/completions",
        "default_model": "",
        "used_for": "AI post images, and changing an existing image. Paid, so off until OPENROUTER_IMAGE_MODEL is set "
                    "(e.g. google/gemini-3.1-flash-lite-image).",
    },
    {
        "name": "Pollinations",
        "kind": "Image generation",
        "endpoint": "https://image.pollinations.ai/prompt/{prompt}",
        "default_model": "flux",
        "used_for": "AI post images, tried last. Works with no key (watermarked, rate-limited); POLLINATIONS_API_KEY "
                    "removes both.",
    },
]

TAGS: list[dict[str, str]] = [
    {"name": "auth", "description": "Sign-up, sign-in, token refresh and sign-out, and who you are (US11)."},
    {"name": "team", "description": "Members, roles, invites and the activity feed (US11)."},
    {"name": "workspace settings", "description": "Workspace settings and the default brand kit (US10)."},
    {"name": "integrations", "description": "External social media integrations and connection checks (US10)."},
    {"name": "brand kits", "description": "Brand guidelines, logo files, saved corrections and the brand check "
                                          "(US3, US10, US12)."},
    {"name": "campaigns", "description": "Campaign briefs a Manager writes and assigns to a Creator, with "
                                        "constraints and notes, and the check for what generation still needs "
                                        "(US1)."},
    {"name": "copilot", "description": "The campaign copilot, pinned facts and the exact context a model is given "
                                       "(US12). Calls the GenAI APIs in x-integrated-apis."},
    {"name": "review", "description": "The review board: an Approver's decision, then a Manager's sign-off, each "
                                      "with a reason; comments, suggested edits and brand flags (US8, US9)."},
    {"name": "images", "description": "Post images: made by an AI image service, or drawn in the browser as a "
                                      "gradient or a template with your text, then kept per post (US7). Calls the "
                                      "image APIs in x-integrated-apis."},
    {"name": "generation", "description": "Writing posts: the core message, then one post per channel; then "
                                          "edit, refine, regenerate, apply a reviewer's suggested edit, and send for "
                                          "review (US2, US4 to US8). Calls the GenAI APIs in x-integrated-apis."},
    {"name": "calendar", "description": "Scheduled and published posts; scheduling, moving and unscheduling approved "
                                        "ones; and the workspace's own dates (holidays, festivals, drops, team days)."},
    {"name": "insights", "description": "Output, review and publishing figures from the database. Reach needs a "
                                        "connected social network account, so it isn't reported. Supports the "
                                        "product rather than one M1 user story (x-supporting)."},
    {"name": "notifications", "description": "Posts sent to you for review or sign-off, campaigns assigned to you, "
                                             "and decisions, comments and suggested edits on yours (US8, US9)."},
    {"name": "platform", "description": "The platform admin's console: accounts, workspaces, quotas, the audit log "
                                        "and system health, without campaign content (US11)."},
    {"name": "health", "description": "Liveness check."},
]

# Where the API runs when started as in the README. Tools that import this
# document (Swagger Editor, Postman, Insomnia) send requests here.
SERVERS = [{"url": "http://localhost:8000", "description": "The API on your machine (README: Run the app)"}]

METHODS = ("get", "post", "put", "patch", "delete")


def _document_common_errors(schema: dict) -> None:
    """Document the 400 and 422 bodies FastAPI itself can send.

    FastAPI answers 400 when a request body's bytes can't be decoded at all (invalid UTF-8, a broken
    multipart upload), and 422 for JSON that doesn't parse or doesn't match the model. A body over the size
    limit gets 413. A route can also
    send its own 422 with an ErrorOut sentence, so every 422 is documented as one shape or the other.
    """
    components = schema.get("components", {}).get("schemas", {})
    missing = [name for name in ("HTTPValidationError", "ErrorOut") if name not in components]
    error_ref = {"$ref": "#/components/schemas/ErrorOut"}
    validation_ref = {"$ref": "#/components/schemas/HTTPValidationError"}

    for path_item in schema["paths"].values():
        for method in METHODS:
            operation = path_item.get(method)
            if operation is None:
                continue
            responses = operation.setdefault("responses", {})
            if "requestBody" in operation:
                # 413 comes from app.core.hardening when a body is over the size limit.
                for code in ("400", "413"):
                    responses.setdefault(code, {"description": ERROR_MEANINGS[int(code)],
                                                "content": {"application/json": {"schema": error_ref.copy()}}})

            json_422 = responses.get("422", {}).get("content", {}).get("application/json")
            if not json_422:
                continue
            if missing:
                raise RuntimeError(f"Missing OpenAPI 422 response schemas: {', '.join(missing)}")
            json_422["schema"] = {"oneOf": [validation_ref.copy(), error_ref.copy()]}
            responses["422"]["description"] = ERROR_MEANINGS[422]


def _restore_exact_id_limits(node: object) -> None:
    """Put back the largest database id where FastAPI wrote it as a float.

    FastAPI stores body-schema limits as floats, and 2^63 - 1 has no exact float: it rounds up to 2^63,
    one past the largest id the database holds, so clients would treat 2^63 as valid.
    """
    if isinstance(node, dict):
        for key in ("maximum", "exclusiveMaximum"):
            if isinstance(node.get(key), float) and node[key] == float(MAX_DATABASE_ID):
                node[key] = MAX_DATABASE_ID
        for value in node.values():
            _restore_exact_id_limits(value)
    elif isinstance(node, list):
        for value in node:
            _restore_exact_id_limits(value)


def build(app: FastAPI) -> dict:
    schema = get_openapi(title=app.title, version=app.version, description=app.description, routes=app.routes,
                         tags=TAGS, servers=SERVERS)
    served: dict[str, list[str]] = {story: [] for story in USER_STORIES}
    for path, operations in schema["paths"].items():
        for method in METHODS:
            for story in operations.get(method, {}).get("x-user-stories", []):
                served[story].append(f"{method.upper()} {path}")
    schema["x-user-stories"] = {
        story: {**details, "operations": served[story]} for story, details in USER_STORIES.items()
    }
    schema["x-integrated-apis"] = INTEGRATED_APIS
    _document_common_errors(schema)
    _restore_exact_id_limits(schema)
    return schema


def install(app: FastAPI) -> None:
    """Serve the document above at /openapi.json and /docs, built once."""

    def openapi() -> dict:
        if app.openapi_schema is None:
            app.openapi_schema = build(app)
        return app.openapi_schema

    app.openapi = openapi
