# A test case whose actual output differed from the expected output

Every row in [test-cases.md](test-cases.md) passes, because each defect the tests found was fixed before the table was generated. This page records the clearest one: the first run of the workspace-isolation tests against `develop` as it stood at the end of M2.

## The case

| API being tested | Inputs | Expected output | Actual output | Result |
|---|---|---|---|---|
| `GET /api/v1/review/posts` | Token of `newco@example.com`, who has just signed up and is the Manager of a new, empty workspace "NewCo" | `200` with `[]`: a new workspace has no posts, and nobody sees another workspace's content | `200` with 5 posts from Vibe Studio (`p_2` to `p_6`, campaigns "Spring launch" and "Customer stories", author `creator@demo.dev`) | **Fail** |
| `POST /api/v1/review/posts/{post_id}/decision` | Same token; `post_id` = `p_2` (a Vibe Studio post); body `{"action": "approve", "reason": "looks fine"}` | `404`: the post isn't in the caller's workspace | `200`: the post was approved by someone outside its workspace | **Fail** |

Tested on `develop` at `a2cca37` (merge of PR #21, 7 Nov 2026).

## Why

In the M2 skeleton, sign-in checked only that the caller belonged to *some* workspace. The review, calendar, insights and settings routes served one shared list of sample data, so every workspace saw (and could act on) the demo workspace's posts. Nothing was stored per workspace yet, so no earlier test could notice.

## Fix

- **Sign-in and access** (`feat/m3/auth-access`): every route now resolves the caller's membership, and every lookup by id is scoped to that workspace, answering `404` for anything outside it. Sample data that remains is served only to the demo workspace.
- **Review on the database** (`feat/m3/review-db`): posts, decisions and comments are rows that belong to a campaign in one workspace.

## Tests that now guard it

All in `backend/tests/test_access.py`, and all passing:

- `test_new_workspace_sees_no_other_workspaces_data`: every list route, called by a brand-new workspace, returns none of the seeded names, emails or campaigns.
- `test_ids_from_another_workspace_are_404`: every route with an id answers `404` for another workspace's id.
- `test_outsider_cannot_decide_another_workspaces_post`: the decision above now answers `404`.

`backend/tests/test_review.py` adds the same checks for the board itself (`test_another_workspace_sees_an_empty_board`, `test_foreign_post_decision_is_404`).

## Reproduce it

From the repository root, with the backend's Python environment active:

```bash
git worktree add /tmp/vibe-m2 a2cca37
cd /tmp/vibe-m2/backend
python - <<'EOF'
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
signup = client.post("/api/v1/auth/register",
                     json={"email": "newco@example.com", "password": "secret123", "workspace_name": "NewCo"})
headers = {"Authorization": f"Bearer {signup.json()['access_token']}"}
posts = client.get("/api/v1/review/posts", headers=headers)
print(posts.status_code, [(p["id"], p["campaign_title"]) for p in posts.json()])
decision = client.post("/api/v1/review/posts/p_2/decision",
                       json={"action": "approve", "reason": "looks fine"}, headers=headers)
print(decision.status_code)
EOF
cd - && git worktree remove /tmp/vibe-m2
```

It prints `200` with the five Vibe Studio posts, then `200` for the decision.
