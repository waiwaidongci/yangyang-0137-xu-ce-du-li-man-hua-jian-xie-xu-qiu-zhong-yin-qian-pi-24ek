from uuid import UUID

from fastapi import HTTPException
from psycopg.types.json import Jsonb

from domain.press_constraints import authorize_quantity
from domain.weekly_batch import (
    BATCH_LOCK_NAMESPACE,
    build_weekly_decision,
    monday_of,
)


def _read_order(conn, purchase_code):
    return conn.execute(
        "SELECT * FROM press_orders WHERE purchase_code=%s", (purchase_code,)
    ).fetchone()


def _read_batch(conn, purchase_code):
    return conn.execute(
        "SELECT * FROM press_batches WHERE purchase_code=%s", (purchase_code,)
    ).fetchone()


def _batch_payload(batch):
    if batch is None:
        return None
    return {
        "purchase_code": batch["purchase_code"],
        "week_start": batch["week_start"].isoformat()
        if hasattr(batch["week_start"], "isoformat")
        else batch["week_start"],
        "forecast_code": str(batch["forecast_code"]),
        "edition_code": batch["edition_code"],
        "decision": batch["decision"],
        "signed_by": batch["signed_by"],
        "signed_at": batch["signed_at"].isoformat()
        if hasattr(batch["signed_at"], "isoformat")
        else batch["signed_at"],
    }


def sign_payload(order, batch, decision, replayed):
    """签批响应：保留 press_orders 全部原字段，另附周批次与仲裁决策单。"""
    payload = dict(order)
    payload["replayed"] = replayed
    payload["week_start"] = (
        batch["week_start"].isoformat()
        if batch is not None and hasattr(batch["week_start"], "isoformat")
        else (decision or {}).get("week_start")
    )
    payload["decision"] = decision if decision is not None else (batch["decision"] if batch else None)
    payload["batch"] = _batch_payload(batch)
    return payload


def _replay_or_conflict(conn, forecast_code, sheet):
    """同一原单（purchase_code）重试：原样返回已签批次，绝不新增批次。"""
    order = _read_order(conn, sheet.purchase_code)
    if order is None:
        return None
    if forecast_code is not None and str(order["forecast_code"]) != str(forecast_code):
        raise HTTPException(409, "该采购单号已用于另一测算批次，不能改单重试")
    batch = _read_batch(conn, sheet.purchase_code)
    return sign_payload(order, batch, batch["decision"] if batch else None, replayed=True)


def place_order(conn, forecast_code: UUID | str | None, sheet, reviewer):
    # 快路径：原单重试不持周锁、不新增任何记录。
    replayed = _replay_or_conflict(conn, forecast_code, sheet)
    if replayed is not None:
        return replayed

    week_start = monday_of(sheet.press_day)

    # 同周并发提交串行化：两位编辑同时签不同卷时，只有一个事务能进入签批区。
    conn.execute(
        "SELECT pg_advisory_xact_lock(%s::int, hashtext(%s))",
        (BATCH_LOCK_NAMESPACE, week_start.isoformat()),
    )

    # 拿锁后复查：并发的同单号重试可能刚刚提交。
    replayed = _replay_or_conflict(conn, forecast_code, sheet)
    if replayed is not None:
        return replayed

    existing_batch = conn.execute(
        "SELECT * FROM press_batches WHERE week_start=%s", (week_start,)
    ).fetchone()
    if existing_batch is not None:
        raise HTTPException(
            409,
            {
                "message": (
                    f"本周（{week_start.isoformat()}）只签一个批次，"
                    f"已签发 {existing_batch['purchase_code']}，本次提交不再新增批次"
                ),
                "week_start": week_start.isoformat(),
                "batch_purchase_code": existing_batch["purchase_code"],
                "decision": existing_batch["decision"],
            },
        )

    decision = None
    if forecast_code is None:
        # 通用周签批入口：由接口从已测算卷中直接挑中签卷。
        decision = build_weekly_decision(conn, week_start, press_day=week_start)
        winner = decision.get("selected")
        if winner is None:
            raise HTTPException(
                409,
                {"message": decision["summary"], "week_start": week_start.isoformat(), "decision": decision},
            )
        forecast_code = UUID(winner["forecast_code"])

    forecast = conn.execute(
        "SELECT * FROM print_forecasts WHERE forecast_code=%s FOR UPDATE", (forecast_code,)
    ).fetchone()
    if not forecast:
        raise HTTPException(404, "重印测算不存在")
    edition = conn.execute(
        "SELECT * FROM comic_editions WHERE edition_code=%s FOR UPDATE",
        (forecast["edition_code"],),
    ).fetchone()
    if not edition:
        raise HTTPException(404, "此卷册印次不存在")

    # 既有签批校验：测算状态、短缺/起印/整包、版权编号、开机下限与授权到期日。
    delivery = authorize_quantity(edition, forecast, sheet)

    if decision is None:
        decision = build_weekly_decision(conn, week_start, press_day=week_start)
    winner = decision.get("selected")
    if winner is None:
        raise HTTPException(
            409,
            {"message": decision["summary"], "week_start": week_start.isoformat(), "decision": decision},
        )
    if winner["forecast_code"] != str(forecast_code):
        # 本单不是仲裁中签卷：把完整决策单退给提交编辑，单上写清选谁、另一卷怎样。
        raise HTTPException(
            409,
            {
                "message": decision["summary"],
                "week_start": week_start.isoformat(),
                "selected_edition_code": decision["selected_edition_code"],
                "selected_forecast_code": decision["selected_forecast_code"],
                "submitted_forecast_code": str(forecast_code),
                "decision": decision,
            },
        )

    if conn.execute(
        """SELECT 1 FROM print_forecasts
           WHERE edition_code=%s AND status='ordered' AND end_week >= %s""",
        (forecast["edition_code"], forecast["end_week"]),
    ).fetchone():
        raise HTTPException(409, "该印次的相同或更新窗口已签批，请等新周结账再重算")

    order = conn.execute(
        """INSERT INTO press_orders
           (purchase_code,forecast_code,press_day,expected_delivery,copies,rights_ref,proof_ref,signed_by)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *""",
        (sheet.purchase_code, forecast_code, sheet.press_day, delivery, sheet.copies,
         sheet.rights_ref, sheet.proof_ref, reviewer),
    ).fetchone()
    batch = conn.execute(
        """INSERT INTO press_batches
           (purchase_code,week_start,forecast_code,edition_code,decision,signed_by)
           VALUES (%s,%s,%s,%s,%s,%s) RETURNING *""",
        (sheet.purchase_code, week_start, forecast_code, forecast["edition_code"],
         Jsonb(decision), reviewer),
    ).fetchone()
    conn.execute("UPDATE print_forecasts SET status='ordered' WHERE forecast_code=%s", (forecast_code,))
    return sign_payload(order, batch, decision, replayed=False)


def delivery_sheet(conn, edition_code):
    return conn.execute(
        """SELECT p.purchase_code,p.copies,p.press_day,p.expected_delivery,p.proof_ref
           FROM press_orders p JOIN print_forecasts f USING (forecast_code)
           WHERE f.edition_code=%s ORDER BY p.expected_delivery,p.purchase_code""",
        (edition_code,),
    ).fetchall()


def list_batches(conn, week_start=None):
    return conn.execute(
        """SELECT b.purchase_code, b.week_start, b.forecast_code, b.edition_code,
                  b.decision, b.signed_by, b.signed_at,
                  p.copies, p.press_day, p.expected_delivery, p.rights_ref, p.proof_ref,
                  e.series_title, e.volume_number, e.edition_tag
           FROM press_batches b
           JOIN press_orders p ON p.purchase_code = b.purchase_code
           JOIN comic_editions e ON e.edition_code = b.edition_code
           WHERE (%s::date IS NULL OR b.week_start = %s)
           ORDER BY b.week_start DESC, b.signed_at DESC""",
        (week_start, week_start),
    ).fetchall()


def read_batch(conn, purchase_code):
    batch = _read_batch(conn, purchase_code)
    if batch is None:
        raise HTTPException(404, "找不到这个周签批批次")
    order = _read_order(conn, purchase_code)
    return {"batch": batch, "order": order}
