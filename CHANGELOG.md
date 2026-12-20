# Changelog

The ledger of every change to this repository: on which branch, by whom (and with whom), reviewed by whom, in which pull request, and what it did. Rows are grouped by date (IST), newest first.

**How it's maintained** (full rules in [CONTRIBUTING.md](CONTRIBUTING.md#the-changelog-ledger)):

- Before asking for review, run `python scripts/changelog.py add --pr <n>` and commit `CHANGELOG.md` on its own. Don't type rows by hand.
- Commits that only update this file aren't listed, because they can't contain their own id. Merge commits aren't listed either; the PR column shows where each change was merged.
- The Reviewers column comes from GitHub's review record. The script fills it in, so it can change on older rows as PRs are reviewed.
- The ledger is append-only. Don't rewrite or delete other people's rows.

## Branches

| Branch | Status |
|---|---|
| `develop` | Base branch. Every pull request targets it |
| `main` | Frozen. Nothing is merged into it |
| `test-demo` | Frozen reference implementation from before M2 (the October rows below are from it) |

## Milestones

Updated at each submission, after the tag is pushed.

| Milestone | Focus | Deadline | Tag | Pull requests |
|---|---|---|---|---|
| M1 | Identify user requirements | 2026-10-25 | — | — |
| M2 | Scheduling and design | 2026-11-08 | `m2` (pending) | #1–#6 and the process PRs |
| M3 (Sprint 1) | API endpoints, test cases, user testing | 2026-11-22 | `m3` | #22–#29 |
| M4 (Sprint 2) | API endpoints, test cases, user testing | 2026-12-06 | | |
| M5 | Final report and working product | 2026-12-20 | | |

## Ledger

<!-- ledger:start -->
### 2026-12-20

| Commit | Branch | Author | Reviewers | PR | Message |
|---|---|---|---|---|---|
| `ae65ed2` | `docs/m5/revised-user-stories` | Raunak Dey | — | #51 | docs(m5): bring the README up to the M5 build |
| `d9e2288` | `docs/m5/revised-user-stories` | Raunak Dey | — | #51 | docs(m5): describe the user stories as built |

### 2026-12-16

| Commit | Branch | Author | Reviewers | PR | Message |
|---|---|---|---|---|---|
| `a0207f5` | `fix/m5/ui-security-polish` | Raunak Dey | Kirandwip Paul | #45 | docs(m5): describe the M5 build in the README |

### 2026-12-15

| Commit | Branch | Author | Reviewers | PR | Message |
|---|---|---|---|---|---|
| `6f450f4` | `fix/m5/ui-security-polish` | Raunak Dey | Kirandwip Paul | #45 | fix(changelog): don't credit the Vercel bot as a reviewer |
| `6f6420d` | `fix/m5/ui-security-polish` | Raunak Dey | Kirandwip Paul | #45 | feat(m5): edit dates, move posts and load more in the app |
| `3f2f809` | `fix/m5/ui-security-polish` | Raunak Dey | Kirandwip Paul | #45 | feat(m5): calendar dates, publishing and paging from the database |
| `fd8f462` | `fix/m5/ui-security-polish` | Raunak Dey | Kirandwip Paul | #45 | fix(m5): send ids as JSON numbers and accept only integers |
| `56e83b4` | `fix/m5/ui-security-polish` | Raunak Dey | Kirandwip Paul | #45 | fix(m5): keep the sign-in logo clear of the form on short windows |
| `ed221f3` | `fix/m5/ui-security-polish` | Raunak Dey | Kirandwip Paul | #45 | feat(m5): confirm actions with toasts and load pages on demand |
| `804b582` | `fix/m5/ui-security-polish` | Raunak Dey | Kirandwip Paul | #45 | fix(m5): security headers, request size limit and sign-in limits |
| `ae3512d` | `fix/m5/ui-security-polish` | Raunak Dey | Kirandwip Paul | #45 | fix(m5): readable contrast in both themes and labelled sign-in fields |

### 2026-12-09

| Commit | Branch | Author | Reviewers | PR | Message |
|---|---|---|---|---|---|
| `6f1ba65` | `fix/m4/backend-hardening` | Raunak Dey | Kirandwip Paul | #42 | fix(m4): document trimmed text rules and keep plain error messages |
| `642f70b` | `fix/m4/backend-hardening` | Raunak Dey | Kirandwip Paul | #42 | fix(m4): document number limits as minimum and maximum |
| `9cfe3f4` | `fix/m4/backend-hardening` | Raunak Dey | Kirandwip Paul | #42 | chore(m4): ignore Schemathesis output, editor settings and env files |
| `62a7bd0` | `fix/m4/backend-hardening` | Raunak Dey | Kirandwip Paul | #42 | fix(m4): align month, hashtag, channel and reason rules with the API |
| `68821d2` | `fix/m4/backend-hardening` | Raunak Dey | Kirandwip Paul | #42 | fix(m4): document the 400 and both 422 error bodies |
| `3a8c793` | `fix/m4/backend-hardening` | Raunak Dey | Kirandwip Paul | #42 | fix(m4): bound ids and reject true or false as numbers |

### 2026-12-08

| Commit | Branch | Author | Reviewers | PR | Message |
|---|---|---|---|---|---|
| `1c344ea` | `feat/m4/manager-signoff` | Raunak Dey | — | #35 | chore(m4): ledger credits PR reviewers and maps names with .mailmap |
| `99d8d9a` | `feat/m4/manager-signoff` | Raunak Dey | — | #35 | chore(m4): remove a duplicate test stub and an unused seed variable |

### 2026-12-07

| Commit | Branch | Author | Reviewers | PR | Message |
|---|---|---|---|---|---|
| `e94a2b6` | `feat/m4/manager-signoff` | Kirandwip Paul | Raunak Dey | #35 | docs(m4): setup for WSL, Fedora and macOS, live mode first, how a post gets approved |
| `4a6ff29` | `feat/m4/manager-signoff` | Kirandwip Paul | Raunak Dey | #35 | build(m4): scripts/dev.sh sets up and runs the API and the app |
| `0ccc92d` | `feat/m4/manager-signoff` | Kirandwip Paul | Raunak Dey | #35 | ci(m4): Node 22 for Vite 8, npm audit and the demo build |
| `9aae367` | `feat/m4/manager-signoff` | Kirandwip Paul | Raunak Dey | #35 | build(m4): pin frontend versions, npm audit clean, dev:demo and build:demo scripts |
| `f683aac` | `feat/m4/manager-signoff` | Kirandwip Paul | Raunak Dey | #35 | style(m4): identical icon borders and headings that don't repeat the navbar |
| `07e11f0` | `feat/m4/manager-signoff` | Kirandwip Paul | Raunak Dey | #35 | feat(m4): platform console pages, role redirects, invite link and join page, error boundary |
| `1a6010d` | `feat/m4/manager-signoff` | Kirandwip Paul | Raunak Dey | #35 | feat(m4): decision bar, sign-off and suggested edits in the review board, studio and demo |
| `1b73993` | `feat/m4/manager-signoff` | Kirandwip Paul | Raunak Dey | #35 | build(m4): bump backend packages to current patch releases |
| `c0f9da6` | `feat/m4/manager-signoff` | Kirandwip Paul | Raunak Dey | #35 | docs(m4): API document lists the local server and a Trying it out section |
| `2e3541f` | `feat/m4/manager-signoff` | Kirandwip Paul | Raunak Dey | #35 | fix(m4): accept pasted Bearer tokens, distinct 401 messages, SQLite path relative to backend |
| `c236811` | `feat/m4/manager-signoff` | Kirandwip Paul | Raunak Dey | #35 | feat(m4): platform console API, calendar and insights on the database, invite tokens |
| `03f60c5` | `feat/m4/manager-signoff` | Kirandwip Paul | Raunak Dey | #35 | feat(m4): manager-led campaigns, manager sign-off and suggested edits in the API |
| `07ed87b` | `feat/m4/campaign-edit` | Kirandwip Paul | — | #32 | fix(m4): dialogs scroll when they are taller than the screen |
| `4df850d` | `feat/m4/campaign-edit` | Kirandwip Paul | — | #32 | feat(m4): edit and delete a campaign from the studio |
| `272d314` | `feat/m4/copilot-brief-help` | Kirandwip Paul | Raunak Dey | #33 | feat(m4): demo copilot asks for missing fields and suggests them too |
| `494c226` | `feat/m4/copilot-brief-help` | Kirandwip Paul | Raunak Dey | #33 | feat(m4): copilot replies show formatting and add-to-brief buttons |
| `bf5db72` | `feat/m4/copilot-brief-help` | Kirandwip Paul | Raunak Dey | #33 | feat(m4): copilot asks only for missing brief fields and suggests values for them |
| `327b3e3` | `feat/m4/generation` | Kirandwip Paul | — | #31 | docs(m4): README covers post generation |
| `7c59779` | `feat/m4/generation` | Kirandwip Paul | — | #31 | feat(m4): the new-campaign form asks for the offer |
| `375635f` | `feat/m4/generation` | Kirandwip Paul | — | #31 | feat(m4): generate posts, then select, edit, refine, regenerate and submit |
| `bf380b0` | `feat/m4/generation` | Kirandwip Paul | — | #31 | feat(m4): generation service: core message, then three options per channel |
| `8cbb530` | `feat/m4/live-frontend` | Kirandwip Paul | — | #30 | feat(m4): the frontend uses the real API by default and keeps you signed in |
| `cb8317b` | `feat/m4/live-frontend` | Kirandwip Paul | — | #30 | fix(m4): one cache key per campaign, whatever type the id has |
| `fef2fa8` | `feat/m4/live-frontend` | Kirandwip Paul | — | #30 | feat(m4): notifications for review requests, decisions and comments |
| `abdbd4a` | `feat/m4/live-frontend` | Kirandwip Paul | — | #30 | fix(m4): studio pins and copilot chat use the real endpoints |
| `3c8ad72` | `feat/m4/live-frontend` | Kirandwip Paul | — | #30 | feat(m4): campaign detail carries full posts, the chat and the brand kit |

### 2026-11-24

| Commit | Branch | Author | Reviewers | PR | Message |
|---|---|---|---|---|---|
| `bf5e7bf` | `docs/m3/api-spec` | Raunak Dey | Rishav Bairagya | #29 | docs(m3): README covers the database APIs, AI providers and the YAML |
| `f63b314` | `docs/m3/api-spec` | Raunak Dey | Rishav Bairagya | #29 | docs(m3): Sprint 1 feedback record and the Sprint 2 plan |
| `bd8d9ed` | `docs/m3/api-spec` | Raunak Dey | Rishav Bairagya | #29 | docs(m3): test-case table and the defect the tests found |
| `1e17ea3` | `docs/m3/api-spec` | Raunak Dey | Rishav Bairagya | #29 | test(m3): record requests that raise in the test-case table |
| `2838323` | `docs/m3/api-spec` | Raunak Dey | Rishav Bairagya | #29 | test(m3): every endpoint described and the YAML kept current |
| `ea1da61` | `docs/m3/api-spec` | Raunak Dey | Rishav Bairagya | #29 | docs(m3): export the API document to docs/api/openapi.yaml |
| `bdf800d` | `docs/m3/api-spec` | Raunak Dey | Rishav Bairagya | #29 | docs(m3): user stories, tags and GenAI APIs in the API document |
| `4665678` | `feat/m3/review-db` | Shaurya Rathi | Raunak Dey | #28 | test(m3): review decisions, history, comments and flags on the database |
| `1da6938` | `feat/m3/review-db` | Shaurya Rathi | Raunak Dey | #28 | feat(m3): review board on the database with recorded decisions |
| `0a5bb04` | `feat/m3/brand-kits` | Raunak Dey | — | #25 | fix(m3): refuse SVGs that animate or rewrite attributes |
| `0f145be` | `feat/m3/brand-kits` | Sohini Singha Chowdhury | Raunak Dey | #25 | test(m3): cover SVG safety, logo limits, text rules and brand-kit permissions |
| `480ba2e` | `feat/m3/brand-kits` | Sohini Singha Chowdhury | Raunak Dey | #25 | fix(m3): refuse unsafe SVGs, cap logos per kit and reject blank labels and corrections |
| `1b4bc90` | `feat/m3/copilot` | Raunak Dey | — | #26 | fix(m3): default Groq model to openai/gpt-oss-20b |
| `88ceb45` | `feat/m3/copilot` | Kirandwip Paul | Raunak Dey | #26 | fix(m3): default Gemini model to gemini-3.6-flash |
| `6f1acd5` | `feat/m3/copilot` | Kirandwip Paul | Raunak Dey | #26 | fix(m3): mark the answer as a fallback when a cooling provider was skipped |
| `5de55a5` | `feat/m3/copilot` | Kirandwip Paul | Raunak Dey | #26 | test(m3): copilot, pins, context budget and provider fallback |
| `b9f9773` | `feat/m3/copilot` | Kirandwip Paul | Raunak Dey | #26 | feat(m3): campaign copilot chat, pinned facts and the context view |
| `0d68324` | `feat/m3/copilot` | Kirandwip Paul | Raunak Dey | #26 | feat(m3): generation context from the brand kit, corrections and brief |
| `a495a79` | `feat/m3/copilot` | Kirandwip Paul | Raunak Dey | #26 | feat(m3): model router with provider fallback and a call log |
| `f0a9b67` | `feat/m3/campaigns` | Kirandwip Paul | Raunak Dey | #27 | fix(m3): make the campaign delete test read the database, not its cache |
| `56b3b33` | `feat/m3/campaigns` | Kirandwip Paul | Raunak Dey | #27 | test(m3): campaign briefs, permissions and the brief check |
| `0403976` | `feat/m3/campaigns` | Kirandwip Paul | Raunak Dey | #27 | feat(m3): campaign briefs: create, edit, delete and the brief check |

### 2026-11-23

| Commit | Branch | Author | Reviewers | PR | Message |
|---|---|---|---|---|---|
| `154f904` | `feat/m3/brand-kits` | Sohini Singha Chowdhury | Raunak Dey | #25 | test(m3): workspace settings on the database |
| `6cddefb` | `feat/m3/brand-kits` | Sohini Singha Chowdhury | Raunak Dey | #25 | test(m3): brand kits, logo uploads, corrections and the check |
| `b544d88` | `feat/m3/brand-kits` | Sohini Singha Chowdhury | Raunak Dey | #25 | refactor(m3): workspace settings read and write the database |
| `645d80d` | `feat/m3/brand-kits` | Sohini Singha Chowdhury | Raunak Dey | #25 | feat(m3): brand-kit endpoints with logos, saved corrections and the check |
| `625ae21` | `feat/m3/team-invites` | Sohini Singha Chowdhury | Kirandwip Paul | #24 | test(m3): cover the invite edge cases and the new guards |
| `fba6b23` | `feat/m3/team-invites` | Sohini Singha Chowdhury | Kirandwip Paul | #24 | fix(m3): harden invite accepting and the last-Manager check |

### 2026-11-22

| Commit | Branch | Author | Reviewers | PR | Message |
|---|---|---|---|---|---|
| `6bc956e` | `feat/m3/team-invites` | Sohini Singha Chowdhury | Kirandwip Paul | #24 | test(m3): invites, accepting, role changes and removal |
| `0f4b608` | `feat/m3/team-invites` | Sohini Singha Chowdhury | Kirandwip Paul | #24 | feat(m3): team management on the database: invites, roles and removal |
| `62d7c44` | `feat/m3/team-invites` | Sohini Singha Chowdhury | Kirandwip Paul | #24 | fix(m3): the demo invite in the seed can't be redeemed |

### 2026-11-18

| Commit | Branch | Author | Reviewers | PR | Message |
|---|---|---|---|---|---|
| `7d3ce86` | `feat/m3/auth-access` | Raunak Dey | Kirandwip Paul | #23 | refactor(m3): serve every router module in app/api/v1 automatically |
| `e642056` | `feat/m3/auth-access` | Raunak Dey | Kirandwip Paul | #23 | docs(m3): run the API on a database, with migrations and the seed |
| `ae428b5` | `feat/m3/auth-access` | Raunak Dey | Kirandwip Paul | #23 | test(m3): tab tests run on the seeded database |
| `14834a8` | `feat/m3/auth-access` | Raunak Dey | Kirandwip Paul | #23 | test(m3): every route checked for workspace isolation and sign-in |
| `5197bfb` | `feat/m3/auth-access` | Raunak Dey | Kirandwip Paul | #23 | test(m3): sign-up, sign-in, tokens and suspension |
| `805eada` | `feat/m3/auth-access` | Raunak Dey | Kirandwip Paul | #23 | refactor(m3): existing routes use the database-backed caller |
| `c4d7063` | `feat/m3/auth-access` | Raunak Dey | Kirandwip Paul | #23 | feat(m3): sign-up, sign-in, refresh and sign-out on the database |
| `ca035b8` | `feat/m3/auth-access` | Raunak Dey | Kirandwip Paul | #23 | feat(m3): access policy for members, roles and the platform admin |
| `0dbdc60` | `feat/m3/auth-access` | Raunak Dey | Kirandwip Paul | #23 | feat(m3): signed access tokens and single-use refresh tokens |
| `d378660` | `feat/m3/database` | Raunak Dey | Sohini Singha Chowdhury | #22 | test(m3): tests ignore backend/.env and the shell's settings |
| `b286031` | `feat/m3/database` | Raunak Dey | Sohini Singha Chowdhury | #22 | fix(m3): map async and legacy database drivers to psycopg |
| `024c14d` | `feat/m3/database` | Raunak Dey | Sohini Singha Chowdhury | #22 | ci(m3): run migrations, the seed and the tests on PostgreSQL |
| `b673c1c` | `feat/m3/database` | Raunak Dey | Sohini Singha Chowdhury | #22 | test(m3): brand check flags for words, length and hashtags |
| `ad8c036` | `feat/m3/database` | Raunak Dey | Sohini Singha Chowdhury | #22 | test(m3): migration, constraints, cascades and the demo seed |
| `f4e922d` | `feat/m3/database` | Raunak Dey | Sohini Singha Chowdhury | #22 | test(m3): fresh database per test and a recorder for the test-case table |
| `6e1f2ee` | `feat/m3/database` | Raunak Dey | Sohini Singha Chowdhury | #22 | feat(m3): deterministic brand and channel check |
| `e962d7b` | `feat/m3/database` | Raunak Dey | Sohini Singha Chowdhury | #22 | feat(m3): seed command with the demo workspaces, people and posts |
| `a84bfb3` | `feat/m3/database` | Raunak Dey | Sohini Singha Chowdhury | #22 | feat(m3): Alembic migration for the initial schema |
| `1a036bb` | `feat/m3/database` | Raunak Dey | Sohini Singha Chowdhury | #22 | feat(m3): database models for workspaces, brand kits, campaigns and content |
| `8ea4ae9` | `feat/m3/database` | Raunak Dey | Sohini Singha Chowdhury | #22 | feat(m3): settings from the environment and a database session |
| `8004a8a` | `feat/m3/database` | Raunak Dey | Sohini Singha Chowdhury | #22 | build(m3): pin backend dependencies and add the database stack |

### 2026-11-07

| Commit | Branch | Author | Reviewers | PR | Message |
|---|---|---|---|---|---|
| `b9fec48` | `docs/m2/readme-roles-home` | Raunak Dey | Sohini Singha Chowdhury | #19 | docs(m2): README matches the leaner Manager home |
| `5be94b3` | `fix/m2/clean-ui-copy` | Raunak Dey | Sohini Singha Chowdhury | #16 | fix(m2): leaner Manager home without the duplicate activity feed |
| `f84fa38` | `fix/m2/clean-ui-copy` | Raunak Dey | Sohini Singha Chowdhury | #16 | fix(m2): review cards fold history and comments into one toggle |
| `d60c07a` | `fix/m2/clean-ui-copy` | Raunak Dey | Sohini Singha Chowdhury | #16 | fix(m2): simpler landing page without floating chips or marquee |
| `7121624` | `fix/m2/clean-ui-copy` | Raunak Dey | Sohini Singha Chowdhury | #16 | fix(m2): plain wording instead of slang and emoji in the app |
| `8fc3e20` | `feat/m2/demo-frontend` | Raunak Dey | Sohini Singha Chowdhury | #13 | fix(m2): no blank page when leaving the studio after a role switch |
| `3679af0` | `feat/m2/demo-frontend` | Raunak Dey | Sohini Singha Chowdhury | #13 | docs(m2): README covers demo mode and what the M2 frontend includes |
| `8581406` | `feat/m2/demo-frontend` | Raunak Dey | Sohini Singha Chowdhury | #13 | style(m2): purple accent turns cobalt in dark mode; light mode unchanged |
| `9691486` | `feat/m2/demo-frontend` | Raunak Dey | Sohini Singha Chowdhury | #13 | fix(m2): switching role keeps you on campaign pages |
| `8fa78bb` | `feat/m2/demo-frontend` | Raunak Dey | Sohini Singha Chowdhury | #13 | fix(m2): copilot scrolls its own chat box, not the page |
| `28cf4d7` | `feat/m2/demo-frontend` | Raunak Dey | Sohini Singha Chowdhury | #13 | fix(m2): no sideways scrolling on phones |
| `0d346c7` | `feat/m2/demo-frontend` | Raunak Dey | Sohini Singha Chowdhury | #13 | feat(m2): notifications bell in the header |
| `0a9ff9c` | `feat/m2/demo-frontend` | Raunak Dey | Sohini Singha Chowdhury | #13 | feat(m2): review cards show flags, diffs, versions and comments |
| `d3ec5af` | `feat/m2/demo-frontend` | Raunak Dey | Sohini Singha Chowdhury | #13 | feat(m2): role-specific home pages for Creator, Approver and Manager |
| `d7d19f2` | `feat/m2/demo-frontend` | Raunak Dey | Sohini Singha Chowdhury | #13 | feat(m2): platform console with reports, users, workspaces and audit |
| `e5106db` | `feat/m2/demo-frontend` | Raunak Dey | Sohini Singha Chowdhury | #13 | style(m2): keep status badges on one line |
| `0e27386` | `feat/m2/demo-frontend` | Raunak Dey | Sohini Singha Chowdhury | #13 | refactor(m2): share the relative-time helper |
| `3511c8d` | `feat/m2/demo-frontend` | Raunak Dey | Sohini Singha Chowdhury | #13 | feat(m2): campaign studio with two-stage generation and copilot |
| `911c411` | `feat/m2/demo-frontend` | Raunak Dey | Sohini Singha Chowdhury | #13 | feat(m2): new campaign page with the full brief form |
| `61ea7a0` | `feat/m2/demo-frontend` | Raunak Dey | Sohini Singha Chowdhury | #13 | fix(m2): shorter keeps hashtags and whole list items |
| `6b13c6f` | `feat/m2/demo-frontend` | Raunak Dey | Sohini Singha Chowdhury | #13 | fix(m2): cut long activity titles at a word boundary |
| `2cf7a7c` | `feat/m2/demo-frontend` | Raunak Dey | Sohini Singha Chowdhury | #13 | style(m2): neutral charcoal dark theme instead of purple |
| `ca2fb2a` | `feat/m2/demo-frontend` | Raunak Dey | Sohini Singha Chowdhury | #13 | feat(m2): demo mode signs in automatically and adds a role switcher |
| `70d6f42` | `feat/m2/demo-frontend` | Raunak Dey | Sohini Singha Chowdhury | #13 | feat(m2): demo mode answers API calls in the browser from mock data |

### 2026-11-04

| Commit | Branch | Author | Reviewers | PR | Message |
|---|---|---|---|---|---|
| `604432b` | `chore/m2/neutral-demo-accounts` | Raunak Dey | — | #11 | docs(m2): backend run steps through the venv's python, with no seed step |
| `5615e93` | `chore/m2/neutral-demo-accounts` | Raunak Dey | — | #11 | docs(m2): list the neutral demo accounts in the README |
| `eec0713` | `chore/m2/neutral-demo-accounts` | Raunak Dey | — | #11 | chore(m2): demo login buttons and member avatars for the neutral demo accounts |
| `6f5fcaa` | `chore/m2/neutral-demo-accounts` | Raunak Dey | — | #11 | chore(m2): neutral demo accounts creator@, approver@, manager@ and platform@demo.dev |
| `232f173` | `chore/m2/httpx2-test-client` | Raunak Dey | — | #10 | docs(m2): note the Python 3.11+ requirement for the backend |
| `16ae6f3` | `chore/m2/httpx2-test-client` | Raunak Dey | — | #10 | build(m2): use httpx2 for the test client instead of deprecated httpx |
| `2544900` | `chore/m2/ci` | Raunak Dey | — | #8 | ci(m2): guard branch names and commit messages; run backend tests and frontend build |
| `16f0c05` | `docs/m2/contribution-guide` | Raunak Dey | — | #7 | docs(m2): pull request template with test and ledger checklist |
| `41e9bb0` | `docs/m2/contribution-guide` | Raunak Dey | — | #7 | chore(m2): changelog ledger script with add and sort commands |
| `815a9a4` | `docs/m2/contribution-guide` | Raunak Dey | — | #7 | docs(m2): contribution guide with branch, commit, co-author, review and ledger rules |
| `1865332` | `feat/m2/app-skeleton` | Raunak Dey | — | #1 | docs(m2): point the README to CONTRIBUTING and the CHANGELOG ledger |

### 2026-11-03

| Commit | Branch | Author | Reviewers | PR | Message |
|---|---|---|---|---|---|
| `8d3c5c5` | `feat/m2/app-skeleton` | Raunak Dey | — | #1 | fix(m2): sign-up and landing copy use the Manager and Approver role names |
| `91f3e7a` | `feat/m2/admin` | Raunak Dey | — | #6 | feat(m2): workspace settings editable by Managers, readable by members, closed to the platform admin |
| `d4e0fb4` | `feat/m2/team` | Raunak Dey | — | #5 | fix(m2): member avatar colours for the Manager and Approver roles |
| `94264fc` | `feat/m2/team` | Raunak Dey | — | #5 | feat(m2): only Managers invite; team members, invites and overview are per workspace |
| `2c11809` | `feat/m2/insights` | Raunak Dey | — | #4 | feat(m2): insights for workspace members, scoped to own work for Creators |
| `afa9d7b` | `feat/m2/calendar` | Raunak Dey | — | #3 | feat(m2): scheduling for Creators (own campaigns) and Managers; calendar is members only |
| `bf4f0c2` | `feat/m2/review-board` | Raunak Dey | — | #2 | fix(m2): hide review actions on your own posts |
| `1e85fde` | `feat/m2/review-board` | Raunak Dey | — | #2 | feat(m2): review decisions for Approvers and Managers only; platform admin gets 403 |
| `d495e62` | `feat/m2/app-skeleton` | Raunak Dey | — | #1 | feat(m2): platform admin home explains that workspace content is off limits |
| `9f5da89` | `feat/m2/app-skeleton` | Raunak Dey | — | #1 | feat(m2): demo logins and README for the four roles |
| `16fb0d8` | `feat/m2/app-skeleton` | Raunak Dey | — | #1 | feat(m2): rename the Admin tab to Settings and hide workspace tabs from the platform admin |
| `a49924e` | `feat/m2/app-skeleton` | Raunak Dey | — | #1 | feat(m2): frontend role keys and labels for Manager, Approver, Creator and Platform Admin |
| `49be4c9` | `feat/m2/app-skeleton` | Raunak Dey | — | #1 | feat(m2): sign-up creates a new workspace with the new user as its Manager |
| `e3b35bd` | `feat/m2/app-skeleton` | Raunak Dey | — | #1 | feat(m2): scope campaigns and content to the caller's workspace; platform admin gets 403 |
| `d9a7e73` | `feat/m2/app-skeleton` | Raunak Dey | — | #1 | feat(m2): workspace roles manager/approver/creator and a separate platform admin in the mock store |
| `db9394b` | `feat/m2/admin` | Raunak Dey | — | #6 | fix(m2): validate brand palette hex colours and normalise hashtags |
| `3fe95b3` | `feat/m2/admin` | Raunak Dey | — | #6 | fix(m2): apply admin settings patch only after every social id is valid |
| `50f18aa` | `feat/m2/team` | Raunak Dey | — | #5 | fix(m2): credit the Customer stories campaign to its owner in team activity |
| `6b58047` | `feat/m2/team` | Raunak Dey | — | #5 | fix(m2): type invite role so unknown roles return 422 instead of 403 |
| `5b37017` | `feat/m2/insights` | Raunak Dey | — | #4 | refactor(m2): stop shadowing the range builtin in the insights route |
| `8ae9ddf` | `feat/m2/insights` | Raunak Dey | — | #4 | fix(m2): only published posts can appear in top posts by impressions |
| `1598400` | `feat/m2/insights` | Raunak Dey | — | #4 | fix(m2): one impressions point per day of the range, summing to the KPI |
| `58b99d8` | `feat/m2/calendar` | Raunak Dey | — | #3 | fix(m2): bound the upcoming posts limit to 1-50 |
| `60fa58b` | `feat/m2/calendar` | Raunak Dey | — | #3 | fix(m2): reject scheduling a post at a time that has already passed |
| `d568f54` | `feat/m2/calendar` | Raunak Dey | — | #3 | fix(m2): validate calendar month and schedule hour with pydantic |
| `209d55f` | `feat/m2/review-board` | Raunak Dey | — | #2 | fix(m2): show review actions only on posts that are in review |
| `b4993c5` | `feat/m2/review-board` | Raunak Dey | — | #2 | fix(m2): block reviewers from deciding on their own posts |
| `a4ff673` | `feat/m2/review-board` | Raunak Dey | — | #2 | fix(m2): reject decisions on posts that are no longer in review (409) |
| `0a42bda` | `feat/m2/review-board` | Raunak Dey | — | #2 | fix(m2): only Managing Directors and admins can decide on review posts |
| `c433722` | `feat/m2/app-skeleton` | Raunak Dey | — | #1 | fix(m2): read CORS origins from CORS_ORIGINS and allow 127.0.0.1 by default |
| `d2e4667` | `feat/m2/app-skeleton` | Raunak Dey | — | #1 | fix(m2): keep refresh tokens out of the access-token lookup |
| `6d6a890` | `feat/m2/app-skeleton` | Raunak Dey | — | #1 | fix(m2): block deactivated users at login and on authenticated requests |
| `1e5b426` | `feat/m2/calendar` | Rishav Bairagya | Raunak Dey | #3 | feat(m2): wire calendar page with month navigation and legend |
| `8271b2d` | `feat/m2/admin` | Rishav Bairagya | Raunak Dey | #6 | feat(m2): admin settings page with tabbed glass panel, wired to /admin |
| `ae38e15` | `feat/m2/admin` | Rishav Bairagya | Raunak Dey | #6 | feat(m2): admin settings UI components (chips, toggle, sections) |
| `b3e8d6a` | `feat/m2/calendar` | Rishav Bairagya | Raunak Dey | #3 | feat(m2): calendar month grid, day dialog and upcoming list |
| `d99d48a` | `feat/m2/insights` | Rishav Bairagya | Raunak Dey | #4 | feat(m2): insights page with 7d/30d range toggle wired into /insights |
| `e7b60c8` | `feat/m2/team` | Rishav Bairagya | Raunak Dey | #5 | feat(m2): team page wired to /team |
| `63127fe` | `feat/m2/review-board` | Rishav Bairagya | Raunak Dey | #2 | feat(m2): wire review board page with status filters and layout animations |
| `17dfc47` | `feat/m2/review-board` | Rishav Bairagya | Raunak Dey | #2 | feat(m2): review post card and reasoned decision dialog |
| `63c4228` | `feat/m2/review-board` | Rishav Bairagya | Raunak Dey | #2 | feat(m2): review board frontend api client |
| `1ec5180` | `feat/m2/insights` | Rishav Bairagya | Raunak Dey | #4 | feat(m2): insights components (kpi count-up tiles, motion bars, sparkline, top posts) |
| `6a1eaf7` | `feat/m2/team` | Rishav Bairagya | Raunak Dey | #5 | feat(m2): team member card, invite dialog, activity feed |
| `3f7fdb0` | `feat/m2/calendar` | Rishav Bairagya | Raunak Dey | #3 | feat(m2): calendar api client and date helpers |
| `9c8483d` | `feat/m2/admin` | Rishav Bairagya | Raunak Dey | #6 | feat(m2): admin settings api client |
| `3988901` | `feat/m2/calendar` | Rishav Bairagya | Raunak Dey | #3 | test(m2): cover calendar month, upcoming and schedule endpoints |
| `d6a73d4` | `feat/m2/review-board` | Rishav Bairagya | Raunak Dey | #2 | test(m2): review board list, filter and decision tests |
| `df99a1e` | `feat/m2/review-board` | Rishav Bairagya | Raunak Dey | #2 | feat(m2): review board endpoints with reasoned decisions and history |
| `dbf245b` | `feat/m2/team` | Rishav Bairagya | Raunak Dey | #5 | feat(m2): team api client |
| `51e5cc3` | `feat/m2/admin` | Rishav Bairagya | Raunak Dey | #6 | test(m2): admin settings read, 403 for non-admins, patch |
| `8dc88cc` | `feat/m2/admin` | Rishav Bairagya | Raunak Dey | #6 | feat(m2): admin workspace settings GET/PATCH stub endpoints |
| `e892aa8` | `feat/m2/insights` | Rishav Bairagya | Raunak Dey | #4 | feat(m2): insights api client and types |
| `d25559e` | `feat/m2/calendar` | Rishav Bairagya | Raunak Dey | #3 | feat(m2): calendar stub endpoints with mock posts and events |
| `1dea18a` | `feat/m2/team` | Rishav Bairagya | Raunak Dey | #5 | test(m2): team endpoints and invite role checks |
| `35a8c01` | `feat/m2/team` | Rishav Bairagya | Raunak Dey | #5 | feat(m2): team stub endpoints (members, overview, activity, invites) |
| `387d387` | `feat/m2/insights` | Rishav Bairagya | Raunak Dey | #4 | test(m2): insights overview endpoint |
| `f028683` | `feat/m2/insights` | Rishav Bairagya | Raunak Dey | #4 | feat(m2): insights overview stub endpoint with 7d/30d sample data |
| `6f4cde1` | `feat/m2/app-skeleton` | Rishav Bairagya | Raunak Dey | #1 | docs(m2): mention landing page in README |
| `1219691` | `feat/m2/app-skeleton` | Rishav Bairagya | Raunak Dey | #1 | fix(m2): show tilt card glare only on hover |
| `c27c7c5` | `feat/m2/app-skeleton` | Rishav Bairagya | Raunak Dey | #1 | feat(m2): glass tilt cards and staggered posts on the dashboard |
| `c3d7991` | `feat/m2/app-skeleton` | Rishav Bairagya | Raunak Dey | #1 | feat(m2): glass app shell with ambient blobs and blur page transitions |
| `6872b8d` | `feat/m2/app-skeleton` | Rishav Bairagya | Raunak Dey | #1 | feat(m2): animated route transitions with AnimatePresence |
| `cce8e53` | `feat/m2/app-skeleton` | Rishav Bairagya | Raunak Dey | #1 | feat(m2): serve landing at / and move the dashboard to /dashboard |
| `f664476` | `feat/m2/app-skeleton` | Rishav Bairagya | Raunak Dey | #1 | feat(m2): glassmorphism Gen Z landing page with parallax hero, marquee and scroll reveals |
| `2d7fdc1` | `feat/m2/app-skeleton` | Rishav Bairagya | Raunak Dey | #1 | feat(m2): magnetic button and tilt card motion primitives |
| `fb7d024` | `feat/m2/app-skeleton` | Rishav Bairagya | Raunak Dey | #1 | feat(m2): glassmorphism utilities and marquee keyframes |
| `99aca0c` | `feat/m2/app-skeleton` | Rishav Bairagya | Raunak Dey | #1 | docs(m2): README with skeleton scope and run steps |
| `cc4c275` | `feat/m2/app-skeleton` | Rishav Bairagya | Raunak Dey | #1 | feat(m2): app layout, mock dashboard and placeholder screens |
| `076ea30` | `feat/m2/app-skeleton` | Rishav Bairagya | Raunak Dey | #1 | feat(m2): login and register screens with demo logins |
| `482deb4` | `feat/m2/app-skeleton` | Rishav Bairagya | Raunak Dey | #1 | feat(m2): frontend API client and auth context |
| `fef0d3b` | `feat/m2/app-skeleton` | Rishav Bairagya | Raunak Dey | #1 | test(m2): cover health, login, register and auth-guarded campaigns |
| `901f61d` | `feat/m2/app-skeleton` | Rishav Bairagya | Raunak Dey | #1 | feat(m2): stub auth, campaigns and content endpoints |
| `61e742e` | `feat/m2/app-skeleton` | Rishav Bairagya | Raunak Dey | #1 | feat(m2): FastAPI app with health check and in-memory mock store |
| `4a0b917` | `feat/m2/app-skeleton` | Rishav Bairagya | Raunak Dey | #1 | feat(m2): design tokens, theme toggle and UI primitives |
| `b2d5406` | `feat/m2/app-skeleton` | Rishav Bairagya | Raunak Dey | #1 | chore(m2): frontend tooling with Vite, React, Tailwind and TypeScript |

### 2026-10-10

| Commit | Branch | Author | Reviewers | PR | Message |
|---|---|---|---|---|---|
| `026ce32` | `test-demo` | Rishav Bairagya | — | — | docs: README with install, configuration, usage and troubleshooting |
| `2edb024` | `test-demo` | Rishav Bairagya | — | — | feat: secure access model, parallel background generation, brand checks, studio tools, insights |
| `aaef976` | `test-demo` | Rishav Bairagya | — | — | feat: dark mode, selectable copy options, gradient text visuals |
| `3f43576` | `test-demo` | Rishav Bairagya | — | — | feat: real LLM integration, month calendar view, team hub, and test user seeding |
| `459b4f7` | `test-demo` | Rishav Bairagya | — | — | M3-M5: scaffold FastAPI+React studio — auth/RBAC, campaigns, 2-stage generation, review state machine, scheduler+MockPublisher, LLM waterfall, pytest(15), Postman, CI, docs |
| `2e154ad` | `main` | Rishav Bairagya | — | — | Add blank README |
<!-- ledger:end -->
