"""Repository reads use GitHub's official MCP server, not browser scraping or raw HTTP."""

import os
import re
import json
import base64
from langchain_mcp_adapters.client import MultiServerMCPClient
from core import db
from core.security import mask
from rag.retriever import reindex


def file_text(result):
    resources = [
        b.resource for b in result.content if getattr(b, "type", "") == "resource" and hasattr(b.resource, "text")
    ]
    if resources:
        return "\n".join(r.text for r in resources), str(resources[0].uri)
    text = "\n".join(getattr(b, "text", "") for b in result.content)
    try:
        body = json.loads(text)
    except ValueError:
        if text.lower().startswith("successfully downloaded"):
            raise ValueError("GitHub returned a status message without file content")
        return text, ""
    if isinstance(body, dict) and isinstance(body.get("content"), str):
        content = (
            base64.b64decode(body["content"]).decode("utf-8") if body.get("encoding") == "base64" else body["content"]
        )
        return content, ""
    raise ValueError("Select a text file, not a directory or binary object")


async def ingest_repository(tenant, owner, repo, paths, metadata, access_token=None):
    token = access_token or os.getenv("GITHUB_TOKEN")
    if not token:
        raise RuntimeError("GITHUB_TOKEN with minimal repository-read permissions is required")
    if len(paths) > 30 or any(".." in p.split("/") for p in paths):
        raise ValueError("Invalid repository path list")
    client = MultiServerMCPClient(
        {
            "github": {
                "transport": "streamable_http",
                "url": os.getenv("GITHUB_MCP_URL", "https://api.githubcopilot.com/mcp/"),
                "headers": {"Authorization": "Bearer " + token},
            }
        }
    )
    items = []
    async with client.session("github") as session:
        tools = await session.list_tools()
        if not any(t.name == "get_file_contents" for t in tools.tools):
            raise RuntimeError("GitHub get_file_contents tool unavailable; review its advertised schema")
        for path in paths:
            result = await session.call_tool("get_file_contents", {"owner": owner, "repo": repo, "path": path})
            if result.isError:
                raise RuntimeError("GitHub MCP read failed")
            # Retain tool text as evidence, with source provenance; no automatic claims of success.
            text, resource_uri = file_text(result)
            if not text.strip() or len(text.encode("utf-8")) > 3_000_000:
                raise ValueError("Select a non-empty text file of at most 3 MB")
            revision = re.search(r"/sha/([a-f0-9]{40})/contents/", resource_uri)
            ref = revision.group(1) if revision else "HEAD"
            import hashlib

            item = dict(
                metadata,
                id=hashlib.sha256((owner + repo + path + text).encode()).hexdigest()[:24],
                title=repo + "/" + path,
                text=mask(text),
                source=f"https://github.com/{owner}/{repo}/blob/{ref}/{path}",
                approved_claims=[],
                synthetic=False,
                provenance="GitHub official MCP get_file_contents; user-selected repository",
            )
            db.put(tenant, "evidence", item["id"], item)
            items.append(item)
    reindex(tenant)
    return items
