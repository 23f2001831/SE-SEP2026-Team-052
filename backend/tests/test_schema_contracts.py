"""Regression tests for API schemas that must match runtime validation."""

import re

import pytest
from pydantic import ValidationError

from app.api.v1.platform import WorkspacePatch
from app.main import app
from app.schemas.auth import RegisterIn
from app.schemas.brand import BrandFields, BrandKitIn, CorrectionIn
from app.schemas.campaigns import CampaignFields, CampaignIn
from app.schemas.copilot import ChatIn, PinIn
from app.schemas.generation import EditIn
from app.schemas.review import CommentIn, DecisionIn
from app.schemas.team import AcceptInviteIn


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


TRIMMED_FIELDS = [
    (RegisterIn, "name", {"email": "new.person@demo.dev", "password": "a-long-password"}),
    (RegisterIn, "workspace_name", {"email": "new.person@demo.dev", "password": "a-long-password"}),
    (AcceptInviteIn, "name", {"token": "t" * 20, "password": "secret"}),
    (EditIn, "body", {}),
    (ChatIn, "message", {}),
    (PinIn, "text", {}),
    (CommentIn, "body", {}),
    (DecisionIn, "reason", {"action": "reject"}),
    (BrandKitIn, "name", {}),
    (BrandFields, "name", {}),
    (CorrectionIn, "text", {}),
    (CampaignIn, "title", {"title": "Spring launch", "brief": "Launch the range", "channels": ["linkedin"], "approver_id": 1}),
    (CampaignIn, "brief", {"title": "Spring launch", "brief": "Launch the range", "channels": ["linkedin"], "approver_id": 1}),
    (CampaignFields, "title", {}),
    (CampaignFields, "brief", {}),
]
# Python strips U+001C to U+001F, U+0085 and U+3000 as whitespace but keeps U+FEFF.
TRICKY_TEXT = ["", " ", "\x1d", "\x1c\x1f", "\x85\xa0", "\ufeff", "a", " a ", "\x1da\x1d", "ab", "a\x1d", "a b",
               " a  b ", "a\u3000b", "abc", "a\x1cb", "ab\x1c", "\u2028ab\u2029", "a\nb", "  abc  ", "\ufeff\ufeff\ufeff"]


def _documented_accepts(schema: dict, value: str) -> bool:
    string = next((s for s in schema.get("anyOf", [schema]) if s.get("type") == "string"), schema)
    pattern = schema.get("pattern", string.get("pattern"))
    return (string.get("minLength", 0) <= len(value) <= string.get("maxLength", len(value))
            and (pattern is None or re.search(pattern, value) is not None))


@pytest.mark.parametrize(("model", "field", "base"), TRIMMED_FIELDS, ids=lambda x: getattr(x, "__name__", None))
def test_trimmed_text_patterns_match_the_validators(model, field, base):
    """For text the server trims or collapses first, the documented pattern accepts exactly what the validator does."""
    schema = model.model_json_schema()["properties"][field]
    for value in TRICKY_TEXT:
        try:
            model.model_validate({**base, field: value})
            accepted = True
        except ValidationError:
            accepted = False
        assert _documented_accepts(schema, value) == accepted, (model.__name__, field, value)


def test_validation_messages_stay_readable():
    """The documented patterns aren't enforced by Pydantic, so people still see the validator's own message."""
    for model, data in [
        (DecisionIn, {"action": "reject", "reason": "a  "}),
        (BrandKitIn, {"name": "Acme", "hashtags": ["spring sale"]}),
        (ChatIn, {"message": "\x1d"}),
    ]:
        with pytest.raises(ValidationError) as caught:
            model.model_validate(data)
        assert "should match pattern" not in str(caught.value)
