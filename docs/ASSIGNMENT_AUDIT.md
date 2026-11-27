# Assignment audit — November 27, 2026

The supplied 14-page AI-4016 assignment PDF is the requirement source. Its instructions are treated as assignment specifications; the user's request authorizes reviewing and repairing this project and publishing it to `SaifullahKhanSafi/Gigbid`. The configured local `origin` points to `Gigbid-AI-Simulator`; publication for this review explicitly targets the requested `Gigbid` URL without changing origin.

## Findings reported before implementation

1. The last published GitHub Actions run failed before browser tests started. Its log ends with `Playwright does not support ffmpeg on ubuntu26.04-x64`. `ubuntu-latest` had migrated beyond the pinned browser tooling's support.
2. The smoke workflow ran only for pull requests and tested unsupported claims with a single hand-written example. It did not ensure supported content survived filtering.
3. Workspace writes performed separate read/write transactions. Concurrent requests could overwrite an idempotency receipt or hold one slot twice.
4. Requirement tracking still described Inspector screenshots as pending although three captures exist. It described remote CI as pending rather than failed. README lacked the required architecture comparison table.
5. External and research deliverables remained incomplete; passing CI would not resolve them.

## Repairs implemented

- Pin both workflows to Ubuntu 24.04; retain the existing tests and browser installation. Split frontend dependency/build/browser/test steps, retain failure artifacts, set job timeouts and read-only repository permissions.
- Run the synthetic smoke workflow on pushes and pull requests. For 30 fixed jobs, require bid F1 at least 0.90, zero surviving fabricated claims, and preservation of the cited supported sentence. This is a deterministic retrieved-evidence challenge, not an LLM quality or official outcome study.
- Serialize workspace mutations using a database transaction and tenant lock; detect conflicting keys and duplicate slots; atomically save the slot with its receipt. Test concurrent booking plus replay.
- Reject virtual environments, runtime files and node_modules in the Git index through the repository guard. No local virtual environment is published.
- Add measured architecture results and explicit missing-metric boundaries to README; update traceability.

## Remaining requirements requiring external inputs or additional studies

| Requirement | Remaining work |
|---|---|
| Official GigSim | Obtain instructor URL, token, route specification, personas, dev labels and November 2 policy update; run the official contracts/outcomes. Current substitutes remain synthetic. |
| Live Upwork and GitHub MCP | Complete owner account authorization and validate real advertised schemas. Mock adapter tests are not proof of a real connection. |
| Calibrated quality judge | At least 30 independently human-labelled items, actual judge labels, Cohen's kappa, and disagreement inspection. Existing model-plan sheets are preparation; full-proposal calibration is still required. |
| Blind panel | Independent classmates must rate anonymized complete proposals; no model-generated human labels. |
| R&D A | Existing 40-task study measures JSON tool selection. Execute a native tool-call comparison if claiming fully demonstrated tool behavior. |
| R&D B results table | Per-variant full proposal unsupported claims, calibrated judge, official fixed-set replies/hires, proposal cost/latency and outcome-aware ablations remain incomplete. Retrieval metrics alone do not establish these. |
| Deployment | Verify actual Docker startup and Postgres/Redis recovery, deploy a public app with a reviewer persona, and provide hosted tracing. Compose syntax alone is insufficient. |
| Published artifacts | GitHub hosts the article, demo, MCP instructions and JSON traces. A personal-blog/LinkedIn/Medium article and hosted Phoenix views are not established by these links. |
| Hidden test | Only instructor-provided hidden execution can supply results. Never tune on or fabricate them. |
| Deadline/viva | Original deadline was November 12, 2026. Subsequent work is not an on-time submission; TA acceptance and the student's ability to explain the implementation remain necessary. |

Local validation: 29 Python tests, six browser flows, frontend production build, formatting and lint passed. The 30-job decision/claim smoke passed. Remote outcomes are verified directly on the final GitHub commit rather than inferred from local tests. Run links are recorded in `evals/results/ci_audit.json` when available.
