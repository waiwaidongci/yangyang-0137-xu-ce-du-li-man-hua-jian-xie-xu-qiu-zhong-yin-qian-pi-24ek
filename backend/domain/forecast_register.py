from uuid import uuid4

from fastapi import HTTPException

from domain.edition_register import read_edition
from domain.sales_coverage import sampled_weeks
from foundation.jobs import enqueue

KIND = "croston_reprint"


def request_forecast(conn, edition_code, sheet, actor):
    read_edition(conn, edition_code, lock=True)
    sampled_weeks(conn, edition_code, sheet.start_week, sheet.end_week)
    forecast_code = uuid4()
    job_id = enqueue(conn, KIND, {"forecast_code": str(forecast_code)})
    conn.execute(
        """INSERT INTO print_forecasts
           (forecast_code,edition_code,start_week,end_week,coverage_weeks,job_id,submitted_by)
           VALUES (%s,%s,%s,%s,%s,%s,%s)""",
        (forecast_code, edition_code, sheet.start_week, sheet.end_week, sheet.coverage_weeks, job_id, actor),
    )
    return {"forecast_code": str(forecast_code), "job_id": job_id, "status": "queued"}


def read_forecast(conn, code, lock=False):
    statement = "SELECT * FROM print_forecasts WHERE forecast_code=%s"
    if lock:
        statement += " FOR UPDATE"
    row = conn.execute(statement, (code,)).fetchone()
    if not row:
        raise HTTPException(404, "重印测算不存在")
    return row
