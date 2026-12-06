from fastapi import HTTPException
from psycopg.types.json import Jsonb

from domain.demand_horizon import build_reprint_guidance
from domain.edition_register import read_edition
from domain.forecast_register import read_forecast
from domain.sales_coverage import sampled_weeks


def compute_reprint(conn, task):
    plan = read_forecast(conn, task["forecast_code"], lock=True)
    if plan["status"] != "queued":
        raise HTTPException(409, "此项重印测算已结算")
    edition = read_edition(conn, plan["edition_code"])
    dataset = sampled_weeks(conn, edition["edition_code"], plan["start_week"], plan["end_week"])
    guidance = build_reprint_guidance(edition, dataset, plan["end_week"], plan["coverage_weeks"])
    conn.execute(
        "UPDATE print_forecasts SET status='ready',result=%s WHERE forecast_code=%s",
        (Jsonb(guidance), plan["forecast_code"]),
    )
    return {"forecast_code": task["forecast_code"], **guidance}
