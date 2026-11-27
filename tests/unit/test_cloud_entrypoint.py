import pytest
from scripts.serve import main


def test_production_rejects_missing_database(monkeypatch):
    monkeypatch.setenv("GIGBID_ENV", "production")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        main()


def test_entrypoint_uses_render_port(monkeypatch):
    import uvicorn

    calls = []
    monkeypatch.setenv("GIGBID_ENV", "development")
    monkeypatch.setenv("PORT", "10000")
    monkeypatch.delenv("REVIEWER_EMAIL", raising=False)
    monkeypatch.delenv("REVIEWER_PASSWORD", raising=False)
    monkeypatch.setattr(uvicorn, "run", lambda *args, **kwargs: calls.append(kwargs))
    main()
    assert calls[0]["port"] == 10000 and calls[0]["host"] == "0.0.0.0"
