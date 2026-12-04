import hashlib
import json
from datetime import UTC, datetime

import pytest

from alphatrace.corpus import CorpusRecord, build_manifest

START = datetime(2026, 9, 4, tzinfo=UTC)
END = datetime(2026, 12, 5, tzinfo=UTC)


@pytest.fixture
def corpus(tmp_path):
    payload = b"Fictional research post; not real market evidence.\n"
    (tmp_path / "post.txt").write_bytes(payload)
    record = {
        "record_id": "synthetic-1",
        "title": "Synthetic corpus test",
        "source_url": "https://example.invalid/post",
        "provider": "synthetic",
        "local_path": "post.txt",
        "content_hash": hashlib.sha256(payload).hexdigest(),
        "published_at": "2026-10-01T00:00:00Z",
        "observed_at": "2026-12-04T00:00:00Z",
        "available_at": "2026-12-04T00:00:00Z",
        "is_fixture": True,
        "capture_format": "synthetic",
        "access_basis": "Locally authored synthetic test fixture",
        "resolution": "unknown",
        "token": None,
    }
    return tmp_path, record


def build(root, record):
    index = root / "index.jsonl"
    index.write_text(json.dumps(record) + "\n")
    return build_manifest(index, root, START, END)


def test_manifest_replays_exact_bytes_and_reports_unknowns(corpus):
    root, record = corpus
    result = build(root, record)
    assert result == build(root, record)
    assert result["records"][0]["source_verified"]
    assert result["missing_data"] == [
        {"record_id": "synthetic-1", "reasons": ["token_unknown"]}
    ]
    assert result["fixture_count"] == 1
    assert result["coverage_validated"] is False


def test_missing_source_is_reported_and_tampering_fails(corpus):
    root, record = corpus
    (root / "post.txt").unlink()
    assert "source_missing" in build(root, record)["missing_data"][0]["reasons"]
    (root / "post.txt").write_bytes(b"edited")
    with pytest.raises(ValueError, match="hash mismatch"):
        build(root, record)


@pytest.mark.parametrize("path", ["../outside", "/tmp/outside"])
def test_source_path_must_stay_inside_root(corpus, path):
    root, record = corpus
    record["local_path"] = path
    with pytest.raises(ValueError, match="escapes root"):
        build(root, record)


def test_symlink_escape_rejected(corpus, tmp_path):
    root, record = corpus
    (root / "link").symlink_to(root.parent)
    record["local_path"] = "link/outside"
    with pytest.raises(ValueError, match="escapes root"):
        build(root, record)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("published_at", "2026-09-03T00:00:00Z"),
        ("published_at", "2026-12-05T00:00:00Z"),
        ("observed_at", "2026-12-04T00:00:00"),
        ("available_at", "2026-09-01T00:00:00Z"),
        ("resolution", "resolved"),
        ("is_fixture", False),
        ("source_url", "https://"),
        ("source_url", "https://secret@example.invalid/post"),
    ],
)
def test_invalid_provenance_rejected(corpus, field, value):
    root, record = corpus
    record[field] = value
    with pytest.raises(ValueError):
        build(root, record)


def test_token_requires_chain_address_and_supporting_evidence(corpus):
    _, record = corpus
    record.update(
        resolution="resolved",
        token={"chain_id": 1, "contract_address": "0x" + "AB" * 20},
        resolution_evidence_url="https://example.invalid/identity",
        resolution_evidence_path="identity.txt",
        resolution_evidence_hash="a" * 64,
        resolution_available_at="2026-12-05T00:00:00Z",
    )
    assert (
        CorpusRecord.model_validate(record).token.contract_address == "0x" + "ab" * 20
    )
    record["resolution"] = "ambiguous"
    with pytest.raises(ValueError, match="unassigned"):
        CorpusRecord.model_validate(record)


def test_duplicate_id_and_empty_index_rejected(corpus):
    root, record = corpus
    index = root / "index.jsonl"
    index.write_text((json.dumps(record) + "\n") * 2)
    with pytest.raises(ValueError, match="Duplicate"):
        build_manifest(index, root, START, END)
    index.write_text("")
    with pytest.raises(ValueError, match="empty"):
        build_manifest(index, root, START, END)


def test_real_capture_never_claims_historical_revision(corpus):
    root, record = corpus
    record.update(is_fixture=False, capture_format="retrieved_html", published_at=None)
    reasons = build(root, record)["missing_data"][0]["reasons"]
    assert "historical_revision_unverified" in reasons
    assert "published_at_unknown" in reasons


def test_source_size_limit_is_enforced(corpus, monkeypatch):
    root, record = corpus
    monkeypatch.setattr("alphatrace.corpus.MAX_SOURCE_BYTES", 4)
    with pytest.raises(ValueError, match="size limit"):
        build(root, record)


def test_window_requires_offsets_and_positive_duration(corpus):
    root, record = corpus
    build(root, record)
    for start, end in [(START.replace(tzinfo=None), END), (END, START)]:
        with pytest.raises(ValueError, match="Window"):
            build_manifest(root / "index.jsonl", root, start, end)


def test_index_size_limit_is_enforced(corpus, monkeypatch):
    root, record = corpus
    monkeypatch.setattr("alphatrace.corpus.MAX_INDEX_BYTES", 4)
    with pytest.raises(ValueError, match="size limit"):
        build(root, record)


def resolve(record, payload):
    record.update(
        resolution="resolved",
        token={"chain_id": 1, "contract_address": "0x" + "ab" * 20},
        resolution_evidence_url="https://example.invalid/identity",
        resolution_evidence_path="identity.txt",
        resolution_evidence_hash=hashlib.sha256(payload).hexdigest(),
        resolution_available_at="2026-12-05T07:00:00+07:00",
    )


def test_resolution_replay_checks_hash_and_conservative_availability(corpus):
    root, record = corpus
    payload = b"Synthetic identity reference: chain 1, contract 0x" + b"ab" * 20
    resolve(record, payload)
    (root / "identity.txt").write_bytes(payload)
    result = build(root, record)
    assert result["unresolved_token_count"] == 0
    item = result["records"][0]
    assert item["resolution_evidence_verified"] is True
    assert item["effective_available_at"] == "2026-12-05T00:00:00+00:00"
    (root / "identity.txt").write_bytes(b"changed evidence")
    with pytest.raises(ValueError, match="hash mismatch"):
        build(root, record)


def test_missing_identity_capture_never_counts_as_verified_resolution(corpus):
    root, record = corpus
    resolve(record, b"missing synthetic evidence")
    result = build(root, record)
    assert result["unresolved_token_count"] == 1
    assert result["records"][0]["resolution_evidence_verified"] is False
    assert "resolution_evidence_missing" in result["missing_data"][0]["reasons"]


@pytest.mark.parametrize(
    "field",
    ["resolution_evidence_path", "resolution_evidence_hash", "resolution_available_at"],
)
def test_url_only_or_partial_resolution_is_rejected(corpus, field):
    _, record = corpus
    resolve(record, b"synthetic identity")
    record.pop(field)
    with pytest.raises(ValueError, match="captured, timestamped"):
        CorpusRecord.model_validate(record)


def test_resolution_evidence_path_cannot_escape_corpus(corpus):
    root, record = corpus
    resolve(record, b"synthetic identity")
    record["resolution_evidence_path"] = "../identity.txt"
    with pytest.raises(ValueError, match="escapes root"):
        build(root, record)
