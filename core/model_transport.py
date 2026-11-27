"""Authentication shared by Ollama-compatible inference callers."""

import os
import asyncio
import json
import httpx
from jsonschema import validate
from core.settings import ROOT


def ollama_headers():
    key = os.getenv("OLLAMA_API_KEY", "")
    return {"Authorization": "Bearer " + key} if key else {}


def backend_for(node):
    backend = os.getenv("GIGBID_MODEL_BACKEND", "ollama")
    if backend not in {"ollama", "groq", "hybrid"}:
        raise ValueError("GIGBID_MODEL_BACKEND must be ollama, groq or hybrid")
    return (
        "groq"
        if backend == "groq"
        or (backend == "hybrid" and node in os.getenv("GIGBID_GROQ_NODES", "writer,critic").split(","))
        else "ollama"
    )


async def complete(payload, node, timeout=180):
    """Normalize local/cloud outputs; cloud routing is explicit and never a silent fallback."""
    backend = backend_for(node)
    if backend == "groq":
        key = os.getenv("GROQ_API_KEY")
        if not key:
            raise RuntimeError("GROQ_API_KEY is required for the selected Groq routing")
        try:
            input_price = float(os.environ["GROQ_INPUT_USD_PER_MILLION"])
            output_price = float(os.environ["GROQ_OUTPUT_USD_PER_MILLION"])
            if min(input_price, output_price) < 0:
                raise ValueError()
        except (KeyError, ValueError):
            raise RuntimeError("Set verified non-negative Groq input/output USD prices per million tokens") from None
        body = {
            "model": os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
            "messages": list(payload["messages"]),
            "response_format": {"type": "json_object"},
            "temperature": 0,
            "max_completion_tokens": 1800,
            "stream": False,
        }
        body["messages"] = [
            {
                "role": "system",
                "content": (ROOT / "agent/prompts/structured_output.v1.md").read_text()
                + "\n"
                + json.dumps(payload.get("format", {})),
            }
        ] + body["messages"]
        url = "https://api.groq.com/openai/v1/chat/completions"
        headers = {"Authorization": "Bearer " + key}
    else:
        url = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/") + "/api/chat"
        headers, body = ollama_headers(), payload
    async with httpx.AsyncClient(timeout=timeout) as client:
        for attempt in range(3):
            response = await client.post(url, json=body, headers=headers)
            if response.status_code not in (429, 502, 503, 504) or attempt == 2:
                break
            try:
                delay = float(response.headers.get("retry-after", 2**attempt))
            except ValueError:
                delay = 2**attempt
            if delay > 10:
                break
            await asyncio.sleep(max(0, delay))
        response.raise_for_status()
        raw = response.json()
    if backend == "groq":
        usage = raw.get("usage", {})
        incoming, outgoing = usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)
        if not usage or not isinstance(incoming, int) or not isinstance(outgoing, int):
            raise ValueError("Groq usage missing; cannot report cost accurately")
        cached = usage.get("prompt_tokens_details", {}).get("cached_tokens", 0) or 0
        if not isinstance(cached, int) or not 0 <= cached <= incoming:
            raise ValueError("Invalid cached token usage")
        if cached and not os.getenv("GROQ_CACHED_INPUT_USD_PER_MILLION"):
            raise ValueError("Set the verified cached-input price to estimate Groq costs")
        cached_price = float(os.getenv("GROQ_CACHED_INPUT_USD_PER_MILLION", "0"))
        raw = {
            "message": raw["choices"][0]["message"],
            "prompt_eval_count": incoming,
            "eval_count": outgoing,
            "model": raw.get("model", body["model"]),
            "api_usd": ((incoming - cached) * input_price + cached * cached_price + outgoing * output_price)
            / 1_000_000,
        }
        raw["cost_basis"] = "Token-usage estimate at configured rates; excludes credits, taxes and tier differences"
    else:
        raw.update(model=payload["model"], api_usd=0)
    parsed = json.loads(raw["message"]["content"])
    if isinstance(payload.get("format"), dict):
        validate(parsed, payload["format"])
    raw["backend"] = backend
    return raw
