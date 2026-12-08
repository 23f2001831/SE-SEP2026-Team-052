"""Sample data that has no table yet: the calendar's notable dates.

It belongs to the seed's first workspace (Vibe Studio). Every other workspace
sees none of it, so sample data never leaks between workspaces.
"""

DEMO_WORKSPACE_ID = 1


def is_demo_workspace(workspace_id: int) -> bool:
    return workspace_id == DEMO_WORKSPACE_ID
