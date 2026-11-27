import uuid
import pytest
from core import db
from worker.runner import execute_run


@pytest.mark.asyncio
async def test_redelivered_completed_run_never_opens_tools(monkeypatch):
    user = "terminal-" + uuid.uuid4().hex
    run_id = uuid.uuid4().hex
    record = {"id": run_id, "status": "submitted", "kind": "bid", "state": {"tokens": 123}}
    db.put(user, "run", run_id, record)
    def forbidden(*args, **kwargs):
        raise AssertionError("Completed run must never reopen models or MCP")
    monkeypatch.setattr("worker.runner.ToolGateway", forbidden)
    await execute_run({}, user, run_id)
    assert db.get(user, "run", run_id) == record
