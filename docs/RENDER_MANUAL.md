# Manual Render deployment with Groq

The application has not yet been deployed to your Render account. A valid Blueprint and green container tests are preparation, not proof of a public running service.

## Use Groq on Render and Ollama locally

This is the simplest arrangement. The repository remains runnable with local open models; Render uses an explicitly selected cloud provider. Groq hosts an open-weight model, and usage-based API cost estimates are recorded. Cloud requests send job text and retrieved portfolio evidence to Groq. Synthetic demo data can be used during review.

Local `.env` defaults:

```dotenv
GIGBID_MODEL_BACKEND=ollama
OLLAMA_URL=http://127.0.0.1:11436
```

Optional local hybrid mode routes only Writer/Critic to Groq:

```dotenv
GIGBID_MODEL_BACKEND=hybrid
GIGBID_GROQ_NODES=writer,critic
GROQ_API_KEY=your-private-key
GROQ_MODEL=openai/gpt-oss-20b
GROQ_INPUT_USD_PER_MILLION=0.075
GROQ_OUTPUT_USD_PER_MILLION=0.30
GROQ_CACHED_INPUT_USD_PER_MILLION=0.037
```

Prices were checked against [Groq's model page](https://console.groq.com/docs/model/openai/gpt-oss-20b) on November 27, 2026. Recheck your account's model availability, pricing and limits. Estimates use reported prompt/completion/cache tokens and configured rates, excluding credits, taxes and tier differences. Missing cloud keys or pricing cause an explicit error; no silent provider fallback is used. Local inference has no API fee but still consumes hardware and electricity.

## Deploy

1. Open Render Dashboard and connect GitHub repository `SaifullahKhanSafi/Gigbid`, branch `main`.
2. Choose **New â†’ Blueprint**. Set Blueprint Path to `infra/render.yaml`.
3. Review resource charges before applying. The Blueprint creates a web service, background worker, PostgreSQL database, Redis-compatible queue, private Qdrant vector service and private Phoenix trace collector with persistent disks. It does not create an Ollama/GPU server.
4. Supply `GROQ_API_KEY` privately in Render. Generate `OAUTH_ENCRYPTION_KEY` locally using `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`. Supply a reviewer email and a unique password of at least 12 characters. Never put these values in GitHub or a public submission comment.
5. Render generates `GIGBID_SECRET` once. The worker references the web service's secret, encryption key and Groq key automatically. Both services use the same database and queue.
6. Apply the Blueprint. Review web and worker logs. The image includes React and FastAPI; no separate Static Site is required. The entrypoint reads Render's `PORT`, binds `0.0.0.0`, validates production configuration and creates the reviewer account only if absent. Changing the environment password does not reset an existing account.
7. Open the resulting web URL and set `PUBLIC_BASE_URL` and `CORS_ORIGINS` on the web service to that exact HTTPS origin. Redeploy the web service.
8. From the web service's Render Shell, run `python -m scripts.deployment_preflight`. It checks database connections, Redis, secrets, model availability, the vector store and trace-collector health without generating content. A nonzero exit indicates a failed check; it deliberately omits raw exceptions and credentials.
9. Sign in as the reviewer. Test a complete synthetic proposal through explicit approval and client reply. Test edit/reapproval and rejection, then restart the worker and refresh. Verify exactly one proposal and one Connects debit.
10. Save the public URL and real test evidence in the submission. `/api/health` alone does not establish that inference and the worker work.

The web and worker use Standard plans to allow more memory for embeddings and MCP subprocesses; review the increased charges before applying. This is initial sizing, not a measured Render capacity recommendation. Monitor memory during embedding loading and MCP subprocess startup; increase memory if logs show resource exhaustion. A Groq key and actual paid/free account limits have not been verified in this workspace.

## Use both providers from Render

Change shared group `GIGBID_MODEL_BACKEND` to `hybrid`, add `GIGBID_GROQ_NODES=writer,critic`, and configure `OLLAMA_URL` in that group to a reachable HTTPS Ollama-compatible endpoint. Add `OLLAMA_API_KEY` privately if your proxy requires a Bearer key. Set both variables for web and worker through the shared environment configuration.

`localhost` on Render is the Render container. It cannot reach `D:\ollama\models`. If the endpoint runs on your CUDA computer, that computer and its secured connection must stay available. Do not expose an unprotected raw Ollama port. The default cloud-only Blueprint avoids this dependency.

## Traces and official services

The Blueprint now wires private Qdrant and Phoenix services through service-host environment references. Their endpoints stay on Render's private network. Phoenix's UI is not publicly exposed by this Blueprint; use an authenticated frontend/proxy or a separately secured collector if you need public reviewer trace views. Do not publish private portfolio traces unprotected.

For an alternate collector, set `OTEL_EXPORTER_OTLP_ENDPOINT` to your reachable Phoenix/OTLP collector on both services to obtain hosted trace views. Public JSON trace exports are separate artifacts; private collector wiring does not establish a public shared trace URL. Official GigSim and live Upwork remain separate configuration/account steps; deploying in `local_sim` continues to use the labelled synthetic substitute.

Sources: [Render Blueprints](https://render.com/docs/infrastructure-as-code), [Blueprint schema](https://render.com/docs/blueprint-spec), [Groq structured output](https://console.groq.com/docs/structured-outputs).
