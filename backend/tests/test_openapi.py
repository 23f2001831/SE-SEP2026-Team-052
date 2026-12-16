"""The API document: every endpoint is described, mapped to user stories and kept in docs/api/openapi.yaml."""

from pathlib import Path

import pytest
import yaml

from app.core import config
from app.core.ids import MAX_DATABASE_ID
from app.core.openapi import INTEGRATED_APIS, METHODS, USER_STORIES
from app.main import app
from app.services.generation import OPTIONS_PER_CHANNEL

YAML_FILE = Path(__file__).resolve().parents[2] / "docs" / "api" / "openapi.yaml"
SIGNED_OUT = {"/api/v1/auth/register", "/api/v1/auth/login", "/api/v1/auth/refresh", "/api/v1/auth/logout",
              "/api/v1/team/invites/accept", "/health"}
SPRINT_1 = ["US1", "US3", "US8", "US9", "US10", "US11", "US12"]


def operations():
    for path, ops in app.openapi()["paths"].items():
        for method in METHODS:
            if method in ops:
                yield f"{method.upper()} {path}", path, ops[method]


OPERATIONS = list(operations())


@pytest.mark.parametrize("name, path, op", OPERATIONS, ids=[name for name, *_ in OPERATIONS])
def test_every_operation_is_described(name, path, op):
    """Each operation has a summary, names known user stories (or says it supports the product without serving one)
    and documents its errors."""
    assert op.get("summary"), "no summary"
    stories = op.get("x-user-stories")
    assert stories is not None, "no x-user-stories"
    assert set(stories) <= set(USER_STORIES)
    assert stories or op.get("x-supporting") or op.get("x-sample-data") or path == "/health"
    if path not in SIGNED_OUT:
        assert "401" in op["responses"] and "403" in op["responses"]


def test_sprint_1_stories_have_endpoints():
    """US1, US3 and US8 to US12 are each served by at least one operation, as the top-level mapping shows."""
    mapping = app.openapi()["x-user-stories"]
    assert list(mapping) == list(USER_STORIES)
    assert [s for s in SPRINT_1 if not mapping[s]["operations"]] == []


def test_every_tag_is_described():
    """Every tag an operation uses has a description in the document's tag list."""
    schema = app.openapi()
    used = {tag for _, _, op in OPERATIONS for tag in op.get("tags", [])}
    described = {tag["name"] for tag in schema["tags"] if tag.get("description")}
    assert used <= described, used - described


def test_genai_calls_are_declared():
    """The copilot's chat declares the GenAI APIs it calls, and each is listed at the top level."""
    schema = app.openapi()
    chat = schema["paths"]["/api/v1/campaigns/{campaign_id}/chat"]["post"]
    names = {api["name"] for api in INTEGRATED_APIS}
    assert chat["x-integrated-apis"] and set(chat["x-integrated-apis"]) <= names
    assert schema["x-integrated-apis"] == INTEGRATED_APIS


def test_generation_declares_the_genai_apis():
    """Generating, refining and regenerating call the same GenAI APIs as the copilot."""
    paths = app.openapi()["paths"]
    for path in ("/api/v1/campaigns/{campaign_id}/generate", "/api/v1/pieces/{piece_id}/refine",
                 "/api/v1/pieces/{piece_id}/regenerate"):
        assert paths[path]["post"]["x-integrated-apis"] == ["OpenRouter", "Groq", "Gemini"], path


def test_document_names_the_local_server():
    """Tools that import the YAML know where the API runs."""
    assert app.openapi()["servers"][0]["url"] == "http://localhost:8000"


def test_genai_default_models_match_the_settings():
    """Each GenAI API's default model in the document is the one the backend calls when no *_MODEL is set."""
    models = config.load_settings().provider_models
    chat_apis = [api for api in INTEGRATED_APIS if api["kind"].startswith("GenAI")]
    assert {api["name"].lower(): api["default_model"] for api in chat_apis} == {
        name: models[name] for name in ("openrouter", "groq", "gemini")}


def test_image_default_models_match_the_settings():
    """The image APIs in the document name the models the settings use when no env variable overrides them."""
    from app.core.config import settings
    names = {"cloudflare workers ai": "cloudflare", "together ai": "together", "pollinations": "pollinations"}
    documented = {names[api["name"].lower()]: api["default_model"] for api in INTEGRATED_APIS
                  if api["name"].lower() in names}
    defaults = {"cloudflare": "@cf/black-forest-labs/flux-1-schnell", "together": "black-forest-labs/FLUX.1-schnell-Free",
                "pollinations": "flux"}
    assert documented == defaults
    assert set(settings.image_models) >= set(defaults)


def test_yaml_file_is_up_to_date():
    """docs/api/openapi.yaml matches the routes; if not, run python scripts/export_openapi.py."""
    assert YAML_FILE.exists(), "run python scripts/export_openapi.py"
    assert yaml.safe_load(YAML_FILE.read_text(encoding="utf-8")) == app.openapi()


def test_request_body_operations_document_undecodable_bodies():
    """Every operation with a body documents the 400 FastAPI sends when the bytes can't be decoded."""
    for name, _, operation in OPERATIONS:
        if "requestBody" in operation:
            assert "400" in operation["responses"], name


def test_undecodable_body_is_400_and_malformed_json_is_422(client):
    """Bytes that aren't UTF-8 get 400 with a sentence; JSON that doesn't parse gets 422 with a field list."""
    headers = {"Content-Type": "application/json"}
    undecodable = client.post("/api/v1/auth/login", content=b"\xff\xfe{", headers=headers)
    assert undecodable.status_code == 400 and isinstance(undecodable.json()["detail"], str)
    malformed = client.post("/api/v1/auth/login", content=b"{bad", headers=headers)
    assert malformed.status_code == 422 and isinstance(malformed.json()["detail"], list)


def test_422_documents_exactly_framework_and_application_error_shapes():
    """Every 422 is documented as FastAPI's field list or an ErrorOut sentence, and nothing else."""
    spec = app.openapi()
    expected = {
        "oneOf": [
            {"$ref": "#/components/schemas/HTTPValidationError"},
            {"$ref": "#/components/schemas/ErrorOut"},
        ]
    }
    checked = 0

    for path, path_item in spec["paths"].items():
        for method, operation in path_item.items():
            if not isinstance(operation, dict):
                continue
            response = operation.get("responses", {}).get("422")
            if response is None:
                continue

            schema = response["content"]["application/json"]["schema"]
            assert schema == expected, f"Unexpected 422 contract: {method.upper()} {path}"
            checked += 1

    assert checked > 0


def test_review_comments_document_conflicts():
    """Commenting documents its 409 for suggestions on an approved post."""
    operation = app.openapi()["paths"]["/api/v1/review/posts/{post_id}/comments"]["post"]
    assert "409" in operation["responses"]


def test_campaign_patch_documents_nonempty_channels():
    """Editing a campaign documents channels as a list of at least one, never null."""
    schema = app.openapi()["components"]["schemas"]["CampaignFields"]["properties"]["channels"]

    def has_nonempty_array(node):
        if isinstance(node, dict):
            if node.get("type") == "array" and node.get("minItems") == 1:
                return True
            return any(has_nonempty_array(value) for value in node.values())
        if isinstance(node, list):
            return any(has_nonempty_array(value) for value in node)
        return False

    assert has_nonempty_array(schema)


def test_number_limits_use_json_schema_keywords():
    """Limits show as minimum and maximum (ge, le, gt and lt mean nothing to JSON Schema), and none is a float too big to be exact."""
    found = []

    def walk(node, path):
        if isinstance(node, dict):
            for key, value in node.items():
                if key in {"ge", "le", "gt", "lt"} and isinstance(value, (int, float)):
                    found.append(f"{path}/{key}")
                if key in {"minimum", "maximum"} and isinstance(value, float) and abs(value) >= 2**53:
                    found.append(f"{path}/{key}={value!r}")
                walk(value, f"{path}/{key}")
        elif isinstance(node, list):
            for index, value in enumerate(node):
                walk(value, f"{path}/{index}")

    walk(app.openapi(), "")
    assert found == []
    post_id = app.openapi()["components"]["schemas"]["ScheduleIn"]["properties"]["post_id"]
    assert post_id["maximum"] == MAX_DATABASE_ID


def test_select_option_schema_matches_generated_options():
    """option counts from 0 to one less than the options generated per post."""
    schema = app.openapi()["components"]["schemas"]["SelectIn"]["properties"]["option"]
    assert schema["minimum"] == 0
    assert schema["maximum"] == OPTIONS_PER_CHANNEL - 1


def test_decision_schema_documents_suggestion_condition():
    """Approving or rejecting documents that a suggested edit isn't allowed."""
    schema = app.openapi()["components"]["schemas"]["DecisionIn"]
    assert schema["if"]["properties"]["action"]["enum"] == ["approve", "reject"]
    assert "not" in schema["then"]
