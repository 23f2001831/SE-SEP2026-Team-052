# Sprint 1 user feedback

The client, Rajat Goel (Project Instructor), reviewed Sprint 1 on 21 Nov 2026. He was satisfied with the progress and asked for no changes, so the Sprint 2 plan stands as drafted.

## Session

| | |
|---|---|
| Date | 21 Nov 2026 |
| Participant | Rajat Goel, Project Instructor, acting as the client |
| What was shown | The Sprint 1 status report: the database and sign-in foundation (#22, #23, merged), and the five features each team member was building next (team invites, brand kits, campaigns, copilot, review on the database) |
| Outcome | Satisfied with the progress; no change requests |

## Findings

| # | Participant | What they said | Severity | Action | Sprint |
|---|---|---|---|---|---|
| 1 | Rajat Goel | Satisfied with Sprint 1's progress | — | None; continue with the [Sprint 2 plan](sprint-2-plan.md) | — |

## Decisions

No changes were requested, so nothing was added to the Sprint 2 plan from this session.

## For the Sprint 2 session

M4 also asks for user testing. Sprint 1's features are now on the database, so the next session can be hands-on. Start the API as in the README's [Run the API](../../README.md#run-the-api) (seeded, demo password `123456`). Show each task through the API reference at http://localhost:8000/docs, signed in as the account the task names. Each task below was checked on a freshly seeded API.

1. **Sign up and invites (US11):** sign up, which creates a workspace; invite a teammate as an Approver; accept the invite.
2. **Roles (US11):** a Creator tries to approve a post and is refused; an Approver tries to edit a brand kit and is refused.
3. **Brand kit (US10, US3, US12):** as `manager@demo.dev`, add tone, banned words and a logo, and save a correction (for example "Say 'drop', not 'sale'"); run the brand check on a draft that breaks a rule.
4. **Campaign brief (US1):** create a campaign with a missing offer; see the brief check flag it.
5. **Copilot and pinned facts (US12):** ask the copilot about the brief; pin a fact; open the context view and find the pinned fact and the correction saved in task 3. With no API keys an offline model answers; say so to the participant.
6. **Review (US8, US9):** as `approver@demo.dev`, comment on a post in review, then request changes with a reason; try a decision with no reason (refused); as `creator@demo.dev`, try to approve (refused).

Ask after each task: was it clear what to do, and did anything happen that you didn't expect? Record the answers in a findings table like the one above. Each accepted change becomes a task in the next sprint's plan and a Jira issue.
