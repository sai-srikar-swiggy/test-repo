from datetime import datetime, timezone, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, HTTPException, status
from sqlalchemy import select, func

from app.core.dependencies import DBSession
from app.models.market_data import Exchange, Instrument, OHLCVCandle, Timeframe
from app.schemas.market_data import (
    CandleQuery, IngestionRequest, InstrumentCreate,
    InstrumentRead, MarketDataStats, OHLCVCandleRead,
)
from app.services.market_data.ingestion import MarketDataIngestionService

router = APIRouter()


@router.get("/instruments", response_model=list[InstrumentRead])
async def list_instruments(
    db: DBSession,
    exchange: Exchange | None = None,
    active_only: bool = True,
    limit: int = Query(default=100, le=1000),
    offset: int = 0,
):
    stmt = select(Instrument)
    if active_only:
        stmt = stmt.where(Instrument.is_active == True)  # noqa: E712
    if exchange:
        stmt = stmt.where(Instrument.exchange == exchange)
    stmt = stmt.offset(offset).limit(limit)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.post("/instruments", response_model=InstrumentRead, status_code=status.HTTP_201_CREATED)
async def create_instrument(db: DBSession, payload: InstrumentCreate):
    instrument = Instrument(**payload.model_dump())
    db.add(instrument)
    await db.flush()
    return instrument


@router.post("/ingest", summary="Trigger historical data ingestion")
async def ingest_data(db: DBSession, req: IngestionRequest):
    service = MarketDataIngestionService(db)
    result = await service.ingest_ohlcv(
        symbol=req.symbol,
        exchange=req.exchange,
        timeframe=req.timeframe,
        from_date=req.from_date,
        to_date=req.to_date or datetime.now(timezone.utc),
        force_refresh=req.force_refresh,
    )
    return result


@router.get("/candles", response_model=list[OHLCVCandleRead])
async def get_candles(
    db: DBSession,
    symbol: str = Query(...),
    exchange: Exchange = Exchange.NSE,
    timeframe: Timeframe = Timeframe.D1,
    from_date: datetime = Query(default=None),
    to_date: datetime = Query(default=None),
    limit: int = Query(default=500, le=5000),
):
    to_date = to_date or datetime.now(timezone.utc)
    from_date = from_date or (to_date - timedelta(days=365))

    stmt = (
        select(OHLCVCandle)
        .join(Instrument, OHLCVCandle.instrument_id == Instrument.id.cast(str))
        .where(
            Instrument.symbol == symbol,
            Instrument.exchange == exchange,
            OHLCVCandle.timeframe == timeframe,
            OHLCVCandle.timestamp >= from_date,
            OHLCVCandle.timestamp <= to_date,
        )
        .order_by(OHLCVCandle.timestamp.desc())
        .limit(limit)
    )
    result = await db.execute(stmt)
    candles = result.scalars().all()
    return list(reversed(candles))


@router.get("/stats/{symbol}", response_model=MarketDataStats)
async def data_stats(
    db: DBSession,
    symbol: str,
    exchange: Exchange = Exchange.NSE,
    timeframe: Timeframe = Timeframe.D1,
):
    stmt = (
        select(
            func.count(OHLCVCandle.id),
            func.min(OHLCVCandle.timestamp),
            func.max(OHLCVCandle.timestamp),
        )
        .join(Instrument, OHLCVCandle.instrument_id == Instrument.id.cast(str))
        .where(
            Instrument.symbol == symbol,
            Instrument.exchange == exchange,
            OHLCVCandle.timeframe == timeframe,
        )
    )
    result = await db.execute(stmt)
    count, earliest, latest = result.one()
    return MarketDataStats(
        symbol=symbol,
        exchange=exchange,
        timeframe=timeframe,
        total_candles=count or 0,
        earliest=earliest,
        latest=latest,
        data_gaps=0,
    )
