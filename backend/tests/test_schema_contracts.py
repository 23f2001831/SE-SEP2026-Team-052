"""Regression tests for API schemas that must match runtime validation."""

import re

import pytest
from pydantic import ValidationError

from app.api.v1.platform import WorkspacePatch
from app.main import app
from app.schemas.brand import BrandFields
from app.schemas.campaigns import CampaignFields


def test_workspace_quota_rejects_booleans():
    """A quota of 0 is kept; false is not read as 0."""
    assert WorkspacePatch.model_validate(
        {"generation_quota": 0}
    ).generation_quota == 0

    with pytest.raises(ValidationError):
        WorkspacePatch.model_validate({"generation_quota": False})


def test_brand_hashtag_schema_matches_runtime_validation():
    """The documented hashtag pattern accepts and rejects the same tags the brand kit does."""
    with pytest.raises(ValidationError):
        BrandFields.model_validate({"hashtags": [""]})

    with pytest.raises(ValidationError):
        BrandFields.model_validate({"hashtags": ["___"]})

    result = BrandFields.model_validate({
        "hashtags": ["launch", "#brand_tag", "  ##double_hash  "]
    })
    assert result.hashtags == [
        "#launch", "#brand_tag", "#double_hash"
    ]

    field = BrandFields.model_json_schema()["properties"]["hashtags"]
    array_schema = next(
        item for item in field.get("anyOf", [field])
        if item.get("type") == "array"
    )
    pattern = array_schema["items"]["pattern"]

    for valid in ("launch", "#brand_tag", "##double_hash"):
        assert re.fullmatch(pattern, valid)

    for invalid in ("", "___", "#", "###"):
        assert not re.fullmatch(pattern, invalid)


def test_campaign_patch_omission_is_allowed_but_null_is_not():
    """Leaving channels out of an edit changes nothing; sending null is refused."""
    omitted = CampaignFields.model_validate({})
    assert omitted.channels == []
    assert omitted.model_dump(exclude_unset=True) == {}

    with pytest.raises(ValidationError):
        CampaignFields.model_validate({"channels": None})

    schema = CampaignFields.model_json_schema()["properties"]["channels"]
    assert schema["type"] == "array"
    assert "anyOf" not in schema


def test_calendar_month_schema_excludes_year_zero():
    """The month pattern accepts 0001-01 to 9999-12 and refuses year 0000 and bad months."""
    operation = app.openapi()["paths"]["/api/v1/calendar"]["get"]
    parameter = next(
        item for item in operation["parameters"]
        if item["name"] == "month"
    )
    schema = parameter["schema"]
    string_schema = next(
        (
            item for item in schema.get("anyOf", [])
            if item.get("type") == "string"
        ),
        schema,
    )
    pattern = string_schema["pattern"]

    for valid in ("0001-01", "2026-12", "9999-12"):
        assert re.fullmatch(pattern, valid)

    for invalid in ("0000-01", "2026-13"):
        assert not re.fullmatch(pattern, invalid)


def test_intentional_validation_responses_are_documented():
    """Routes that send their own 422 document it."""
    paths = app.openapi()["paths"]
    checks = [
        ("/api/v1/auth/register", "post"),
        ("/api/v1/team/invites", "post"),
        ("/api/v1/brand-kits", "post"),
        ("/api/v1/brand-kits/{kit_id}", "patch"),
        ("/api/v1/campaigns", "post"),
        ("/api/v1/campaigns/{campaign_id}", "patch"),
        ("/api/v1/campaigns/{campaign_id}/generate", "post"),
        ("/api/v1/calendar/schedule", "post"),
    ]
    for path, method in checks:
        assert "422" in paths[path][method]["responses"], (path, method)

def test_review_reason_schema_matches_whitespace_normalization():
    """The documented reason pattern agrees with the reason left after spaces are collapsed."""
    from pydantic import ValidationError
    from app.schemas.review import DecisionIn

    schema = DecisionIn.model_json_schema()
    pattern = schema["properties"]["reason"]["pattern"]

    # A raw three-character input can normalize to fewer than three.
    assert re.fullmatch(pattern, " Ëñ") is None

    # Valid reasons remain accepted and normalized.
    for raw, expected in (
        ("because it matters", "because it matters"),
        (" a  b ", "a b"),
        (" abc ", "abc"),
    ):
        result = DecisionIn.model_validate({
            "action": "approve",
            "reason": raw,
        })
        assert result.reason == expected

    # Values shorter than three characters after normalization are invalid.
    for raw in (" Ëñ", " ab ", " a "):
        assert re.fullmatch(pattern, raw) is None
        try:
            DecisionIn.model_validate({"action": "approve", "reason": raw})
        except ValidationError:
            pass
        else:
            raise AssertionError(f"Expected invalid review reason: {raw!r}")
