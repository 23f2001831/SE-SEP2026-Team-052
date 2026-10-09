# Architecture — AI Multi-Channel Content Studio

Source of truth: `backend/app/*` on branch `test-demo`.

## 1. Campaign-first model

Everything hangs off a **Campaign**. A campaign owns the brief, objectives,
target channels, optional brand kit, conversational context, and all generated
content pieces.

- `Campaign` (`backend/app/models/campaign.py`): `title`, `brief`,
  `objectives`, `channels` (JSON list, validated against
  `blog | linkedin | facebook | instagram`), `brand_kit_id`,
  `context` (JSONB, see §3), `owner_id`.
- `ContentPiece` (`backend/app/models/content.py`): `campaign_id`, `channel`,
  `status`, `current_version_id`, `scheduled_at`. One row per channel variant.
- `ContentVersion`: immutable body + `core_message` + `grounding` snapshots,
  `version_number` increments on regenerate.
- `ChatMessage`: persisted user/assistant turns per campaign (chat history
  table, separate from the JSONB rolling window).
- `BrandKit`: reusable voice definition (`tone`, `banned_words`, `glossary`,
  `hashtags`, `cta_style`).
- `ReviewComment`, `AuditLog`, `PublishAttempt`, `LLMCall`: supporting tables.

Flow: create campaign → chat/refine → `POST /campaigns/{id}/generate` →
per-channel `ContentPiece` rows in `draft` → HITL review → schedule →
scheduler publishes.

## 2. Two-stage generation (`backend/app/services/generation.py`)

`generate_campaign_content(db, campaign, channels, user_id, llm)`:

**Stage 1 — core message.** Builds a prompt from title + brief + objectives +
pinned facts from context memory and calls `llm.generate(...)`. Result stored
as `core_message = {"text": core_text}` (shared by all variants).

**Stage 2 — channel variants.** For each channel, builds a variant prompt:

```
Core message: <core_text>
Channel: <channel>
Constraint: <CHANNEL_CONSTRAINTS[channel]>
<brand brief from BrandKit or "neutral tone" fallback>
Write the <channel> variant now.
```

Channel constraints (`CHANNEL_CONSTRAINTS`):

| Channel   | Constraint                                                      |
|-----------|-----------------------------------------------------------------|
| blog      | long-form, 600+ words, headings, SEO-friendly                    |
| linkedin  | professional, 150–300 words, hook first line, ≤3 hashtags       |
| facebook  | casual friendly, 80–150 words, conversational, one CTA           |
| instagram | short/punchy, <60 words, energetic, end with hashtags           |

Each variant creates `ContentPiece(status="draft")` + `ContentVersion(v1)` +
audit entry (`None → draft`, comment `"created"`). Context memory gets an
assistant turn `"Generated N variants: ..."`.

**Regenerate** (`regenerate_piece`): only from `changes_requested`/`rejected`.
Transitions to `regenerating`, prompts LLM with previous body + reviewer
feedback, writes `version_number = max+1`, then transitions to `in_review`.

## 3. Context memory — JSONB (`backend/app/services/context_memory.py`)

`campaign.context` shape:

```json
{"summary": "", "pinned_facts": [], "turns": [{"role": "user|assistant", "content": "..."}]}
```

- `get_context(campaign)`: fills defaults for missing keys.
- `append_turn(ctx, role, content)` → `compact(ctx)`.
- `compact`: keeps last `MAX_TURNS = 10` turns; older turns are folded into
  `summary` via `summarize_text` (first `SUMMARY_LIMIT = 500` chars, word-safe).
- `pin_fact`: dedup-append to `pinned_facts`. Chat endpoint pins each
  non-empty line of `source_material`; generation cites pinned facts in
  `grounding.citations`.
- Chat prompt includes title, brief, summary, pinned facts, last 10 turns.

## 4. Content state machine (`backend/app/services/workflow.py`)

Allowed transitions (`ALLOWED`):

```
draft             -> in_review
in_review         -> approved | rejected | changes_requested
approved          -> scheduled
rejected          -> draft | in_review | regenerating
changes_requested -> regenerating | draft
regenerating      -> in_review
scheduled         -> published | failed | approved
published         -> (terminal)
failed            -> scheduled
```

```
                  ┌──────────┐  submit   ┌───────────┐ approve ┌──────────┐ schedule ┌───────────┐
                  │  draft   │ ────────► │ in_review │ ──────► │ approved │ ───────► │ scheduled │
                  └──────────┘           └───────────┘        └──────────┘          └─────┬─────┘
                       ▲                  │     │ ▲                                               │ publish/fail
                       │                  │     │ │ request-changes / reject                  ┌───────────┐
                       │                  ▼     ▼ │ regenerating cycle                        │ published │
                       │           ┌──────────────────┐ ──► ┌──────────────┐ ──► in_review ──┘ / ┌────────┐
                       └────────── │ changes_requested│     │ regenerating │                    │ failed │ ──► scheduled (retry)
                                   │ / rejected       │     └──────────────┘                    └────────┘
                                   └──────────────────┘         (regenerate endpoint)
```

- `transition(db, piece, to_status, actor_id, comment)`: validates against
  `ALLOWED`, raises `IllegalTransition` → API maps to **400**. Writes an
  `AuditLog` row (`piece_id`, `campaign_id`, `actor_id`, `from_status`,
  `to_status`, `comment`), commits, refreshes.
- Schedule endpoint adds a guard: `piece.status != "approved"` → **409**
  (must be approved before scheduling), then transitions `approved → scheduled`.
- Review endpoints map to transitions: `submit → in_review`,
  `approve → approved`, `reject → rejected`, `request-changes → changes_requested`
  (also writes a `ReviewComment` first).

## 5. LLM waterfall with cooldown TTL (`backend/app/services/llm/router.py`)

`LLMRouter.tiers` parsed from `Settings.LLM_TIERS`
(`"provider:model"` CSV; default: 2× openrouter free + gemini flash + groq).
`get_tiers()` falls back to `[{provider: fake, model: fake}]`.

`generate(prompt, system, campaign_id, db)`:

1. If `LLM_MODE == "fake"` or `TESTING == "1"` → every tier resolves to
   `FakeProvider` (deterministic, no network).
2. Else resolve per provider name: `openrouter` → `OpenRouterProvider`,
   `gemini` → `GeminiProvider`, `groq` → `GroqProvider`, unknown → `FakeProvider`.
3. Try tiers **in order**. Skip providers in cooldown (`_is_cooling`).
4. On `ProviderError` with `status is None` or in
   `RETRYABLE_STATUSES = {429, 500, 502, 503, 504, 599}` → mark provider
   cooling for `COOLDOWN_TTL_SECONDS = 60` and try next tier.
5. Every attempt is logged to `llm_calls` (best-effort commit/rollback):
   `provider, model, tokens ≈ len(text)//4, latency_ms, fallback_used,
   campaign_id`. Raises last error if all tiers fail; `ProviderError("no LLM
   tiers available")` if everything is cooling.
6. `get_health()` → `[{provider, model, cooling, healthy}]`, served by
   `GET /admin/llm-health`.

## 6. Scheduler — APScheduler (`backend/app/scheduler.py`)

- `AsyncIOScheduler`, started in FastAPI `lifespan` (`start_scheduler`),
  stopped on shutdown. One job: `poll_and_publish` every **30s**
  (`id="publish-due"`).
- Each tick: query `ContentPiece` where `status == "scheduled"` and
  `scheduled_at <= utcnow()`. For each: load current version body, call
  `MockPublisher.publish(piece_id, body)`, insert `PublishAttempt`
  (`publisher, success, response`), then transition to `published` on success
  or `failed` on exception/error response (transition errors rolled back).

## 7. MockPublisher vs stubs (`backend/app/services/publishers/`)

| Publisher             | `name`     | Behaviour                                              |
|-----------------------|------------|--------------------------------------------------------|
| `MockPublisher`       | `mock`     | `await sleep(0.01)`, returns `(True, "mock-published:{id}")` — the only one wired into the scheduler |
| `LinkedinStubPublisher` | `linkedin` | raises `NotImplementedError("stub for later")`         |
| `MetaStubPublisher`   | `meta`     | raises `NotImplementedError("stub for later")`         |

Real channel publishers (LinkedIn/Meta APIs) plug in behind `BasePublisher`
(`publish(piece_id, body) -> (bool, str)`) without touching the scheduler loop.

## 8. RBAC matrix

Enforced by `require_role(*roles)` (`backend/app/core/deps.py`); anything
else requires any valid Bearer access token (`get_current_user`). Missing /
invalid token → 401; wrong role → **403 `"Insufficient permissions"`**.

| Area | Endpoint(s) | Creator | Reviewer | Admin |
|------|-------------|---------|----------|-------|
| auth | register/login/refresh/me | ✅ | ✅ | ✅ |
| brandkits | list/get/update/delete | ✅ (update/delete: owner-only unless admin) | ✅ (update/delete: owner-only unless admin) | ✅ (any) |
| brandkits | **create** (`require_role("creator","admin")`) | ✅ | ❌ 403 | ✅ |
| campaigns | CRUD/chat/messages/generate | ✅ | ✅ | ✅ |
| content | list/get/regenerate/comments | ✅ | ✅ | ✅ |
| review | submit | ✅ | ✅ | ✅ |
| review | **approve / reject / request-changes** (`reviewer, admin`) | ❌ 403 | ✅ | ✅ |
| schedule | schedule/list | ✅ | ✅ | ✅ |
| audit | list | ✅ | ✅ | ✅ |
| admin | **llm-health / llm-calls** (`admin`) | ❌ 403 | ❌ 403 | ✅ |

Additional guards: brandkit update/delete checks `_check_owner_or_admin`
(non-admin can only mutate kits they created) → 403 otherwise.
