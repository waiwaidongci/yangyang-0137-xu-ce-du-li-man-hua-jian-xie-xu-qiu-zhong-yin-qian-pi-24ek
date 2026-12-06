from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends

from domain.edition_register import read_edition
from domain.press_register import (
    delivery_sheet,
    list_batches,
    place_order,
    read_batch,
)
from domain.publication_forms import Code, PrintAuthorization, WeeklyBatchSheet
from domain.weekly_batch import build_weekly_decision, monday_of
from foundation.auth import require
from foundation.db import transaction

router = APIRouter(tags=["出版重印签批"])


@router.post("/forecasts/{forecast_code}/press-order", status_code=201)
def sign(forecast_code: UUID, sheet: PrintAuthorization, actor=Depends(require("reviewer"))):
    with transaction() as conn:
        # 新签返回 201；同一 purchase_code 的原单重试由 place_order 幂等返回
        # 原批次（响应中 replayed=true），不新增订单或批次。
        return place_order(conn, forecast_code, sheet, actor["id"])


@router.get("/press-batches/plan")
def batch_plan(
    week_start: date | None = None,
    actor=Depends(require("reviewer")),
):
    """本周仲裁单：各已测算卷的晚一周缺册增量、版权窗口与中签/处置结论。"""
    target = week_start or monday_of(date.today())
    with transaction() as conn:
        return build_weekly_decision(conn, target)


@router.get("/press-batches")
def batches(
    week_start: date | None = None,
    actor=Depends(require()),
):
    with transaction() as conn:
        return list_batches(conn, week_start)


@router.post("/press-batches", status_code=201)
def sign_weekly_batch(sheet: WeeklyBatchSheet, actor=Depends(require("reviewer"))):
    with transaction() as conn:
        return place_order(conn, sheet.forecast_code, sheet, actor["id"])


@router.get("/press-batches/{purchase_code}")
def batch_detail(purchase_code: Code, actor=Depends(require())):
    with transaction() as conn:
        return read_batch(conn, purchase_code)


@router.get("/editions/{edition_code}/deliveries")
def deliveries(edition_code: Code, actor=Depends(require())):
    with transaction() as conn:
        read_edition(conn, edition_code)
        return delivery_sheet(conn, edition_code)
