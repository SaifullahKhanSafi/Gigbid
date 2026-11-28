import uuid
from fastapi.testclient import TestClient
from core import db
from apps.api.main import app


def test_retry_clears_current_error_and_preserves_saved_progress(monkeypatch):
    calls = []

    async def enqueue(user, run_id):
        calls.append((user, run_id))

    monkeypatch.setattr("apps.api.routers.routes.enqueue", enqueue)
    with TestClient(app) as client:
        session = client.post(
            "/api/auth/register",
            json={"email": uuid.uuid4().hex + "@example.test", "password": "retry-test-password-123"},
        ).json()
        user = session["user_id"]
        headers = {"Authorization": "Bearer " + session["access_token"]}
        db.put(
            user,
            "run",
            "failed-run",
            {
                "id": "failed-run",
                "kind": "bid",
                "status": "needs_attention",
                "error": "Old TaskGroup failure",
                "updated": 1,
                "state": {"events": [{"node": "scout"}]},
            },
        )
        response = client.post("/api/runs/failed-run/retry", headers=headers)
        assert response.status_code == 200
        assert response.json()["error"] is None and response.json()["updated"] > 1
        assert response.json()["state"]["events"] == [{"node": "scout"}]
        assert client.post("/api/runs/failed-run/retry", headers=headers).status_code == 409
        assert len(calls) == 1
