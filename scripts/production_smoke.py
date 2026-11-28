"""CI-only synthetic approval/restart exercise on real Postgres, Redis and Arq."""

import asyncio
import json
import os
import subprocess
import shutil
import time
import uuid
from pathlib import Path


def main():
    if os.getenv("GIGBID_PRODUCTION_SMOKE") != "1":
        raise RuntimeError("Set GIGBID_PRODUCTION_SMOKE=1 only against disposable test services")
    for name in ("DATABASE_URL", "CHECKPOINT_DATABASE_URL", "REDIS_URL"):
        if not os.getenv(name):
            raise RuntimeError(f"{name} is required")
    os.environ.update(
        GIGBID_MODEL_MODE="test", GIGBID_CLIENT_MODE="fixture", GIGBID_MCP_TRANSPORT="stdio", HF_HUB_OFFLINE="0"
    )
    from fastapi.testclient import TestClient
    from apps.api.main import app
    from core import db
    from worker.runner import enqueue
    from core.settings import RUNTIME
    from sentence_transformers import SentenceTransformer

    SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
    log = (RUNTIME / "production-worker.log").open("a")
    worker = None

    def start_worker():
        executable = shutil.which("arq")
        if not executable:
            raise RuntimeError("Installed Arq console entrypoint is missing")
        return subprocess.Popen([executable, "worker.settings.WorkerSettings"], stdout=log, stderr=log)

    def stop_worker():
        if worker and worker.poll() is None:
            worker.terminate()
            worker.wait(timeout=30)

    try:
        with TestClient(app) as client:
            session = client.post(
                "/api/auth/register",
                json={"email": uuid.uuid4().hex + "@example.test", "password": "production-smoke-test123"},
            ).json()
            user = session["user_id"]
            headers = {"Authorization": "Bearer " + session["access_token"]}
            response = client.post("/api/runs", headers=headers, json={"job_id": "demo-ml-0001"})
            assert response.status_code == 200, response.text
            run_id = response.json()["id"]
            worker = start_worker()

            def wait_for(status):
                deadline = time.monotonic() + 180
                while time.monotonic() < deadline:
                    record = client.get("/api/runs/" + run_id, headers=headers).json()
                    if record["status"] == status:
                        return record
                    assert worker.poll() is None, "Arq worker exited; inspect production-worker.log"
                    if record["status"] in ("needs_attention", "blocked", "skipped"):
                        raise AssertionError(f"Unexpected terminal state: {record['status']}")
                    time.sleep(1)
                raise AssertionError(f"Timeout waiting for {status}")

            wait_for("awaiting_approval")
            stop_worker()
            # Approval is durably queued while no worker process exists.
            approved = client.post("/api/runs/" + run_id + "/approval", headers=headers, json={"action": "approve"})
            assert approved.status_code == 200, approved.text
            worker = start_worker()
            wait_for("submitted")
            wallet_before = db.get(user, "wallet", "balance")
            assert len(db.scan(user, "proposal")) == 1
            stop_worker()
            worker = start_worker()
            asyncio.run(enqueue(user, run_id))
            time.sleep(8)
            assert db.get(user, "wallet", "balance") == wallet_before
            assert len(db.scan(user, "proposal")) == 1
            from qdrant_client import QdrantClient

            vector = QdrantClient(url=os.environ["QDRANT_URL"])
            collections = vector.get_collections().collections
            assert collections and any(vector.count(c.name).count > 0 for c in collections)
            from core.telemetry import provider, span
            from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExportResult
            from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
            from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

            probe = InMemorySpanExporter()
            provider.add_span_processor(SimpleSpanProcessor(probe))
            with span("production-collector-probe", run_id):
                pass
            sent = OTLPSpanExporter(endpoint=os.environ["OTEL_EXPORTER_OTLP_ENDPOINT"]).export(
                probe.get_finished_spans()
            )
            assert sent == SpanExportResult.SUCCESS, "Collector did not accept the actual OTLP span"
            report = {
                "postgres": True,
                "redis": True,
                "arq_separate_process": True,
                "approval_survives_worker_restart": True,
                "replay_single_proposal": True,
                "wallet_unchanged_on_replay": True,
                "networked_qdrant_has_evidence": True,
                "phoenix_otlp_export_accepted": True,
                "models": "deterministic test doubles",
                "marketplace": "synthetic local fixture",
            }
            Path("evals/results/production_smoke.json").write_text(json.dumps(report, indent=2))
            print(json.dumps(report, indent=2))
    finally:
        stop_worker()
        log.close()


if __name__ == "__main__":
    main()
