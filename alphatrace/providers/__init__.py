import json
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class SourceRecord:
    reference: str
    payload: bytes


class BlockchainProvider(Protocol):
    name: str
    is_fixture: bool

    def records(self, chain_id: int) -> Iterable[SourceRecord]: ...


class FixtureProvider:
    name = "synthetic-evm-v1"
    is_fixture = True

    def records(self, chain_id: int) -> Iterable[SourceRecord]:
        if chain_id != 1:
            raise ValueError("Synthetic fixture provider supports only chain ID 1")
        path = Path(__file__).with_name("synthetic-evm-v1.jsonl")
        for number, payload in enumerate(path.read_bytes().splitlines(), start=1):
            if not payload or not isinstance(json.loads(payload), dict):
                raise ValueError(f"Invalid synthetic fixture record on line {number}")
            yield SourceRecord(f"fixture://{self.name}/chain-1/{number}", payload)
