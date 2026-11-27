import uuid
import pytest
from concurrent.futures import ThreadPoolExecutor
from core.security import tenant_context, token
from mcp_servers.workspace.server import create_email_draft, create_interview_hold, free_slots


def test_workspace_preview_approval_and_replay():
    user = "workspace-" + uuid.uuid4().hex
    tenant_context.set(user)
    preview = create_email_draft("I would confirm the interview time.", "draft-" + user)
    with pytest.raises(Exception):
        create_email_draft("I would confirm the interview time.", "draft-" + user, dry_run=False)
    grant = token(user, "approved_write", hash=preview["payload_hash"])
    first = create_email_draft("I would confirm the interview time.", "draft-" + user, grant, False)
    assert create_email_draft("I would confirm the interview time.", "draft-" + user, grant, False) == first
    start = free_slots(1)["slots"][0]["start"]
    preview = create_interview_hold(start, "hold-" + user)
    hold = create_interview_hold(
        start, "hold-" + user, token(user, "approved_write", hash=preview["payload_hash"]), False
    )
    assert hold["start"] == start
    assert not any(s["start"] == start for s in free_slots(1)["slots"])


def test_workspace_concurrent_hold_is_atomic():
    user = "workspace-race-" + uuid.uuid4().hex
    tenant_context.set(user)
    start = free_slots(1)["slots"][0]["start"]

    def attempt(key):
        tenant_context.set(user)
        preview = create_interview_hold(start, key)
        grant = token(user, "approved_write", hash=preview["payload_hash"])
        try:
            return create_interview_hold(start, key, grant, False)
        except ValueError:
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(attempt, ["first", "second"]))
    assert sum(result is not None for result in results) == 1
    winner = next(result for result in results if result)
    assert attempt(winner["idempotency_key"]) == winner
