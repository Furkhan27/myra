"""Read-only research API; no writes or external calls."""
from fastapi import APIRouter, HTTPException, Query

from myra_app import delivery_research as research

router = APIRouter(prefix="/api/delivery", tags=["delivery-research"])


@router.get("/status")
def status():
    return research.status()


@router.get("/swing")
def swing():
    return research.swing_screen()


@router.get("/quality")
def quality():
    return research.quality_screen()


@router.get("/replay")
def replay(symbol: str = Query(min_length=1, max_length=40, pattern=r"^[A-Za-z0-9&_-]+$"),
           horizon: int = 5, stop_pct: float = 3, target_pct: float = 6,
           fee_pct: float = 0.2):
    try:
        return research.historical_replay(symbol.upper(), horizon, stop_pct, target_pct, fee_pct)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/size")
def size(entry: float, stop: float, capital: float, risk_pct: float, fee_pct: float = 0.2):
    try:
        return research.size_position(entry, stop, capital, risk_pct, fee_pct)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
