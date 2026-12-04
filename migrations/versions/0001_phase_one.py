"""Create Phase 1 evidence schema."""

import sqlalchemy as sa
from alembic import op

revision = "0001_phase_one"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "chain",
        sa.Column("id", sa.BigInteger(), autoincrement=False, nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "asset",
        sa.Column("chain_id", sa.BigInteger(), nullable=False),
        sa.Column("contract_address", sa.String(length=42), nullable=False),
        sa.Column("is_fixture", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(
            ["chain_id"],
            ["chain.id"],
        ),
        sa.PrimaryKeyConstraint("chain_id", "contract_address"),
    )
    op.create_table(
        "evidence",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("provider", sa.String(length=80), nullable=False),
        sa.Column("source_uri", sa.String(length=512), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("raw_payload", sa.LargeBinary(), nullable=False),
        sa.Column("chain_id", sa.BigInteger(), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("available_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("schema_version", sa.Integer(), nullable=False),
        sa.Column("is_fixture", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(
            ["chain_id"],
            ["chain.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("provider", "source_uri", "content_hash"),
    )
    op.create_table(
        "wallet",
        sa.Column("chain_id", sa.BigInteger(), nullable=False),
        sa.Column("address", sa.String(length=42), nullable=False),
        sa.Column("is_fixture", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(
            ["chain_id"],
            ["chain.id"],
        ),
        sa.PrimaryKeyConstraint("chain_id", "address"),
    )
    op.create_table(
        "raw_event",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("evidence_id", sa.BigInteger(), nullable=False),
        sa.Column("chain_id", sa.BigInteger(), nullable=False),
        sa.Column("block_number", sa.BigInteger(), nullable=False),
        sa.Column("block_hash", sa.String(length=66), nullable=False),
        sa.Column("tx_hash", sa.String(length=66), nullable=False),
        sa.Column("log_index", sa.Integer(), nullable=False),
        sa.Column("event_time", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["chain_id"],
            ["chain.id"],
        ),
        sa.ForeignKeyConstraint(
            ["evidence_id"],
            ["evidence.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("chain_id", "tx_hash", "log_index"),
        sa.UniqueConstraint("evidence_id"),
        sa.UniqueConstraint("id", "chain_id"),
    )
    op.create_table(
        "research_observation",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("evidence_id", sa.BigInteger(), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False),
        sa.Column("statement", sa.String(length=2000), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("available_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["evidence_id"],
            ["evidence.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "normalized_transfer",
        sa.Column("raw_event_id", sa.BigInteger(), nullable=False),
        sa.Column("chain_id", sa.BigInteger(), nullable=False),
        sa.Column("contract_address", sa.String(length=42), nullable=False),
        sa.Column("from_address", sa.String(length=42), nullable=False),
        sa.Column("to_address", sa.String(length=42), nullable=False),
        sa.Column("amount_atomic", sa.Numeric(precision=78, scale=0), nullable=False),
        sa.ForeignKeyConstraint(
            ["chain_id", "contract_address"],
            ["asset.chain_id", "asset.contract_address"],
        ),
        sa.ForeignKeyConstraint(
            ["chain_id", "from_address"],
            ["wallet.chain_id", "wallet.address"],
        ),
        sa.ForeignKeyConstraint(
            ["chain_id", "to_address"],
            ["wallet.chain_id", "wallet.address"],
        ),
        sa.ForeignKeyConstraint(
            ["raw_event_id", "chain_id"],
            ["raw_event.id", "raw_event.chain_id"],
        ),
        sa.PrimaryKeyConstraint("raw_event_id"),
    )
    op.create_index(
        "ix_transfer_recipient",
        "normalized_transfer",
        ["chain_id", "to_address", "raw_event_id"],
        unique=False,
    )
    op.create_index(
        "ix_transfer_sender",
        "normalized_transfer",
        ["chain_id", "from_address", "raw_event_id"],
        unique=False,
    )


def downgrade():
    op.drop_index("ix_transfer_sender", table_name="normalized_transfer")
    op.drop_index("ix_transfer_recipient", table_name="normalized_transfer")
    op.drop_table("normalized_transfer")
    op.drop_table("research_observation")
    op.drop_table("raw_event")
    op.drop_table("wallet")
    op.drop_table("evidence")
    op.drop_table("asset")
    op.drop_table("chain")
