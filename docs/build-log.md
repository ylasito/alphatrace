# Build log

## Phase 2 evidence validation — 5 December 2026

Continued on the existing Phase 2 branch/PR #2. Closed the URL-only token resolution gap: a resolved identity now requires a locally captured reference, SHA-256 and resolution availability timestamp. Manifest schema version 2 verifies identity snapshot integrity, reports missing captures, and emits conservative `effective_available_at` values. This does not verify the semantic correctness of a mapping. The four real pilot records remain unknown and historical revisions remain unverified; source coverage is unchanged. The original 4 September–4 December publication window is preserved rather than silently rolled forward. All four readiness gates remain false; no merge or Phase 3 work was performed.

| Command or check | Observed result |
| --- | --- |
| `.venv/bin/ruff check .` | Passed |
| `.venv/bin/ruff format --check .` | Passed, 13 files |
| `.venv/bin/pytest -q -ra -m 'not integration'` | 42 passed, 15 deselected, one upstream Starlette/AnyIO deprecation warning |
| Corpus CLI with the documented index/root/window; repeat to `/tmp/alphatrace-phase2-resolution-replay.json` and compare using `cmp` | Both successful; identical schema-v2 manifest, four source hashes verified |

Additional offline tests exercise missing/tampered identity captures, required evidence metadata, path traversal and resolution timestamps later than source availability. Database integration and Compose smoke were not rerun locally; existing PR CI covers them. No new external-source retrieval was required for this change.

## Phase 2 initial increment — 4 December 2026

With explicit human authorization, merged Phase 1 PR #1 at `da5cc47a5296ebf3818863b9eaaf421f9b8a2fca` and started `codex/phase-02-corpus`. The post-merge Phase 1 workflow [47375833669](https://github.com/ylasito/alphatrace/actions/runs/47375833669) completed successfully. Earlier Mac validation used OrbStack on Apple Silicon: Compose smoke passed after supplying an explicit unused Docker subnet and normalizing the local checkout permission of `alphatrace/__init__.py` to Git mode 644. Its disposable containers, network and database volume were removed.

Added an offline corpus validator and deterministic manifest/missing-data report. Captured a selected four-page public-source pilot from Aave and Uniswap governance for the requested 4 September–4 December 2026 publication window. Discovery and HTML retrieval used Firecrawl; forum robots.txt files were checked. A direct `curl --fail --silent --show-error --max-time 30 https://governance.aave.com/robots.txt` failed certificate hostname validation on the Mac; TLS verification was not disabled. Full retrieved HTML is retained locally under ignored `raw/` directories; index metadata and manifest are reviewable in Git. See `docs/phase-02.md` for URLs, publication timestamps, access limitations and replay commands.

All token mappings remain unknown, historical revisions are unverified, and date/source coverage is partial. These are explicit missing-data conditions rather than silent defaults. The four readiness gates remain false. No Phase 3 work was started.

Validation on Mac arm64 with Python 3.12:

| Command or check | Observed result |
| --- | --- |
| `.venv/bin/ruff check .` | Passed |
| `.venv/bin/ruff format --check .` | Passed; 13 files already formatted |
| `.venv/bin/pytest -q -ra -m 'not integration'` | 36 passed, 15 deselected; one upstream Starlette/AnyIO deprecation warning |
| `.venv/bin/python -m alphatrace.corpus ... --start 2026-09-04T00:00:00+07:00 --end 2026-12-05T00:00:00+07:00` (full arguments in `docs/phase-02.md`) | Four source hashes verified, zero fixtures, four unknown token mappings; every historical revision unverified |
| Repeated manifest command to `/tmp/alphatrace-phase2-manifest-replay.json`, then `cmp` against the committed manifest | Identical output, exit 0 |

Database integration, migrations and Compose smoke were not rerun locally for this increment, which adds no database/API runtime changes. PR CI runs the full suite and existing Compose checks. Dependency installation initially failed due to sandbox DNS restrictions; the approved retry succeeded.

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
