import uuid
import pytest
from core import db
from worker.runner import execute_run


@pytest.mark.asyncio
async def test_nested_startup_error_reaches_run_without_secret(monkeypatch, caplog):
    user, run_id = "diagnostic-" + uuid.uuid4().hex, uuid.uuid4().hex
    secret = "private-value-for-nested-failure-test"
    monkeypatch.setenv("GROQ_API_KEY", secret)
    db.put(user, "run", run_id, {"id": run_id, "kind": "bid", "status": "queued", "state": {}})

    class FailedGateway:
        async def __aenter__(self):
            raise ExceptionGroup(
                "unhandled errors in a TaskGroup", [RuntimeError("service connection closed " + secret)]
            )

        async def __aexit__(self, *args):
            pass

    monkeypatch.setattr("worker.runner.ToolGateway", lambda *args: FailedGateway())
    await execute_run({}, user, run_id)
    record = db.get(user, "run", run_id)
    assert record["status"] == "needs_attention"
    assert "service connection closed" in record["error"]
    assert secret not in record["error"] and secret not in caplog.text
