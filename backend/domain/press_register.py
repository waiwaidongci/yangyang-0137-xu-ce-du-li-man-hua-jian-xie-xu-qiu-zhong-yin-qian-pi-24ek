from fastapi import HTTPException

from domain.edition_register import read_edition
from domain.forecast_register import read_forecast
from domain.press_constraints import authorize_quantity


def place_order(conn, forecast_code, sheet, reviewer):
    forecast = read_forecast(conn, forecast_code, lock=True)
    edition = read_edition(conn, forecast["edition_code"], lock=True)
    delivery = authorize_quantity(edition, forecast, sheet)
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
    conn.execute("UPDATE print_forecasts SET status='ordered' WHERE forecast_code=%s", (forecast_code,))
    return order


def delivery_sheet(conn, edition_code):
    return conn.execute(
        """SELECT p.purchase_code,p.copies,p.press_day,p.expected_delivery,p.proof_ref
           FROM press_orders p JOIN print_forecasts f USING (forecast_code)
           WHERE f.edition_code=%s ORDER BY p.expected_delivery,p.purchase_code""",
        (edition_code,),
    ).fetchall()
