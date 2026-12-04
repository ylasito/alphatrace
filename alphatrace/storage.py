import os
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    LargeBinary,
    Numeric,
    String,
    UniqueConstraint,
    create_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def database_url() -> str:
    return os.environ["DATABASE_URL"]


def make_engine(url: str | None = None):
    return create_engine(
        url or database_url(),
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=5,
        pool_timeout=3,
        connect_args={
            "connect_timeout": 3,
            "options": "-c timezone=UTC -c statement_timeout=5000",
        },
        hide_parameters=True,
    )


class Base(DeclarativeBase):
    pass


class Chain(Base):
    __tablename__ = "chain"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(String(80))


class Asset(Base):
    __tablename__ = "asset"

    chain_id: Mapped[int] = mapped_column(ForeignKey("chain.id"), primary_key=True)
    contract_address: Mapped[str] = mapped_column(String(42), primary_key=True)
    is_fixture: Mapped[bool]


class Wallet(Base):
    __tablename__ = "wallet"

    chain_id: Mapped[int] = mapped_column(ForeignKey("chain.id"), primary_key=True)
    address: Mapped[str] = mapped_column(String(42), primary_key=True)
    is_fixture: Mapped[bool]


class Evidence(Base):
    __tablename__ = "evidence"
    __table_args__ = (UniqueConstraint("provider", "source_uri", "content_hash"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    provider: Mapped[str] = mapped_column(String(80))
    source_uri: Mapped[str] = mapped_column(String(512))
    content_hash: Mapped[str] = mapped_column(String(64))
    raw_payload: Mapped[bytes] = mapped_column(LargeBinary)
    chain_id: Mapped[int] = mapped_column(ForeignKey("chain.id"))
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    schema_version: Mapped[int]
    is_fixture: Mapped[bool]


class RawEvent(Base):
    __tablename__ = "raw_event"
    __table_args__ = (
        UniqueConstraint("chain_id", "tx_hash", "log_index"),
        UniqueConstraint("id", "chain_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    evidence_id: Mapped[int] = mapped_column(ForeignKey("evidence.id"), unique=True)
    chain_id: Mapped[int] = mapped_column(ForeignKey("chain.id"))
    block_number: Mapped[int] = mapped_column(BigInteger)
    block_hash: Mapped[str] = mapped_column(String(66))
    tx_hash: Mapped[str] = mapped_column(String(66))
    log_index: Mapped[int]
    event_time: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class NormalizedTransfer(Base):
    __tablename__ = "normalized_transfer"
    __table_args__ = (
        ForeignKeyConstraint(
            ["raw_event_id", "chain_id"], ["raw_event.id", "raw_event.chain_id"]
        ),
        ForeignKeyConstraint(
            ["chain_id", "contract_address"],
            ["asset.chain_id", "asset.contract_address"],
        ),
        ForeignKeyConstraint(
            ["chain_id", "from_address"], ["wallet.chain_id", "wallet.address"]
        ),
        ForeignKeyConstraint(
            ["chain_id", "to_address"], ["wallet.chain_id", "wallet.address"]
        ),
        Index("ix_transfer_sender", "chain_id", "from_address", "raw_event_id"),
        Index("ix_transfer_recipient", "chain_id", "to_address", "raw_event_id"),
    )

    raw_event_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    chain_id: Mapped[int] = mapped_column(BigInteger)
    contract_address: Mapped[str] = mapped_column(String(42))
    from_address: Mapped[str] = mapped_column(String(42))
    to_address: Mapped[str] = mapped_column(String(42))
    amount_atomic: Mapped[Decimal] = mapped_column(Numeric(78, 0))


class ResearchObservation(Base):
    __tablename__ = "research_observation"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    evidence_id: Mapped[int] = mapped_column(ForeignKey("evidence.id"))
    category: Mapped[str] = mapped_column(String(32))
    statement: Mapped[str] = mapped_column(String(2000))
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
