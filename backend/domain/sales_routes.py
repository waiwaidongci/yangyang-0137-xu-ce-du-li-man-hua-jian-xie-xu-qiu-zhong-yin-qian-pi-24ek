from datetime import date

from fastapi import APIRouter, Depends

from domain.channel_register import edition_outlets, register_outlet
from domain.edition_register import read_edition
from domain.publication_forms import Code, OutletSheet, OutletWeek
from domain.sales_calendar import closed_window
from domain.sales_register import edition_sales, record_week
from foundation.auth import require
from foundation.db import transaction

router = APIRouter(prefix="/editions/{edition_code}", tags=["渠道销售周记"])


@router.post("/outlets", status_code=201)
def outlet(edition_code: Code, sheet: OutletSheet, actor=Depends(require("reviewer"))):
    with transaction() as conn:
        return register_outlet(conn, edition_code, sheet)


@router.get("/outlets")
def outlets(edition_code: Code, actor=Depends(require("operator", "reviewer"))):
    with transaction() as conn:
        read_edition(conn, edition_code)
        return edition_outlets(conn, edition_code)


@router.post("/outlets/{outlet_code}/weeks", status_code=201)
def enter(edition_code: Code, outlet_code: Code, form: OutletWeek, actor=Depends(require("operator"))):
    with transaction() as conn:
        return record_week(conn, edition_code, outlet_code, form)


@router.get("/sales-weeks")
def weeks(edition_code: Code, start_week: date, end_week: date, actor=Depends(require("operator", "reviewer"))):
    closed_window(start_week, end_week)
    with transaction() as conn:
        read_edition(conn, edition_code)
        return edition_sales(conn, edition_code, start_week, end_week)
