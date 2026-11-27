"""Produce automated labels separately; human calibration is still required."""

import asyncio
import json
import uuid
from core.settings import ROOT
from agent.model import generate
from evals.runners.common import save


async def run():
    items = json.loads((ROOT / "evals/datasets/full_review/calibration_items.json").read_text())
    schema = {
        "type": "object",
        "properties": {
            "label": {"type": "string", "enum": ["supported", "partly_supported", "unsupported"]},
            "clarity": {"type": "integer", "minimum": 1, "maximum": 5},
            "relevance": {"type": "integer", "minimum": 1, "maximum": 5},
            "personalization": {"type": "integer", "minimum": 1, "maximum": 5},
            "reason": {"type": "string"},
        },
        "required": ["label", "clarity", "relevance", "personalization", "reason"],
        "additionalProperties": False,
    }
    rows = []
    for item in items:
        row = {"item_id": item["item_id"], "job_id": item["job_id"]}
        try:
            result = await generate(
                "quality_judge",
                {"job": item["job"], "proposal": item["proposal_text"], "evidence": item["evidence"]},
                uuid.uuid4().hex,
                schema,
            )
            row.update(result["output"], model=result["model"], api_usd=result["usd"])
        except Exception as exc:
            row["error"] = str(exc)[:500]
        rows.append(row)
        save("full_proposal_judge", {"status": "running", "human_calibrated": False, "rows": rows})
        print("quality judge", len(rows), row.get("label", "error"), flush=True)
    save(
        "full_proposal_judge",
        {
            "status": "complete",
            "human_calibrated": False,
            "rows": rows,
            "limitations": [
                "Uncalibrated model judgments; no official quality score",
                "Fifteen jobs with final and preverification candidates form 30 paired calibration items",
                "Model family overlaps writer; inspect biases against independent human labels",
            ],
        },
    )


if __name__ == "__main__":
    asyncio.run(run())
