# AlphaTrace

Phase 2 corpus tooling and the public-source pilot are documented in [docs/phase-02.md](docs/phase-02.md). The pilot is partial and does not establish historical revision availability or validate research signals.

AlphaTrace Phase 1 is a read-only blockchain evidence lab. All included Ethereum-chain fixtures are fictional. Addresses, transactions, blocks and amounts are synthetic test values. Every wallet, transfer and evidence response identifies fixture data with `is_fixture: true`.

## Start the local lab

Use Docker with Compose v2 on Linux amd64 or Apple Silicon arm64. From the repository root, create local configuration once.

```sh
cp .env.example .env
printf 'POSTGRES_PASSWORD=%s\n' "$(openssl rand -hex 24)" > .env
docker compose up --build --wait --wait-timeout 120
docker compose exec -T api python -m alphatrace.cli ingest-fixtures
docker compose exec -T api python -m alphatrace.cli ingest-fixtures
```

The first ingestion on an empty database inserts three transfers. The second reports three duplicates. Compose automatically applies Alembic migrations. Set `API_PORT` in `.env` to override port 8000. The password must use URL-safe characters and remain consistent for the lifetime of the PostgreSQL volume.

```sh
curl --fail http://127.0.0.1:8000/health/ready
curl --fail 'http://127.0.0.1:8000/v1/wallets?chain_id=1&limit=2'
curl --fail 'http://127.0.0.1:8000/v1/wallets/1/0xa1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1a1/events?limit=2'
```

These data queries return synthetic results. Fetch `/v1/evidence/{id}` using an `evidence_id` from a transfer to retrieve the exact UTF-8 source record and its SHA-256 digest. FastAPI serves interactive API docs at `http://127.0.0.1:8000/docs`. Lists accept limit 1–100 and offset 0–100,000. Use `next_offset` to follow the stable order. Amounts are integer atomic units serialized as decimal strings. Times use UTC offsets.

## Evidence flow and security

The CLI reads a deterministic JSON Lines fixture through the provider protocol. Ingestion validates each record, hashes the original bytes, and commits the batch atomically. PostgreSQL stores evidence bytes, raw event identities, normalized transfers and the observation schema in separate tables. Chain ID and canonical address identify wallets and assets. A chain-scoped transaction lock serializes fixture writers. Replays of the same source and content are idempotent. Conflicting payloads for the same chain, transaction and log index reject the batch. Transfers retain their original classification as transfers, with no inference about purchases, sellers or market activity. The observation table is reserved for evidence-linked statements.

The API uses read-only transactions. Compose publishes only the API on loopback and leaves PostgreSQL on the internal Compose network. The API image runs as a non-root user. Runtime configuration supplies credentials and the database client applies connection and statement timeouts. Liveness reports whether the HTTP process can respond. Readiness requires the expected schema revision and returns HTTP 503 during a database outage. Readiness gate defaults remain false. This lab uses a shared database owner credential for migrations, fixture ingestion and local API sessions. It is intended for a trusted local environment.

## Verify and tear down

With Python 3.12 and a disposable local PostgreSQL database, set `DATABASE_URL` and `ALPHATRACE_TEST_DATABASE_URL` to that database using a `postgresql+psycopg://` URL. The integration suite writes synthetic fixtures into this database.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
ruff check .
ruff format --check .
alembic upgrade head
alembic check
pytest -q -ra
```

Without a test database, `pytest -q -m 'not integration'` runs the standalone offline tests. The Compose smoke test starts the lab, ingests twice, verifies the HTTP API, stops PostgreSQL, checks readiness failure, and verifies recovery. Run it against a disposable Compose project.

```sh
bash scripts/compose-smoke.sh
docker compose down
```

To also delete the local database and its fixtures, use `docker compose down --volumes`. GitHub Actions runs lint, PostgreSQL integration tests and native amd64/arm64 Compose smoke jobs. A successful push to `main` packages the verified images as downloadable workflow artifacts for delivery. See [the build log](docs/build-log.md) for executed checks and open verification items.
