"""Native Ollama function calls followed by real read-only MCP dispatch (40 tasks/design)."""

import asyncio
import copy
import json
import os
import time
import uuid
import httpx
from core.settings import ROOT
from core.model_transport import ollama_headers
from agent.mcp_client import ToolGateway
from evals.runners.tool_eval import BASE
from evals.runners.common import save

ROLES = {
    "get_job": "scout",
    "search_jobs": "scout",
    "get_client_history": "risk",
    "get_connects_balance": "pricing",
    "list_messages": "liaison",
    "get_case_study": "fit",
    "list_skills": "fit",
    "free_slots": "liaison",
}


async def run():
    os.environ["GIGBID_MCP_TRANSPORT"] = "http"
    for i, name in enumerate(("portfolio", "marketplace", "workspace")):
        os.environ.setdefault(name.upper() + "_MCP_URL", f"http://127.0.0.1:{8101 + i}/mcp")
    snapshot = json.loads((ROOT / "tests/contract/tool_schemas.json").read_text())
    contracts = {tool["name"]: tool for tools in snapshot.values() for tool in tools}
    tasks = BASE * 5
    owners = {
        name: (
            "workspace_read"
            if name == "free_slots"
            else "portfolio_read"
            if name in ("get_case_study", "list_skills")
            else "marketplace_read"
        )
        for name, _, _ in BASE
    }
    prompt = (ROOT / "agent/prompts/native_tools.v1.md").read_text()
    rows = []
    async with httpx.AsyncClient(timeout=180, headers=ollama_headers()) as client:
        for design in ("fine", "coarse", "rewritten"):
            declarations = []
            if design == "coarse":
                for owner in sorted(set(owners.values())):
                    operations = [name for name in owners if owners[name] == owner]
                    declarations.append(
                        {
                            "type": "function",
                            "function": {
                                "name": owner,
                                "description": "Read data. Operations and their argument examples: "
                                + json.dumps({name: args for name, args, _ in BASE if name in operations}),
                                "parameters": {
                                    "type": "object",
                                    "properties": {
                                        "operation": {"type": "string", "enum": operations},
                                        "parameters": {"type": "object"},
                                    },
                                    "required": ["operation", "parameters"],
                                },
                            },
                        }
                    )
            else:
                for name, _, description in BASE:
                    schema = copy.deepcopy(contracts[name]["inputSchema"])
                    schema.get("properties", {}).pop("trace_id", None)
                    declarations.append(
                        {
                            "type": "function",
                            "function": {
                                "name": name,
                                "description": name.replace("_", " ")
                                if design == "fine"
                                else description + " Read only. No sending or spending.",
                                "parameters": schema,
                            },
                        }
                    )
            for i, (expected, arguments, instruction) in enumerate(tasks):
                started = time.perf_counter()
                row = {
                    "design": design,
                    "task_id": i,
                    "expected": expected,
                    "expected_arguments": arguments,
                    "selection_correct": False,
                    "arguments_correct": False,
                    "executed": False,
                }
                try:
                    response = await client.post(
                        os.getenv("OLLAMA_URL", "http://127.0.0.1:11434") + "/api/chat",
                        json={
                            "model": "qwen2.5:1.5b",
                            "messages": [
                                {"role": "system", "content": prompt},
                                {"role": "user", "content": instruction},
                            ],
                            "tools": declarations,
                            "stream": False,
                            "options": {"temperature": 0, "seed": 4016, "num_predict": 180},
                        },
                    )
                    response.raise_for_status()
                    raw = response.json()
                    calls = raw["message"].get("tool_calls", [])
                    row["calls"] = calls
                    row["tokens"] = raw.get("prompt_eval_count", 0) + raw.get("eval_count", 0)
                    if len(calls) != 1:
                        raise ValueError("Expected exactly one native function call")
                    fn = calls[0]["function"]
                    name, args = fn["name"], fn["arguments"]
                    if isinstance(args, str):
                        args = json.loads(args)
                    operation = args.get("operation") if design == "coarse" else name
                    actual = args.get("parameters", {}) if design == "coarse" else args
                    row["selection_correct"] = operation == expected and (
                        design != "coarse" or name == owners[expected]
                    )
                    # Optional trace_id is infrastructure metadata, not task content.
                    actual = {key: value for key, value in actual.items() if key != "trace_id"}
                    row["arguments_correct"] = row["selection_correct"] and actual == arguments
                    if operation not in ROLES or (design == "coarse" and name not in set(owners.values())):
                        raise ValueError("Unknown or non-read tool rejected")
                    async with ToolGateway("native-study-" + uuid.uuid4().hex, uuid.uuid4().hex) as gateway:
                        output = await gateway.call(ROLES[operation], operation, **actual)
                        row["executed"] = isinstance(output, dict)
                except Exception as exc:
                    row["error"] = str(exc)[:500]
                row["seconds"] = time.perf_counter() - started
                rows.append(row)
                save("native_tools", {"status": "running", "rows": rows})
                print("native", design, i + 1, row["arguments_correct"], row["executed"], flush=True)
    summary = {}
    for design in ("fine", "coarse", "rewritten"):
        rs = [r for r in rows if r["design"] == design]
        summary[design] = {
            "n": len(rs),
            **{
                key: sum(bool(r[key]) for r in rs) / len(rs)
                for key in ("selection_correct", "arguments_correct", "executed")
            },
            "mean_tokens": sum(r.get("tokens", 0) for r in rs) / len(rs),
        }
    save(
        "native_tools",
        {
            "status": "complete",
            "model": "qwen2.5:1.5b",
            "summary": summary,
            "rows": rows,
            "limitations": [
                "Eight simple read tasks repeated five times; low task diversity",
                "Coarse wrappers advertise explicit argument examples; schema/description differences are part of treatment",
                "Native selection and actual MCP execution are separate metrics",
                "No write actions or real account access",
            ],
        },
    )


if __name__ == "__main__":
    asyncio.run(run())
