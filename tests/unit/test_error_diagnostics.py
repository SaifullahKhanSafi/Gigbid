from core.errors import error_summary, error_traceback, contains_error
from agent.mcp_client import MarketplaceUnavailable


def test_taskgroup_exposes_leaf_and_redacts_credentials(monkeypatch):
    secret = "private-test-key-for-diagnostics"
    monkeypatch.setenv("GROQ_API_KEY", secret)
    error = ExceptionGroup(
        "unhandled errors in a TaskGroup", [ExceptionGroup("nested", [RuntimeError("Connection closed; " + secret)])]
    )
    error.add_note("MCP server startup: portfolio")
    text = error_summary(error)
    assert "portfolio" in text and "Connection closed" in text
    assert secret not in text and secret not in error_traceback(error)


def test_nested_retryable_error_is_detected_and_cycles_are_bounded():
    error = ExceptionGroup("group", [MarketplaceUnavailable("temporary outage")])
    assert contains_error(error, MarketplaceUnavailable)
    other = RuntimeError("cycle")
    other.__cause__ = other
    assert not contains_error(other, MarketplaceUnavailable)
    assert error_summary(other) == "RuntimeError"


def test_unknown_url_and_bearer_credentials_are_redacted():
    text = error_summary(RuntimeError("Failed https://user:password@example.test/path with Bearer abcDEF123456789"))
    assert "password" not in text and "abcDEF123456789" not in text
