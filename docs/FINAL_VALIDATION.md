# Final validation â€” November 16, 2026

November 27 follow-up: 42 Python tests, six browser flows, production build, formatting, lint, compile checks and the 30-job decision/claim gate passed. Compose configuration parsed successfully; the Docker daemon remains unavailable. See [the assignment audit](ASSIGNMENT_AUDIT.md) and `evals/results/assignment_audit_validation.json`. The original November 16 evidence below is retained as historical context.

Executed against the November 16 source:

| Check | Result |
|---|---|
| Python unit, integration and contract suite | 28 passed; two dependency deprecation warnings |
| Playwright with system Chrome | 6 passed; deterministic model doubles |
| TypeScript and Vite production build | Passed |
| Ruff source checks | Passed |
| uv dependency lock consistency | Passed; 164 resolved packages |
| Root Docker Compose configuration | Passed syntax validation; Docker daemon unavailable |
| Container image tag existence | Verified separately; not a container startup test |

Machine-readable evidence: `evals/results/python-tests.xml`, `delivery.json`, `container_tags.json`. The local browser HTML report remains under ignored `apps/web/playwright-report/`.

The final open-model product check reached approval on all 27 eligible jobs among 30 fixed synthetic development jobs (three skipped). No sends occurred in that check. Its routed model profile differs from the uniform-model orchestration experiment.

The additional local client experiment compared 30 generic with 30 evidence-grounded proposals at identical job prices. Reply-or-later rates were 46.7% and 76.7%; hire rates were 43.3% and 40.0%. Generic evaluation errors were 6.7%, grounded errors 0%. The evidence does not establish improved hiring. The synthetic model judge is not human calibrated and sometimes attributes supplied portfolio experience to a generic proposal. This is an exploratory local simulator result, not official GigSim or real Upwork performance.

Own-portfolio mode excludes the fictional corpus and disables the fictional agency. Dispatch tests cover evidence removal, replay after a crash following marketplace commit, and atomic/idempotent spending. Live feed and draft-only Upwork behavior have mock contract coverage, not real account verification.

The MP4 documents an earlier local build using real proposal models and explicitly labelled fixture client replies. Current production local mode uses queued LLM clients. Neither constitutes official GigSim evaluation.

Remaining externally dependent requirements are listed in [STATUS](STATUS.md). Official test assets, human ratings and account/service publication must not be fabricated.

Further November 27 evidence: production_smoke.json records actual Docker/Postgres/Redis/Arq execution in GitHub Actions. The official Render Blueprint schema validates. Native MCP and proposal-stage studies are complete. The offline human-review UI was browser-tested without entering ratings; human CSVs and actual Groq-account inference remain pending.
