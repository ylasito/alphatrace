import json
from datetime import UTC

import pytest
from pydantic import ValidationError

from alphatrace.domain import MAX_UINT256, TransferRecord, canonical_address
from alphatrace.providers import FixtureProvider


def test_address_identity():
    assert canonical_address("0x" + "AB" * 20) == "0x" + "ab" * 20


@pytest.mark.parametrize("value", ["ETH", "0x1234", "0x" + "gg" * 20])
def test_invalid_address(value):
    with pytest.raises(ValueError):
        canonical_address(value)


def test_fixture_is_deterministic_and_labeled():
    provider = FixtureProvider()
    records = list(provider.records(1))
    assert records == list(provider.records(1))
    assert provider.is_fixture
    assert len(records) == 3
    assert all(record.reference.startswith("fixture://") for record in records)
    transfer = TransferRecord.model_validate_json(records[0].payload)
    assert int(transfer.amount_atomic) == MAX_UINT256
    assert transfer.event_time.tzinfo == UTC
    assert transfer.event_time < transfer.observed_at < transfer.available_at
    assert transfer.kind == "transfer"


def test_unsupported_fixture_chain():
    with pytest.raises(ValueError, match="only chain ID 1"):
        list(FixtureProvider().records(56))


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("amount_atomic", str(MAX_UINT256 + 1)),
        ("amount_atomic", "1.5"),
        ("amount_atomic", 123),
        ("amount_atomic", "01"),
        ("kind", "swap"),
        ("schema_version", 2),
        ("log_index", -1),
        ("chain_id", True),
        ("event_time", "2025-01-01T00:00:01"),
        ("available_at", "2024-01-01T00:00:00Z"),
    ],
)
def test_invalid_event(field, value):
    data = json.loads(next(iter(FixtureProvider().records(1))).payload)
    data[field] = value
    with pytest.raises(ValidationError):
        TransferRecord.model_validate(data)


def test_offset_timestamp_is_normalized():
    data = json.loads(next(iter(FixtureProvider().records(1))).payload)
    data["event_time"] = "2025-01-01T07:00:01+07:00"
    assert (
        TransferRecord.model_validate(data).event_time.isoformat()
        == "2025-01-01T00:00:01+00:00"
    )
