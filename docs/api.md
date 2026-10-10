# API Reference — AI Multi-Channel Content Studio

Base URL: `http://localhost:8000`. All `/api/v1/*` routes (except register /
login / refresh) require `Authorization: Bearer <access_token>`.
Missing/invalid token → `401`. Error shape: `{"detail": "..."}`.

Auth: `POST /api/v1/auth/login` accepts **either** JSON
`{"email"|"username": "...", "password": "..."}` **or** OAuth2 password form
(`username` + `password`, as used by Swagger UI "Authorize").

Channels: `blog | linkedin | facebook | instagram` (validated, else `422`).

## Meta

### `GET /` — service info
Response `200`: `{"message": "AI Multi-Channel Content Studio API", "docs": "/docs"}`.

### `GET /health` — liveness
Response `200`: `{"status": "ok"}`.

## Auth (`/api/v1/auth`)

### `POST /api/v1/auth/register` — `201`
Body: `{"email": "a@x.com", "password": "secret12 (min 6)", "role": "creator|reviewer|admin" (default creator)}`.
Response `201`: `{"access_token", "refresh_token", "token_type": "bearer", "user": {"id","email","role","created_at"}}`.
Errors: `400 {"detail": "Email already registered"}`.

### `POST /api/v1/auth/login` — `200`
Body (JSON): `{"email": "...", "password": "..."}` (or `username` alias); or form `username/password`.
Response `200`: same `TokenPair` as register.
Errors: `401 {"detail": "Incorrect email or password"}` (also on missing fields); `422` on malformed JSON payload.

### `POST /api/v1/auth/refresh` — `200`
Body: `{"refresh_token": "..."}`.
Response `200`: `{"access_token", "token_type": "bearer"}`.
Errors: `401 {"detail": "Invalid refresh token"}` (bad signature, wrong type, unknown user).

### `GET /api/v1/auth/me` — `200` (auth)
Response: `{"id","email","role","created_at"}`.

## Brand kits (`/api/v1/brandkits`)

### `GET /api/v1/brandkits` (auth) — list
Response `200`: `[{BrandKitOut}]`.

### `POST /api/v1/brandkits` (creator, admin) — `201`
Body: `{"name": "Acme", "tone": "...", "banned_words": [], "glossary": {}, "hashtags": [], "cta_style": "..."}`.
Response `201`: `BrandKitOut` (`id, name, tone, banned_words, glossary, hashtags, cta_style, created_by, created_at`).
Errors: `403` when role is `reviewer`.

### `GET /api/v1/brandkits/{kit_id}` (auth)
Response `200`: `BrandKitOut`. Errors: `404 {"detail": "Brand kit not found"}`.

### `PUT /api/v1/brandkits/{kit_id}` · `PATCH /api/v1/brandkits/{kit_id}` (auth, owner-or-admin)
Body (all optional): `{"name","tone","banned_words","glossary","hashtags","cta_style"}`.
Response `200`: `BrandKitOut`.
Errors: `404` unknown id; `403 {"detail": "Insufficient permissions"}` when a non-admin edits someone else's kit.

### `DELETE /api/v1/brandkits/{kit_id}` (auth, owner-or-admin) — `204`
Errors: `404`; `403` same ownership rule.

## Campaigns (`/api/v1/campaigns`)

### `GET /api/v1/campaigns` (auth)
Response `200`: `[CampaignOut]` newest first.

### `POST /api/v1/campaigns` (auth) — `201`
Body: `{"title": "Launch", "brief": "...", "objectives": "...", "channels": ["blog","linkedin"], "brand_kit_id": "<uuid>|null"}`.
Response `201`: `CampaignOut` (`id, title, brief, objectives, channels, brand_kit_id, context {summary,pinned_facts,turns}, owner_id, created_at`).
Errors: `422` on invalid channel names.

### `GET /api/v1/campaigns/{campaign_id}` (auth)
Response `200`: `CampaignOut`. Errors: `404 {"detail": "Campaign not found"}`.

### `PUT /api/v1/campaigns/{campaign_id}` · `PATCH /...` (auth)
Body (all optional): `{"title","brief","objectives","channels","brand_kit_id"}`.
Response `200`: `CampaignOut`. Errors: `404`; `422` bad channels.

### `DELETE /api/v1/campaigns/{campaign_id}` (auth) — `204`
Errors: `404`.

### `POST /api/v1/campaigns/{campaign_id}/chat` (auth)
Body: `{"message": "...", "source_material": "line1\nline2 (optional)"}` — each non-empty source line is pinned as a fact.
Response `200`: `{"reply": "...", "core_message": {"text": "..."}, "pieces": [{"id","channel","status"}]}` (existing pieces).
Errors: `404` unknown campaign.

### `GET /api/v1/campaigns/{campaign_id}/messages` (auth)
Response `200`: `[{"id","campaign_id","role":"user|assistant","content","created_at"}]` chronological.
Errors: `404`.

### `POST /api/v1/campaigns/{campaign_id}/generate` (auth)
Body: `{"channels": ["blog","linkedin","facebook","instagram"]}` or `{}`/`{"channels": null}` to use the campaign's configured channels.
Response `200`: `{"core_message": {"text": "..."}, "pieces": [PieceOut...]}` (each new piece starts `draft` with version 1).
Errors: `404`; `400 {"detail": "No channels provided or configured"}` when neither body nor campaign defines channels; `422` on invalid channel.

## Content (`/api/v1/content`)

`PieceOut`: `{"id","campaign_id","channel","status","current_version_id","scheduled_at","created_at","updated_at"}`.
`PieceDetail = PieceOut + {versions[], comments[], audit[]}`.

### `GET /api/v1/content` (auth) — query `?campaign_id=&status=&channel=`
Response `200`: `[PieceOut]` newest first, filtered by any supplied params.

### `GET /api/v1/content/{piece_id}` (auth)
Response `200`: `PieceDetail` (versions ascending, comments/audit chronological).
Errors: `404 {"detail": "Content piece not found"}`.

### `POST /api/v1/content/{piece_id}/regenerate` (auth)
Body: `{"feedback": "... (optional)"}`.
Allowed only from `changes_requested` / `rejected` → creates next version and moves piece to `in_review`.
Response `200`: `PieceDetail`.
Errors: `404`; `400` with `{"detail": "Regenerate allowed only from changes_requested/rejected, not '<status>'"}` or other `IllegalTransition` text.

## Review (`/api/v1/review`)

### `POST /api/v1/review/{piece_id}/submit` (auth)
`draft → in_review`. Response `200`: `PieceOut`.
Errors: `404`; `400 {"detail": "Illegal transition from '<status>' to 'in_review'"}`.

### `POST /api/v1/review/{piece_id}/approve` (reviewer, admin)
`in_review → approved`. Response `200`: `PieceOut`.
Errors: `404`; `403` for `creator`; `400` illegal transition.

### `POST /api/v1/review/{piece_id}/reject` (reviewer, admin)
`in_review → rejected`. Response `200`: `PieceOut`.
Errors: `404`; `403` for `creator`; `400` illegal transition.

### `POST /api/v1/review/{piece_id}/request-changes` (reviewer, admin)
Body: `{"comment": "..."}` (required). Writes a `ReviewComment`, then `in_review → changes_requested`.
Response `200`: `PieceOut`.
Errors: `404`; `403` for `creator`; `400` illegal transition; `422` missing comment.

### `POST /api/v1/review/{piece_id}/comments` (auth) — `201`
Body: `{"body": "..."}`. Response `201`: `{"id","piece_id","author_id","body","created_at"}`.
Errors: `404` unknown piece.

### `GET /api/v1/review/{piece_id}/comments` (auth)
Response `200`: list of comments chronological. Errors: `404`.

## Schedule (`/api/v1/schedule`)

### `POST /api/v1/schedule/{piece_id}` (auth)
Body: `{"scheduled_at": "2026-01-01T10:00:00Z"}`.
Requires `approved` → sets `scheduled_at`, transitions `approved → scheduled`.
Response `200`: `PieceOut`.
Errors: `404`; `409 {"detail": "Only approved pieces can be scheduled (status=<status>)"}`; `400` illegal transition.

### `GET /api/v1/schedule` (auth) — query `?from=&to=` (datetimes)
Response `200`: `[PieceOut]` with `scheduled_at` set, ordered by `scheduled_at`, filtered by range when supplied.

## Audit (`/api/v1/audit`)

### `GET /api/v1/audit` (auth) — query `?piece_id=&campaign_id=`
Response `200`: `[{"id","piece_id","campaign_id","actor_id","from_status","to_status","comment","created_at"}]` newest first.

## Admin (`/api/v1/admin`, admin only)

### `GET /api/v1/admin/llm-health` (admin)
Response `200`: `{"mode": "fake|live", "tiers": [{"provider","model","cooling","healthy"}]}`.
Errors: `403` for creator/reviewer.

### `GET /api/v1/admin/llm-calls` (admin) — query `?limit=100`
Response `200`: `[{"id","provider","model","tokens","latency_ms","fallback_used","campaign_id","created_at"}]` newest first.
Errors: `403` for creator/reviewer.

## Status codes cheat-sheet

| Code | Meaning in this API |
|------|---------------------|
| 200 | OK (get, transitions, chat, generate, schedule) |
| 201 | Created (register, brandkit, campaign, comment) |
| 204 | Deleted (brandkit, campaign) |
| 400 | Bad state/transition (`IllegalTransition`), duplicate email, empty channels |
| 401 | Bad credentials, bad/expired/missing token, wrong token type |
| 403 | Authenticated but role not allowed (brandkit create, review approve/reject/request-changes, admin endpoints, чужой brandkit edit) |
| 404 | Unknown campaign / piece / brand kit |
| 409 | Schedule attempted on non-`approved` piece |
| 422 | Schema validation (bad channels, short password, bad email, missing required field) |
| 429 | Rate limit exceeded (`50/minute` on register/login) |

## v2 additions

### Access model
| Action | Who |
|---|---|
| Read a campaign / piece | campaign owner, reviewers, admins (others get `404`) |
| Edit, generate, submit, tweak, schedule | campaign owner or admin (`403` otherwise) |
| Approve / reject / request changes | reviewer or admin who does **not** own the campaign (`403` "You cannot review your own content") |
| Create teammates, change roles | admin only |

Self-registration always creates a `creator` unless `OPEN_ROLE_SIGNUP=true` (demo/tests only).
With `APP_ENV=production` the API refuses to start on a default `JWT_SECRET`, `CORS_ORIGINS=*`, or open role signup.
All timestamps are returned as explicit UTC (`...Z`).

### Generation
- `POST /api/v1/campaigns/{id}/generate/jobs` → `202 {id, status, steps}` — runs in the background; channels are generated in parallel.
- `GET /api/v1/jobs/{job_id}` → `{status: queued|running|done|failed, steps: {core, <channel>: queued|running|done|failed}, result, error}`.
- The core message is structured: `{headline, key_points[], facts[], audience, cta, text}`.
- Each channel returns 3 options in `versions[].grounding.options`; `grounding.flags` holds brand/channel checks
  (`too_long`, `too_short`, `hashtags`, `banned_word`) each with a `fix` instruction.
- Generating again archives the campaign's untouched drafts for those channels (`status=archived`, hidden from `GET /content` unless `status=archived`).
- Channels: `blog`, `linkedin`, `facebook`, `instagram`, `x`, `email`.

### Content
- `GET /api/v1/content` items include `body_preview` and `flag_count`.
- `POST /api/v1/content/{id}/select` `{index?, visual?: {gradient?, text?}, body?}` — pick an option, restyle the image, or hand-edit (draft / changes_requested / rejected only).
- `POST /api/v1/content/{id}/tweak` `{instruction}` — new version with 3 fresh options ("shorter", a flag's `fix`, …).
- `GET /api/v1/content/{id}/visual.png` — server-rendered gradient + text image at the channel's native size.

### Scheduling
- `POST /api/v1/schedule/{id}` also **reschedules** a `scheduled` piece and **retries** a `failed` one; past times return `400`.
- `POST /api/v1/schedule/{id}/cancel` — `scheduled → approved`.

### Team
- `PATCH /api/v1/team/members/{id}` `{role}` (admin).

### Insights
- `GET /api/v1/notifications` — status changes on your campaigns by others; for reviewers, new `in_review` items.
- `GET /api/v1/analytics/summary` — pipeline counts, approval rate, avg hours to approval, mock engagement for published posts, LLM usage (staff only).
