import json
import httpx
import pytest
from jsonschema import ValidationError
from core.model_transport import complete, backend_for, ollama_headers

PAYLOAD = {
    "model": "local-model",
    "messages": [{"role": "user", "content": "JSON please"}],
    "format": {"type": "object", "properties": {"plan": {"type": "string"}}, "required": ["plan"]},
}


def test_hybrid_routing_and_ollama_auth(monkeypatch):
    monkeypatch.setenv("GIGBID_MODEL_BACKEND", "hybrid")
    monkeypatch.setenv("GIGBID_GROQ_NODES", "writer,critic")
    assert backend_for("writer") == "groq"
    assert backend_for("analyst") == "ollama"
    monkeypatch.setenv("OLLAMA_API_KEY", "unit-test-key")
    assert ollama_headers() == {"Authorization": "Bearer unit-test-key"}


@pytest.mark.asyncio
async def test_groq_usage_schema_and_cost(monkeypatch):
    monkeypatch.setenv("GIGBID_MODEL_BACKEND", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "unit-test-key")
    monkeypatch.setenv("GROQ_INPUT_USD_PER_MILLION", "1")
    monkeypatch.setenv("GROQ_OUTPUT_USD_PER_MILLION", "2")
    monkeypatch.setenv("GROQ_CACHED_INPUT_USD_PER_MILLION", "0.5")

    def handler(request):
        assert request.url.host == "api.groq.com"
        assert request.headers["authorization"] == "Bearer unit-test-key"
        assert json.loads(request.content)["response_format"] == {"type": "json_object"}
        return httpx.Response(
            200,
            json={
                "model": "cloud-model",
                "usage": {
                    "prompt_tokens": 1000,
                    "completion_tokens": 100,
                    "prompt_tokens_details": {"cached_tokens": 200},
                },
                "choices": [{"message": {"content": '{"plan":"I would test it."}'}}],
            },
        )

    original = httpx.AsyncClient
    monkeypatch.setattr(
        httpx, "AsyncClient", lambda **kwargs: original(transport=httpx.MockTransport(handler), **kwargs)
    )
    result = await complete(PAYLOAD, "writer")
    assert result["backend"] == "groq" and result["model"] == "cloud-model"
    assert result["api_usd"] == pytest.approx(0.0011)


@pytest.mark.asyncio
async def test_cloud_without_key_never_falls_back(monkeypatch):
    monkeypatch.setenv("GIGBID_MODEL_BACKEND", "groq")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="GROQ_API_KEY"):
        await complete(PAYLOAD, "writer")


@pytest.mark.asyncio
async def test_local_schema_rejects_invalid_output(monkeypatch):
    monkeypatch.setenv("GIGBID_MODEL_BACKEND", "ollama")
    original = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kwargs: original(
            transport=httpx.MockTransport(lambda request: httpx.Response(200, json={"message": {"content": "{}"}})),
            **kwargs,
        ),
    )
    with pytest.raises(ValidationError):
        await complete(PAYLOAD, "writer")
