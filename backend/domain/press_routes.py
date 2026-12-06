from uuid import UUID

from fastapi import APIRouter, Depends

from domain.edition_register import read_edition
from domain.press_register import delivery_sheet, place_order
from domain.publication_forms import Code, PrintAuthorization
from foundation.auth import require
from foundation.db import transaction

router = APIRouter(tags=["出版重印签批"])


@router.post("/forecasts/{forecast_code}/press-order", status_code=201)
def sign(forecast_code: UUID, sheet: PrintAuthorization, actor=Depends(require("reviewer"))):
    with transaction() as conn:
        return place_order(conn, forecast_code, sheet, actor["id"])


@router.get("/editions/{edition_code}/deliveries")
def deliveries(edition_code: Code, actor=Depends(require())):
    with transaction() as conn:
        read_edition(conn, edition_code)
        return delivery_sheet(conn, edition_code)
