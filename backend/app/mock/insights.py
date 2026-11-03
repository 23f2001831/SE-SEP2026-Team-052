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

_SPARK = {
    "7d": [820, 910, 1040, 980, 1210, 1390, 1250, 1180, 1460, 1620, 1510, 1730, 1890, 1820],
    "30d": [4100, 4420, 3980, 4870, 5230, 5010, 5640, 5920, 5480, 6110, 6430, 6280, 6870, 7150],
}

_TOP = {
    "7d": [
        {"piece_id": "p_2", "campaign_id": "c_1", "channel": "linkedin", "status": "in_review",
         "title": "We're thrilled to unveil our spring line.", "impressions": 6240, "clicks": 418},
        {"piece_id": "p_3", "campaign_id": "c_2", "channel": "email", "status": "approved",
         "title": "How Acme ships content 3x faster", "impressions": 4110, "clicks": 362},
        {"piece_id": "p_1", "campaign_id": "c_1", "channel": "blog", "status": "draft",
         "title": "Spring is here, and so is our freshest collection yet...", "impressions": 2980, "clicks": 171},
    ],
    "30d": [
        {"piece_id": "p_3", "campaign_id": "c_2", "channel": "email", "status": "approved",
         "title": "How Acme ships content 3x faster", "impressions": 19870, "clicks": 1420},
        {"piece_id": "p_2", "campaign_id": "c_1", "channel": "linkedin", "status": "in_review",
         "title": "We're thrilled to unveil our spring line.", "impressions": 17340, "clicks": 1105},
        {"piece_id": "p_1", "campaign_id": "c_1", "channel": "blog", "status": "draft",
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
