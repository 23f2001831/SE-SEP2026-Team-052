# M1 Requirements — AI Multi-Channel Content Studio

Scope: first milestone (M1). Minimal, testable, demo-able.

## Roles

- **Creator**: owns campaigns and drafts. Can register/login, manage own brand
  kits, create/edit campaigns, chat with the campaign assistant, generate
  channel variants, submit drafts for review, comment, regenerate after
  feedback, and schedule approved pieces.
- **Reviewer**: quality gate. Can view campaigns/pieces, comment,
  approve / reject / request-changes. Cannot approve own... (not enforced in
  M1 — any reviewer/admin may approve). Cannot create brand kits or use admin
  endpoints.
- **Admin**: operations. All reviewer powers plus LLM health/call monitoring
  (`GET /admin/llm-health`, `GET /admin/llm-calls`) and editing any brand kit.

## User stories

### Creator
1. As a Creator I can register (`creator` role) and log in, so my campaigns
   are owned by me. (Accept: `POST /auth/register → 201 TokenPair`.)
2. As a Creator I can create a brand kit (tone, banned words, glossary,
   hashtags, CTA) and attach it to a campaign, so outputs respect the brand.
   (Accept: `POST /brandkits → 201`; campaign `brand_kit_id` persisted.)
3. As a Creator I can create a campaign with title/brief/objectives/channels,
   so work is organized campaign-first. (Accept: `POST /campaigns → 201`.)
4. As a Creator I can chat with the campaign assistant (with optional source
   material that gets pinned as facts), so the brief is refined before
   generation. (Accept: `POST /campaigns/{id}/chat` returns `reply` +
   `core_message` + piece summaries.)
5. As a Creator I can generate variants for blog/LinkedIn/Facebook/Instagram
   in one call, so each channel gets on-brand copy. (Accept:
   `POST /campaigns/{id}/generate` returns `core_message` + N `draft` pieces.)
6. As a Creator I can submit a draft for review, so the HITL loop starts.
   (Accept: `draft → in_review`, audit row written.)
7. As a Creator I can regenerate a piece after reviewer feedback, so I get a
   new version without losing history. (Accept: new `ContentVersion`,
   piece back to `in_review`.)
8. As a Creator I can schedule an approved piece, so publishing is hands-off.
   (Accept: `approved → scheduled` with `scheduled_at`; scheduler publishes
   when due.)

### Reviewer
9. As a Reviewer I can list/get pieces and comments, so I can triage the queue.
   (Accept: `GET /content`, `GET /content/{id}`, `GET /review/{id}/comments`.)
10. As a Reviewer I can approve a piece, so good copy moves forward.
    (Accept: `in_review → approved`.)
11. As a Reviewer I can reject or request changes with a comment, so bad copy
    never publishes silently. (Accept: `→ rejected` / `→ changes_requested`
    + `ReviewComment` persisted.)
12. As a Reviewer I get `403` on admin/brandkit-create endpoints, so privilege
    boundaries hold.

### Admin
13. As an Admin I can check LLM health and recent LLM calls, so I can see
    provider cooldowns and fallback usage. (Accept:
    `GET /admin/llm-health`, `GET /admin/llm-calls`.)
14. As an Admin I can edit/delete any brand kit, so orphaned kits stay
    maintainable.

## HITL requirement (hard gate)

No piece may publish without human approval. Enforced by the state machine
(`backend/app/services/workflow.py`) + schedule guard:

- `scheduled` is reachable **only** from `approved`.
- `POST /schedule/{id}` returns `409` unless `status == "approved"`.
- `approve` requires `reviewer`/`admin` role (`403` for creators).
- Scheduler only picks up `status == "scheduled"` rows past `scheduled_at`;
  every transition writes an `AuditLog` row (who, from → to, when).

## Consistency requirement

All channel variants derive from one shared core message:

- Generation is two-stage: one core-message LLM call, then one variant call
  per channel grounded on that core message + brand kit + pinned facts.
- `ContentVersion.core_message` snapshots the core message per version;
  `grounding.citations` records pinned facts used.
- Context memory (`campaign.context` JSONB: summary + pinned facts + last 10
  turns) keeps chat, core message, and variants aligned; regeneration must
  "keep the core message, address the feedback."

## M1 acceptance checklist

- [ ] `docker compose up` serves API (:8000), DB (:5432), web (:5173).
- [ ] Creator → campaign → chat → generate (4 channels) → submit →
      reviewer approve → schedule → auto-publish works end-to-end (see
      Postman collection `docs/postman/SE-Studio.postman_collection.json`).
- [ ] Illegal transitions return `400`; schedule-before-approval `409`;
      forbidden roles `403` (covered by `backend/tests/`).
- [ ] `pytest` green with `TESTING=1` (fake LLM, sqlite).
- [ ] CI (`.github/workflows/ci.yml`) runs lint + pytest + frontend build on
      `test-demo`.
