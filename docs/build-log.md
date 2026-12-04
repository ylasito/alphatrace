# Phase 1 build log

## 4 December 2026

Implemented the Python 3.12 foundation, PostgreSQL schema and migration, deterministic synthetic Ethereum fixtures, transactional ingestion CLI, read-only FastAPI endpoints, Compose lab, automated checks and verified-image packaging workflow. The repository originally contained the four specification documents. The implementation followed the order of schema and fixture ingestion, API, then infrastructure and validation.

Raw fixture bytes are preserved exactly as JSON Lines records, excluding the line delimiter. The evidence digest covers those preserved bytes. The normalized amount uses `NUMERIC(78, 0)`, with strict uint256 validation before ingestion and a string representation in API responses. Replays compare the evidence hash, provider and fixture URI for each chain/transaction/log identity. The entire ingestion rolls back on conflicting or invalid records. Readiness checks the Alembic revision. Health endpoints and evidence endpoints follow the behavior documented in the README.

### Local checks

Ran on Linux x86_64 with Python 3.12.16 and PostgreSQL 16.2, using a disposable database bound to loopback. PostgreSQL was started directly for these checks.

| Command or check | Observed result |
| --- | --- |
| `ruff check .` | Passed |
| `ruff format --check .` | 11 files checked |
| `alembic upgrade head` then `alembic check` | Upgrade succeeded and model/schema comparison found no new operations |
| `alembic downgrade base` then `alembic upgrade head` | Both succeeded on the disposable database |
| `python -m alphatrace.cli ingest-fixtures` twice | First run inserted 3 records. Second inserted 0 and reported 3 duplicates |
| `pytest -q -ra` | 32 passed, 1 Starlette/AnyIO deprecation warning |
| `pytest -q -m 'not integration'` | 17 passed, 15 deselected, same warning |
| `bash -n scripts/compose-smoke.sh` | Passed |
| `uvicorn alphatrace.api:app --host 127.0.0.1 --port 58000 --no-access-log` with `curl` and `pg_ctl` | Ready and wallet endpoints responded over HTTP. After stopping PostgreSQL, liveness returned 200 and readiness returned 503. Readiness returned 200 after restart |

The Compose smoke command requires Docker and was unavailable in this shell. GitHub Actions defines native Linux amd64 and arm64 smoke jobs. Apple Silicon host startup still needs independent verification. The workflow packages architecture-specific images after successful validation on the default branch. No remote deployment target is configured.

### Open risks and gates

Fixtures are fictional, the address list is tiny, and the API is configured as a trusted localhost lab. The shared database owner credential is suitable for the lab with read-only API transactions. Production authorization, credential separation, reorg handling, provider quotas and observations populated from public sources require later design and validation. The four project gates remain `OPERATIONAL_READY=false`, `DATA_VALIDATED=false`, `STRATEGY_VALIDATED=false` and `LIVE_TRADING_READY=false`.

Review the Phase 1 diff and the hosted checks, then verify the documented setup on Apple Silicon. Human approval is required before planning implementation of the Phase 2 historical public research corpus and reproducible provenance manifest.
