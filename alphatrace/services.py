from dataclasses import dataclass
from decimal import Decimal
from hashlib import sha256

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from alphatrace.domain import TransferRecord
from alphatrace.providers import BlockchainProvider
from alphatrace.storage import (
    Asset,
    Chain,
    Evidence,
    NormalizedTransfer,
    RawEvent,
    Wallet,
)


@dataclass
class IngestionResult:
    inserted: int = 0
    duplicates: int = 0


def ingest(engine, provider: BlockchainProvider, chain_id: int) -> IngestionResult:
    if chain_id != 1 or not provider.is_fixture:
        raise ValueError("Phase 1 accepts only synthetic Ethereum fixtures")

    result = IngestionResult()
    with Session(engine) as session, session.begin():
        # Serialize writers for this chain before checking immutable event identities.
        session.execute(
            text("SELECT pg_advisory_xact_lock(:chain_id)"), {"chain_id": chain_id}
        )
        session.execute(
            insert(Chain).values(id=chain_id, name="Ethereum").on_conflict_do_nothing()
        )
        for record in provider.records(chain_id):
            try:
                event = TransferRecord.model_validate_json(record.payload)
            except ValueError:
                raise ValueError(f"Invalid transfer at {record.reference}") from None
            if event.chain_id != chain_id:
                raise ValueError(f"Unexpected chain ID at {record.reference}")

            digest = sha256(record.payload).hexdigest()
            existing = session.scalar(
                select(Evidence)
                .join(RawEvent)
                .where(
                    RawEvent.chain_id == chain_id,
                    RawEvent.tx_hash == event.tx_hash,
                    RawEvent.log_index == event.log_index,
                )
            )
            if existing is not None:
                if (existing.content_hash, existing.provider, existing.source_uri) != (
                    digest,
                    provider.name,
                    record.reference,
                ):
                    raise ValueError(f"Conflicting evidence at {record.reference}")
                result.duplicates += 1
                continue

            session.execute(
                insert(Asset)
                .values(
                    chain_id=chain_id,
                    contract_address=event.contract_address,
                    is_fixture=True,
                )
                .on_conflict_do_nothing()
            )
            for address in sorted({event.from_address, event.to_address}):
                session.execute(
                    insert(Wallet)
                    .values(chain_id=chain_id, address=address, is_fixture=True)
                    .on_conflict_do_nothing()
                )
            evidence = Evidence(
                provider=provider.name,
                source_uri=record.reference,
                content_hash=digest,
                raw_payload=record.payload,
                chain_id=chain_id,
                observed_at=event.observed_at,
                available_at=event.available_at,
                schema_version=event.schema_version,
                is_fixture=True,
            )
            session.add(evidence)
            session.flush()
            raw_event = RawEvent(
                evidence_id=evidence.id,
                chain_id=chain_id,
                block_number=event.block_number,
                block_hash=event.block_hash,
                tx_hash=event.tx_hash,
                log_index=event.log_index,
                event_time=event.event_time,
            )
            session.add(raw_event)
            session.flush()
            session.add(
                NormalizedTransfer(
                    raw_event_id=raw_event.id,
                    chain_id=chain_id,
                    contract_address=event.contract_address,
                    from_address=event.from_address,
                    to_address=event.to_address,
                    amount_atomic=Decimal(event.amount_atomic),
                )
            )
            result.inserted += 1
        if result.inserted + result.duplicates == 0:
            raise ValueError("Provider returned no fixture records")
    return result
