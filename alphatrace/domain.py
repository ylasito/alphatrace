import re
from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

MAX_CHAIN_ID = 2**63 - 1
MAX_UINT256 = 2**256 - 1


def canonical_address(value: str) -> str:
    if not re.fullmatch(r"0x[0-9a-fA-F]{40}", value):
        raise ValueError("Expected a 20-byte 0x-prefixed EVM address")
    return value.lower()


class TransferRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    chain_id: int = Field(strict=True, ge=1, le=MAX_CHAIN_ID)
    block_number: int = Field(strict=True, ge=0, le=MAX_CHAIN_ID)
    block_hash: str = Field(pattern=r"^0x[0-9a-f]{64}$")
    tx_hash: str = Field(pattern=r"^0x[0-9a-f]{64}$")
    log_index: int = Field(strict=True, ge=0, le=2**31 - 1)
    contract_address: str
    from_address: str
    to_address: str
    amount_atomic: str = Field(pattern=r"^(0|[1-9][0-9]{0,77})$")
    event_time: datetime
    observed_at: datetime
    available_at: datetime
    schema_version: int = Field(strict=True, ge=1, le=1)
    kind: str = Field(pattern=r"^transfer$")

    _canonicalize = field_validator("contract_address", "from_address", "to_address")(
        canonical_address
    )

    @field_validator("amount_atomic")
    @classmethod
    def validate_quantity(cls, value: str) -> str:
        if int(value) > MAX_UINT256:
            raise ValueError("Quantity exceeds uint256")
        return value

    @field_validator("event_time", "observed_at", "available_at")
    @classmethod
    def to_utc(cls, value: datetime) -> datetime:
        if value.utcoffset() is None:
            raise ValueError("Timestamp requires a UTC offset")
        return value.astimezone(UTC)

    @model_validator(mode="after")
    def validate_timeline(self):
        if not self.event_time <= self.observed_at <= self.available_at:
            raise ValueError("Expected event_time <= observed_at <= available_at")
        return self
