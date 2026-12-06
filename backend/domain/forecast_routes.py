from uuid import UUID

from fastapi import APIRouter, Depends

from domain.forecast_register import read_forecast, request_forecast
from domain.publication_forms import Code, ForecastPacket
from foundation.auth import require
from foundation.db import transaction

router = APIRouter(tags=["重印需求试算"])


@router.post("/editions/{edition_code}/forecasts", status_code=202)
def forecast(edition_code: Code, sheet: ForecastPacket, actor=Depends(require("operator"))):
    with transaction() as conn:
        return request_forecast(conn, edition_code, sheet, actor["id"])


@router.get("/forecasts/{forecast_code}")
def detail(forecast_code: UUID, actor=Depends(require("operator", "reviewer"))):
    with transaction() as conn:
        return read_forecast(conn, forecast_code)
