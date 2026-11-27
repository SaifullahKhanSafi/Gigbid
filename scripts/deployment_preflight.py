"""Read-only service checks. Exit nonzero on failures; never prints credentials."""

import argparse
import asyncio
import json
import os
from urllib.parse import urlsplit
import httpx
from core.model_transport import backend_for, ollama_headers
from core.settings import config


async def run():
    results = []

    async def check(name, callback):
        try:
            await callback()
            results.append({"check": name, "status": "passed"})
        except Exception:
            results.append(
                {
                    "check": name,
                    "status": "failed",
                    "hint": "Check service configuration/connectivity; secrets and raw exceptions are deliberately omitted",
                }
            )

    async def postgres():
        import psycopg

        if not os.getenv("DATABASE_URL") or not os.getenv("CHECKPOINT_DATABASE_URL"):
            raise ValueError()
        for url in {os.environ["DATABASE_URL"], os.environ["CHECKPOINT_DATABASE_URL"]}:
            async with await psycopg.AsyncConnection.connect(url, connect_timeout=10) as conn:
                await conn.execute("SELECT 1")

    async def redis():
        from redis.asyncio import Redis

        if not os.getenv("REDIS_URL"):
            raise ValueError()
        client = Redis.from_url(os.environ["REDIS_URL"], socket_connect_timeout=10)
        try:
            assert await client.ping()
        finally:
            await client.aclose()

    async def secrets():
        from core.settings import secret
        from cryptography.fernet import Fernet

        secret()
        Fernet(os.environ["OAUTH_ENCRYPTION_KEY"].encode())

    async def models():
        selected = {backend_for(n) for n in ("analyst", "writer", "critic", "liaison", "simulated_client")}
        async with httpx.AsyncClient(timeout=15) as client:
            if "groq" in selected:
                r = await client.get(
                    "https://api.groq.com/openai/v1/models",
                    headers={"Authorization": "Bearer " + os.environ["GROQ_API_KEY"]},
                )
                r.raise_for_status()
                assert os.getenv("GROQ_MODEL", "openai/gpt-oss-20b") in {m["id"] for m in r.json()["data"]}
                for name in ("GROQ_INPUT_USD_PER_MILLION", "GROQ_OUTPUT_USD_PER_MILLION"):
                    assert float(os.environ[name]) >= 0
            if "ollama" in selected:
                url = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434")
                if os.getenv("RENDER") and urlsplit(url).hostname in ("localhost", "127.0.0.1"):
                    raise ValueError()
                r = await client.get(url.rstrip("/") + "/api/tags", headers=ollama_headers())
                r.raise_for_status()
                profile = config()["models"]["profiles"][config()["models"]["profile"]]
                required = {
                    profile[config()["models"]["nodes"].get(n, "router")]
                    for n in ("analyst", "writer", "critic", "liaison")
                    if backend_for(n) == "ollama"
                }
                assert required <= {m["name"] for m in r.json()["models"]}

    async def vectors():
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.get(os.environ["QDRANT_URL"].rstrip("/") + "/collections")
            response.raise_for_status()

    async def traces():
        base = os.environ["OTEL_EXPORTER_OTLP_ENDPOINT"].removesuffix("/v1/traces")
        async with httpx.AsyncClient(timeout=15) as client:
            response = await client.get(base.rstrip("/") + "/healthz")
            response.raise_for_status()

    for name, fn in (
        ("shared_secrets", secrets),
        ("postgres", postgres),
        ("redis", redis),
        ("model_endpoints", models),
        ("vector_store", vectors),
        ("trace_collector", traces),
    ):
        await check(name, fn)
    print(
        json.dumps(
            {"checks": results, "note": "Read-only checks do not prove inference, worker recovery or public uptime"},
            indent=2,
        )
    )
    return all(row["status"] == "passed" for row in results)


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    raise SystemExit(0 if asyncio.run(run()) else 1)
