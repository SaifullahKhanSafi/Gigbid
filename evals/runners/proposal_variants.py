"""Paired proposal-stage measurements; no sends and no official/human outcome claims."""

import argparse
import asyncio
import time
import uuid
from collections import Counter
import numpy as np
from agent.model import generate
from agent.nodes.logic import extractive_draft, quote, compliance
from rag.retriever import retrieve
from rag.verify import verify
from evals.runners.common import dataset, save
from support.simulated_clients import judge_proposal


async def run(limit=30, variants=("V0", "V1"), clients=False):
    groups = {p: [x for x in dataset() if x["persona"] == p and x["bid"]] for p in ("ml", "web", "data")}
    jobs = [groups[p][i] for i in range((limit + 2) // 3) for p in groups][:limit]
    rows = []
    for item in jobs:
        job = item["job"]
        for variant in variants:
            start = time.perf_counter()
            row = {"job_id": job["id"], "persona": item["persona"], "variant": variant, "job": job}
            try:
                evidence = retrieve(job["description"], item["persona"], 5, variant=variant, requirements=job["skills"])
                generation = await generate("writer", {"job": job, "evidence": evidence}, uuid.uuid4().hex)
                plan = generation["output"].get("plan", "")
                # Keep raw model-plan assertions visible before the extractive final writer.
                plan_claims = verify(plan, evidence).claims
                text = extractive_draft(job, evidence, plan)
                checked = verify(text, evidence)
                critique = await generate(
                    "critic", {"job": job, "draft": checked.model_dump(), "evidence": evidence}, uuid.uuid4().hex
                )
                verdict = compliance(checked.text, evidence)
                row.update(
                    proposal=checked.text,
                    evidence=evidence,
                    raw_plan=plan,
                    raw_unsupported=sum(c.status in ("unsupported", "partly_supported") for c in plan_claims),
                    final_unsupported=sum(
                        c.status in ("unsupported", "partly_supported") for c in verify(checked.text, evidence).claims
                    ),
                    tokens=generation["prompt_tokens"]
                    + generation["completion_tokens"]
                    + critique["prompt_tokens"]
                    + critique["completion_tokens"],
                    api_usd=generation["usd"] + critique["usd"],
                    critique=critique["output"],
                    compliance=verdict.model_dump(),
                    proposal_seconds=time.perf_counter() - start,
                )
                if clients:
                    row["local_client"] = await judge_proposal(job, checked.text, quote(job, 20, 45).amount, evidence)
            except Exception as exc:
                row["error"] = str(exc)[:500]
            row["total_seconds"] = time.perf_counter() - start
            rows.append(row)
            save("proposal_variants", {"status": "running", "rows": rows})
            print("proposal comparison", len(rows), job["id"], variant, row.get("error", "ok"), flush=True)
    summary = {}
    for variant in variants:
        rs = [r for r in rows if r["variant"] == variant]
        done = [r for r in rs if "proposal" in r]
        outcomes = [r["local_client"] for r in rs if r.get("local_client")]
        summary[variant] = {
            "n": len(rs),
            "completed": len(done),
            "errors": len([r for r in rs if "error" in r]),
            "raw_unsupported_per_plan": float(np.mean([r["raw_unsupported"] for r in done])) if done else None,
            "unsupported_per_proposal": float(np.mean([r["final_unsupported"] for r in done])) if done else None,
            "p95_proposal_seconds": float(np.percentile([r["proposal_seconds"] for r in done], 95)) if done else None,
            "mean_api_usd_per_proposal": float(np.mean([r["api_usd"] for r in done])) if done else None,
            "local_client_stages": dict(Counter(o["stage"] for o in outcomes)),
            "local_reply_rate": sum(o["stage"] in ("replied", "interview", "hired") for o in outcomes) / len(outcomes)
            if outcomes
            else None,
            "official_gigsim_reply_rate": None,
            "calibrated_judge_score": None,
        }
    return save(
        "proposal_variants",
        {
            "status": "complete",
            "summary": summary,
            "rows": rows,
            "limitations": [
                "Fixed balanced bid-eligible synthetic subset; shared ontology",
                "Proposal stage only: retrieval, writer, verifier, one critic, compliance; no full graph or dispatch",
                "Raw model-plan rejection is a conservative verifier metric, not semantic truth labels",
                "Local client uses uncalibrated synthetic judge and is not official GigSim",
                "No independent human quality judgment; nulls remain null",
                "Warm model and embedding cache; latency excludes initial downloads and hosting",
            ],
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=30)
    parser.add_argument("--variants", nargs="+", default=["V0", "V1"])
    parser.add_argument("--clients", action="store_true")
    args = parser.parse_args()
    asyncio.run(run(args.limit, args.variants, args.clients))
