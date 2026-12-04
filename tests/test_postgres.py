import hashlib
import json
import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from alphatrace.api import READINESS_GATES, app
from alphatrace.domain import MAX_UINT256
from alphatrace.providers import FixtureProvider, SourceRecord
from alphatrace.services import ingest
from alphatrace.storage import Evidence, NormalizedTransfer, RawEvent, make_engine

pytestmark = pytest.mark.integration
SENDER = "0x" + "a1" * 20
EVENTS = f"/v1/wallets/1/{SENDER}/events"


@pytest.fixture(scope="module")
def engine():
    if not os.getenv("ALPHATRACE_TEST_DATABASE_URL"):
        pytest.skip("Set ALPHATRACE_TEST_DATABASE_URL to a migrated test database")
    engine = make_engine(os.environ["ALPHATRACE_TEST_DATABASE_URL"])
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def client(engine, monkeypatch):
    ingest(engine, FixtureProvider(), 1)
    monkeypatch.setenv("DATABASE_URL", os.environ["ALPHATRACE_TEST_DATABASE_URL"])
    with TestClient(app) as client:
        yield client


def counts(engine):
    with Session(engine) as session:
        return tuple(
            session.scalar(select(func.count()).select_from(model))
            for model in (Evidence, RawEvent, NormalizedTransfer)
        )


def test_ingest_twice(engine):
    first = ingest(engine, FixtureProvider(), 1)
    before = counts(engine)
    second = ingest(engine, FixtureProvider(), 1)
    assert first.inserted + first.duplicates == 3
    assert (second.inserted, second.duplicates) == (0, 3)
    assert counts(engine) == before


def test_invalid_batch_rolls_back(engine):
    class BrokenProvider(FixtureProvider):
        def records(self, chain_id):
            known = next(iter(super().records(chain_id)))
            payload = json.loads(known.payload)
            payload["tx_hash"] = "0x" + "f9" * 32
            yield SourceRecord("fixture://test/rollback", json.dumps(payload).encode())
            yield SourceRecord("fixture://test/invalid", b"{}")

    before = counts(engine)
    with pytest.raises(ValueError, match="fixture://test/invalid"):
        ingest(engine, BrokenProvider(), 1)
    assert counts(engine) == before


def test_conflicting_evidence_is_rejected(engine):
    class ConflictingProvider(FixtureProvider):
        def records(self, chain_id):
            known = next(iter(super().records(chain_id)))
            yield SourceRecord(known.reference, known.payload + b" ")

    ingest(engine, FixtureProvider(), 1)
    before = counts(engine)
    with pytest.raises(ValueError, match="Conflicting evidence"):
        ingest(engine, ConflictingProvider(), 1)
    assert counts(engine) == before


def test_api_joins_provenance_and_preserves_uint256(client):
    response = client.get(EVENTS, params={"limit": 2})
    assert response.status_code == 200
    assert response.json()["next_offset"] == 2
    assert len(response.json()["items"]) == 2

    page = client.get(EVENTS, params={"limit": 2, "offset": 2}).json()
    assert page["next_offset"] is None
    (event,) = page["items"]
    assert event["chain_id"] == 1
    assert event["amount_atomic"] == str(MAX_UINT256)
    assert event["kind"] == "transfer"
    assert event["contract_address"] == "0x" + "f1" * 20
    assert event["event_time"] == "2025-01-01T00:00:01+00:00"
    assert event["observed_at"] == "2025-01-01T00:01:01+00:00"
    assert event["available_at"] == "2025-01-01T00:02:01+00:00"
    evidence = client.get(f"/v1/evidence/{event['evidence_id']}").json()
    assert evidence["is_fixture"] is event["is_fixture"] is True
    assert evidence["source_uri"].startswith("fixture://")
    assert (
        hashlib.sha256(evidence["raw_payload"].encode()).hexdigest()
        == event["content_hash"]
    )
    source = json.loads(evidence["raw_payload"])
    assert source["tx_hash"] == event["tx_hash"]
    assert source["block_hash"] == event["block_hash"]


def test_health_and_wallet_listing(client):
    assert client.get("/health/live").json() == {"status": "alive"}
    assert client.get("/health/ready").json() == {"status": "ready", **READINESS_GATES}
    page = client.get("/v1/wallets?chain_id=1&limit=1").json()
    assert page["next_offset"] == 1
    assert page["items"] == [{"chain_id": 1, "address": SENDER, "is_fixture": True}]
    assert client.get(EVENTS.replace("a1", "A1")).status_code == 200


@pytest.mark.parametrize(
    ("path", "status"),
    [
        ("/v1/wallets?chain_id=0", 422),
        ("/v1/wallets?chain_id=56", 404),
        ("/v1/wallets?limit=101", 422),
        ("/v1/wallets?offset=-1", 422),
        ("/v1/wallets/1/bad/events", 422),
        (f"/v1/wallets/0/{SENDER}/events", 422),
        (f"/v1/wallets/56/{SENDER}/events", 404),
        ("/v1/evidence/0", 422),
        ("/v1/evidence/9223372036854775807", 404),
    ],
)
def test_invalid_or_missing_resource(client, path, status):
    assert client.get(path).status_code == status


def test_liveness_survives_unreachable_database(monkeypatch):
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql+psycopg://unused@127.0.0.1:1/alphatrace"
    )
    with TestClient(app) as client:
        assert client.get("/health/live").status_code == 200
        response = client.get("/health/ready")
        assert response.status_code == 503
        assert response.json() == {"status": "unready", **READINESS_GATES}
        assert client.get("/v1/wallets").status_code == 503
