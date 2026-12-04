"""Offline provenance manifests for explicitly supplied historical sources."""

import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from alphatrace.domain import MAX_CHAIN_ID, canonical_address

MAX_INDEX_BYTES = 8 * 1024 * 1024
MAX_SOURCE_BYTES = 2 * 1024 * 1024


class TokenIdentity(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    chain_id: int = Field(strict=True, ge=1, le=MAX_CHAIN_ID)
    contract_address: str

    _canonicalize = field_validator("contract_address")(canonical_address)


class CorpusRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    record_id: str = Field(min_length=1, max_length=200)
    source_url: str = Field(pattern=r"^https://", max_length=2048)
    provider: str = Field(min_length=1, max_length=80)
    title: str = Field(min_length=1, max_length=1000)
    local_path: str = Field(min_length=1, max_length=512)
    content_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    published_at: datetime | None
    observed_at: datetime
    available_at: datetime
    is_fixture: bool = Field(strict=True)
    access_basis: str = Field(min_length=1, max_length=1000)
    capture_format: Literal["retrieved_html", "synthetic"]
    resolution: Literal["resolved", "unknown", "ambiguous"]
    token: TokenIdentity | None
    resolution_evidence_url: str | None = Field(
        default=None, pattern=r"^https://", max_length=2048
    )
    resolution_evidence_path: str | None = Field(
        default=None, min_length=1, max_length=512
    )
    resolution_evidence_hash: str | None = Field(
        default=None, pattern=r"^[0-9a-f]{64}$"
    )
    resolution_available_at: datetime | None = None

    @field_validator("source_url", "resolution_evidence_url")
    @classmethod
    def public_url(cls, value):
        if value is None:
            return None
        parsed = urlsplit(value)
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or any(character.isspace() for character in value)
        ):
            raise ValueError("Expected an HTTPS source URL without credentials")
        return value

    @field_validator(
        "published_at", "observed_at", "available_at", "resolution_available_at"
    )
    @classmethod
    def utc(cls, value):
        if value is None:
            return None
        if value.utcoffset() is None:
            raise ValueError("Timestamp requires a UTC offset")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def consistent(self):
        if self.observed_at > self.available_at:
            raise ValueError("observed_at must not exceed available_at")
        if self.published_at is not None and self.published_at > self.observed_at:
            raise ValueError("published_at must not exceed observed_at")
        if self.is_fixture != (self.capture_format == "synthetic"):
            raise ValueError("Synthetic captures must be labeled as fixtures")
        resolution_fields = (
            self.token,
            self.resolution_evidence_url,
            self.resolution_evidence_path,
            self.resolution_evidence_hash,
            self.resolution_available_at,
        )
        if self.resolution == "resolved":
            if any(value is None for value in resolution_fields):
                raise ValueError(
                    "Resolved tokens require captured, timestamped evidence"
                )
        elif any(value is not None for value in resolution_fields):
            raise ValueError("Unresolved tokens must remain unassigned")
        return self


def bounded_read(path: Path, limit: int) -> bytes:
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Input exceeds size limit")
    return data


def verify_snapshot(root: Path, relative_path: str, expected_hash: str) -> bool:
    relative = Path(relative_path)
    path = (root / relative).resolve()
    if relative.is_absolute() or not path.is_relative_to(root):
        raise ValueError("Source path escapes root")
    if not path.exists():
        return False
    digest = hashlib.sha256(bounded_read(path, MAX_SOURCE_BYTES)).hexdigest()
    if digest != expected_hash:
        raise ValueError("Source hash mismatch")
    return True


def build_manifest(
    index: Path, source_root: Path, start: datetime, end: datetime
) -> dict:
    """Verify exact source bytes; never fetch URLs or infer token identity."""
    root = source_root.resolve(strict=True)
    if start.utcoffset() is None or end.utcoffset() is None or start >= end:
        raise ValueError("Window must have UTC offsets and start < end")
    raw_index = bounded_read(index, MAX_INDEX_BYTES)
    records = []
    missing = []
    identities = set()
    for line_number, line in enumerate(raw_index.splitlines(), 1):
        if not line.strip():
            raise ValueError(f"Blank index record at line {line_number}")
        record = CorpusRecord.model_validate_json(line)
        if record.published_at is not None and not start <= record.published_at < end:
            raise ValueError(
                f"Publication outside requested window at line {line_number}"
            )
        if record.record_id in identities:
            raise ValueError(f"Duplicate record ID at line {line_number}")
        identities.add(record.record_id)
        item = record.model_dump(mode="json")
        reasons = []
        if not verify_snapshot(root, record.local_path, record.content_hash):
            reasons.append("source_missing")
        if record.published_at is None:
            reasons.append("published_at_unknown")
        if record.resolution != "resolved":
            reasons.append(f"token_{record.resolution}")
        elif not verify_snapshot(
            root, record.resolution_evidence_path, record.resolution_evidence_hash
        ):
            reasons.append("resolution_evidence_missing")
        if not record.is_fixture:
            reasons.append("historical_revision_unverified")
        item["source_verified"] = "source_missing" not in reasons
        item["resolution_evidence_verified"] = (
            record.resolution == "resolved"
            and "resolution_evidence_missing" not in reasons
        )
        item["effective_available_at"] = max(
            record.available_at,
            record.resolution_available_at or record.available_at,
        ).isoformat()
        records.append(item)
        if reasons:
            missing.append({"record_id": record.record_id, "reasons": reasons})
    if not records:
        raise ValueError("Corpus index is empty")
    return {
        "schema_version": 2,
        "window_start": start.astimezone(UTC).isoformat(),
        "window_end_exclusive": end.astimezone(UTC).isoformat(),
        "index_sha256": hashlib.sha256(raw_index).hexdigest(),
        "records": sorted(records, key=lambda item: item["record_id"]),
        "missing_data": sorted(missing, key=lambda item: item["record_id"]),
        "record_count": len(records),
        "verified_source_count": sum(record["source_verified"] for record in records),
        "unresolved_token_count": sum(
            not record["resolution_evidence_verified"] for record in records
        ),
        "fixture_count": sum(record["is_fixture"] for record in records),
        "coverage_validated": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("index", type=Path)
    parser.add_argument("source_root", type=Path)
    parser.add_argument("--start", type=datetime.fromisoformat, required=True)
    parser.add_argument("--end", type=datetime.fromisoformat, required=True)
    args = parser.parse_args()
    try:
        manifest = build_manifest(args.index, args.source_root, args.start, args.end)
    except (ValueError, OSError):
        parser.exit(
            1, "Corpus validation failed; check index, source files and hashes.\n"
        )
    print(json.dumps(manifest, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
