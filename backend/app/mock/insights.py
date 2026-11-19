"""Sample analytics data for the Insights tab. Deterministic, not real metrics."""

RANGES = ("7d", "30d")

_DATA = {
    "7d": {
        "kpis": {"posts": 12, "approval_rate": 0.83, "avg_hours_to_approval": 5.4,
                 "impressions": 18420, "clicks": 1137},
        "by_status": {"draft": 3, "in_review": 2, "approved": 3, "scheduled": 2, "published": 2},
        "by_channel": {"blog": 2, "linkedin": 4, "instagram": 3, "email": 2, "x": 1},
    },
    "30d": {
        "kpis": {"posts": 47, "approval_rate": 0.78, "avg_hours_to_approval": 7.9,
                 "impressions": 81250, "clicks": 4688},
        "by_status": {"draft": 8, "in_review": 6, "approved": 9, "scheduled": 7, "published": 15, "rejected": 2},
        "by_channel": {"blog": 7, "linkedin": 15, "instagram": 12, "email": 8, "x": 5},
    },
}

# One point per day of the range; each series sums to that range's impressions KPI.
_SPARK = {
    "7d": [2310, 2480, 2590, 2640, 2720, 2790, 2890],
    "30d": [1970, 1860, 2090, 1970, 2200, 2090, 2310, 2200, 2430, 2310,
            2540, 2430, 2650, 2540, 2760, 2650, 2880, 2760, 2990, 2880,
            3100, 2990, 3220, 3100, 3330, 3220, 3440, 3330, 3560, 3450],
}

_TOP = {
    "7d": [
        {"piece_id": "p_2", "campaign_id": "c_1", "channel": "linkedin", "status": "published",
         "title": "We're thrilled to unveil our spring line.", "impressions": 6240, "clicks": 418},
        {"piece_id": "p_3", "campaign_id": "c_2", "channel": "email", "status": "published",
         "title": "How Acme ships content 3x faster", "impressions": 4110, "clicks": 362},
        {"piece_id": "p_1", "campaign_id": "c_1", "channel": "blog", "status": "published",
         "title": "Spring is here, and so is our freshest collection yet...", "impressions": 2980, "clicks": 171},
    ],
    "30d": [
        {"piece_id": "p_3", "campaign_id": "c_2", "channel": "email", "status": "published",
         "title": "How Acme ships content 3x faster", "impressions": 19870, "clicks": 1420},
        {"piece_id": "p_2", "campaign_id": "c_1", "channel": "linkedin", "status": "published",
         "title": "We're thrilled to unveil our spring line.", "impressions": 17340, "clicks": 1105},
        {"piece_id": "p_1", "campaign_id": "c_1", "channel": "blog", "status": "published",
         "title": "Spring is here, and so is our freshest collection yet...", "impressions": 11260, "clicks": 640},
        {"piece_id": "p_4", "campaign_id": "c_1", "channel": "instagram", "status": "published",
         "title": "Spring drop, swipe for the fits", "impressions": 9480, "clicks": 512},
    ],
}


def overview(range_: str) -> dict:
    d = _DATA[range_]
    return {
        "range": range_,
        "sample": True,
        "kpis": d["kpis"],
        "by_status": [{"key": k, "count": v} for k, v in d["by_status"].items()],
        "by_channel": [{"key": k, "count": v} for k, v in d["by_channel"].items()],
        "impressions_daily": _SPARK[range_],
        "top_posts": _TOP[range_],
    }


def empty(range_: str) -> dict:
    """The same shape with no activity, for workspaces without sample data."""
    days = 7 if range_ == "7d" else 30
    return {
        "range": range_,
        "sample": True,
        "kpis": {"posts": 0, "approval_rate": 0, "avg_hours_to_approval": 0, "impressions": 0, "clicks": 0},
        "by_status": [],
        "by_channel": [],
        "impressions_daily": [0] * days,
        "top_posts": [],
    }
