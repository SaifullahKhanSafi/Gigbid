import uuid
from types import SimpleNamespace
from fastapi.testclient import TestClient
from apps.api.main import app
from core import db
from core.security import mask
from rag.ingest.github_mcp import file_text


def test_mcp_resource_content_is_ingested_instead_of_download_status():
    result = SimpleNamespace(
        content=[
            SimpleNamespace(type="text", text="successfully downloaded"),
            SimpleNamespace(
                type="resource",
                resource=SimpleNamespace(
                    text="# Actual repository\nImplemented API.",
                    uri="repo://owner/repo/sha/" + "a" * 40 + "/contents/README.md",
                ),
            ),
        ]
    )
    text, uri = file_text(result)
    assert text.startswith("# Actual repository") and "successfully downloaded" not in text
    assert "/sha/" in uri
    assert mask("secret " + "gsk_" + "x" * 30) == "secret [API_KEY]"


def test_repository_import_is_tenant_scoped_and_token_is_not_stored(monkeypatch):
    seen = []

    async def ingest(user, owner, repo, paths, metadata, access_token=None):
        seen.append((user, metadata, access_token))
        return [
            {
                "id": "imported-readme",
                "source": "https://github.com/owner/repo/blob/commit/README.md",
                "title": "repo/README.md",
            }
        ]

    monkeypatch.setattr("rag.ingest.github_mcp.ingest_repository", ingest)
    with TestClient(app) as client:
        session = client.post(
            "/api/auth/register", json={"email": uuid.uuid4().hex + "@example.test", "password": "test-password-123"}
        ).json()
        headers = {"Authorization": "Bearer " + session["access_token"]}
        payload = {
            "owner": "owner",
            "repo": "repo",
            "paths": ["README.md"],
            "access_token": "test-private-token-only-123456",
        }
        assert client.post("/api/portfolio/github", headers=headers, json=payload).status_code == 409
        client.put("/api/profile", headers=headers, json={"persona": "own", "floor_rate": 20, "weekly_connects": 100})
        assert (
            client.post("/api/portfolio/github", headers=headers, json=dict(payload, paths=["../private"])).status_code
            == 422
        )
        response = client.post("/api/portfolio/github", headers=headers, json=payload)
        assert response.status_code == 200 and response.json()["imported"] == 1
        assert seen[0][0] == session["user_id"] and seen[0][1]["persona"] == "own"
        assert not db.scan(session["user_id"], "oauth")
        assert payload["access_token"] not in response.text
