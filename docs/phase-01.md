# Phase 1 — Foundation and Evidence Pipeline

## Scope
Implement a modular, Docker Compose-based read-only backend. No real trading, LLM dependency, external paid API, live data claim or strategy validation. Start with one synthetic EVM fixture source (Ethereum chain ID 1 with explicitly fictional addresses/transactions). Keep the provider interface extensible. Do not integrate other repos yet.

## Deliverables
- Python package `alphatrace` with modules `api`, `domain`, `providers`, `storage`, `services` and `cli`; tests and deterministic fixtures.
- Compose services `api` and `db` with health checks, explicit local configuration, persistent volume and migrations; optional one-shot ingestion command.
- PostgreSQL tables/models for chain, asset, wallet, evidence, raw event, normalized transfer and research observation. Include source URI or fixture reference, content hash, chain ID, block number/hash, transaction hash/log index when applicable, event_time, observed_at, available_at, schema version and fixture flag. Persist raw and derived separately. Use NUMERIC for quantities, unique chain/tx/log identity, explicit UTC. Preserve provenance for normalized events. Do not infer swap from a transfer alone.
- Provider protocol, deterministic fixture adapter, idempotent ingestion and read-only API: `/health/live`, `/health/ready`, `/v1/wallets`, `/v1/wallets/{chain_id}/{address}/events`, `/v1/evidence/{id}`. Pagination and input validation. Liveness separate from database readiness.
- README with setup, data limitations, architecture, security model, test and teardown commands; `.env.example`, `.gitignore`, dependency lock or pinned versions, CI for lint, tests and integration smoke; docs/build-log.md.
- Use no external calls in default test suite; clearly mark all sample responses as synthetic. Never represent fixtures as real market events.

## Acceptance criteria
1. Clean checkout can start with documented Docker Compose commands, on supported amd64/arm64 environments (report what was actually tested).
2. Database readiness, migrations and health checks work. Database outage makes readiness fail safely.
3. Fixture ingestion succeeds twice without duplicate events; malformed or unsupported input fails visibly, no silent loss.
4. API returns evidence-linked fixture events with correct chain, amount, timestamps and pagination; invalid address/chain and missing records handled appropriately.
5. Unit/integration tests cover identity, Decimal precision, provenance, idempotency, invalid input and fixture labeling. Ruff passes; record exact test counts and commands. Do not fabricate results if Docker unavailable.
6. No credentials in git, no exchange order APIs, no external model calls, no live trading. API defaults to localhost exposure; db not exposed publicly.
7. Deliver a single PR with scope, architecture decisions, changed files, test evidence, limitations and next phase proposal. Do not merge or begin Phase 2.
