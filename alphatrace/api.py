import logging
from collections.abc import Iterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Path, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy import or_, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from alphatrace.domain import MAX_CHAIN_ID, canonical_address
from alphatrace.storage import (
    Chain,
    Evidence,
    NormalizedTransfer,
    RawEvent,
    Wallet,
    make_engine,
)

logger = logging.getLogger(__name__)

READINESS_GATES = {
    "OPERATIONAL_READY": False,
    "DATA_VALIDATED": False,
    "STRATEGY_VALIDATED": False,
    "LIVE_TRADING_READY": False,
}


@asynccontextmanager
async def lifespan(app: FastAPI):
    engine = make_engine()
    app.state.engine = engine
    try:
        yield
    finally:
        engine.dispose()


app = FastAPI(title="AlphaTrace", version="0.1.0", lifespan=lifespan)


@app.exception_handler(SQLAlchemyError)
async def database_error(request: Request, exc: SQLAlchemyError):
    logger.warning("Database request failed (%s)", type(exc).__name__)
    return JSONResponse(status_code=503, content={"detail": "Database unavailable"})


def session_for(request: Request) -> Iterator[Session]:
    with Session(request.app.state.engine) as session:
        session.execute(text("SET TRANSACTION READ ONLY"))
        yield session


DB = Annotated[Session, Depends(session_for)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0, le=100_000)]
ChainID = Annotated[int, Path(ge=1, le=MAX_CHAIN_ID)]


def page(rows, limit: int, offset: int):
    next_offset = offset + limit
    return {
        "items": rows[:limit],
        "limit": limit,
        "offset": offset,
        "next_offset": next_offset
        if len(rows) > limit and next_offset <= 100_000
        else None,
    }


def evidence_metadata(evidence: Evidence):
    return {
        "id": evidence.id,
        "provider": evidence.provider,
        "source_uri": evidence.source_uri,
        "content_hash": evidence.content_hash,
        "chain_id": evidence.chain_id,
        "observed_at": evidence.observed_at,
        "available_at": evidence.available_at,
        "schema_version": evidence.schema_version,
        "is_fixture": evidence.is_fixture,
    }


@app.get("/health/live")
def live():
    return {"status": "alive"}


@app.get("/health/ready")
def ready(request: Request):
    try:
        with request.app.state.engine.connect() as connection:
            revision = connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one_or_none()
            if revision != "0001_phase_one":
                return JSONResponse(
                    status_code=503, content={"status": "unready", **READINESS_GATES}
                )
    except SQLAlchemyError as exc:
        logger.warning("Database readiness check failed (%s)", type(exc).__name__)
        return JSONResponse(
            status_code=503, content={"status": "unready", **READINESS_GATES}
        )
    return {"status": "ready", **READINESS_GATES}


@app.get("/v1/wallets")
def wallets(
    session: DB,
    limit: Limit = 20,
    offset: Offset = 0,
    chain_id: Annotated[int | None, Query(ge=1, le=MAX_CHAIN_ID)] = None,
):
    query = select(Wallet).order_by(Wallet.chain_id, Wallet.address)
    if chain_id is not None:
        if session.get(Chain, chain_id) is None:
            raise HTTPException(status_code=404, detail="Chain not found")
        query = query.where(Wallet.chain_id == chain_id)
    rows = session.scalars(query.offset(offset).limit(limit + 1))
    return page(
        [
            {
                "chain_id": row.chain_id,
                "address": row.address,
                "is_fixture": row.is_fixture,
            }
            for row in rows
        ],
        limit,
        offset,
    )


@app.get("/v1/wallets/{chain_id}/{address}/events")
def wallet_events(
    chain_id: ChainID,
    address: Annotated[str, Path(min_length=42, max_length=42)],
    session: DB,
    limit: Limit = 20,
    offset: Offset = 0,
):
    try:
        address = canonical_address(address)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    if session.get(Wallet, (chain_id, address)) is None:
        raise HTTPException(status_code=404, detail="Wallet not found")

    rows = session.execute(
        select(NormalizedTransfer, RawEvent, Evidence)
        .join(RawEvent, RawEvent.id == NormalizedTransfer.raw_event_id)
        .join(Evidence, Evidence.id == RawEvent.evidence_id)
        .where(
            NormalizedTransfer.chain_id == chain_id,
            or_(
                NormalizedTransfer.from_address == address,
                NormalizedTransfer.to_address == address,
            ),
        )
        .order_by(RawEvent.event_time.desc(), RawEvent.id.desc())
        .offset(offset)
        .limit(limit + 1)
    )
    return page(
        [
            {
                **evidence_metadata(evidence),
                "id": raw.id,
                "kind": "transfer",
                "contract_address": transfer.contract_address,
                "from_address": transfer.from_address,
                "to_address": transfer.to_address,
                "amount_atomic": str(transfer.amount_atomic),
                "block_number": raw.block_number,
                "block_hash": raw.block_hash,
                "tx_hash": raw.tx_hash,
                "log_index": raw.log_index,
                "event_time": raw.event_time,
                "evidence_id": evidence.id,
            }
            for transfer, raw, evidence in rows
        ],
        limit,
        offset,
    )


@app.get("/v1/evidence/{id}")
def get_evidence(id: Annotated[int, Path(ge=1, le=MAX_CHAIN_ID)], session: DB):
    evidence = session.get(Evidence, id)
    if evidence is None:
        raise HTTPException(status_code=404, detail="Evidence not found")
    return {
        **evidence_metadata(evidence),
        "raw_payload": evidence.raw_payload.decode("utf-8"),
    }
