"""CI metrics on 30 fixed synthetic jobs with explicit regression thresholds."""

from evals.runners.decision_eval import run
from rag.verify import verify, sentences
from rag.retriever import retrieve
from evals.runners.common import dataset, save


def claim_gate():
    """Thirty retrieved-evidence challenges, not an LLM proposal-quality study."""
    rows = []
    for record in dataset(30):
        job = record["job"]
        evidence = retrieve(job["description"], record["persona"], 5, requirements=job["skills"])
        assert evidence, f"No evidence for smoke job {job['id']}"
        item = evidence[0]
        # The verifier operates on sentence claims, not whole multi-paragraph documents.
        fact = sentences(item["text"])[0]
        supported = f'Portfolio excerpt: "{fact}" [{item["id"]}]'
        fabricated = f"I have 100 years of experience. [{item['id']}]"
        checked = verify(supported + "\n" + fabricated, evidence)
        final = verify(checked.text, evidence)
        unsupported = sum(c.status not in ("supported", "non_experience") for c in final.claims)
        retained = supported in checked.text
        rows.append({"job_id": job["id"], "unsupported_after": unsupported, "supported_retained": retained})
    save("smoke_claims", {"dataset": "synthetic_dev", "mode": "retrieved evidence challenge; no LLM", "rows": rows})
    assert sum(r["unsupported_after"] for r in rows) == 0, "Unsupported-claim regression"
    assert all(r["supported_retained"] for r in rows), "Verifier removed supported evidence"


if __name__ == "__main__":
    result = run(30, output_name="smoke_decisions")
    assert result["summary"]["all"]["bid_f1"] >= 0.9, "Bid/skip F1 regression"
    claim_gate()
    print("30-job smoke gate passed.")
