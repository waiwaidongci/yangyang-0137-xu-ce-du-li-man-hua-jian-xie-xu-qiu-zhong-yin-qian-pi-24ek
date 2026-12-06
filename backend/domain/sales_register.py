from fastapi import HTTPException

from domain.edition_register import read_edition


def record_week(conn, edition_code, outlet_code, form):
    read_edition(conn, edition_code, lock=True)
    if form.week_start.weekday() != 0:
        raise HTTPException(409, "销售周按周一核销")
    if not conn.execute(
        "SELECT 1 FROM edition_outlets WHERE edition_code=%s AND outlet_code=%s",
        (edition_code, outlet_code),
    ).fetchone():
        raise HTTPException(404, "该渠道未加入本印次")
    return conn.execute(
        """INSERT INTO outlet_weeks(edition_code,outlet_code,week_start,disposition,sold)
           VALUES (%s,%s,%s,%s,%s) RETURNING *""",
        (edition_code, outlet_code, form.week_start, form.disposition, form.sold),
    ).fetchone()


def edition_sales(conn, edition_code, start_week, end_week):
    return conn.execute(
        """SELECT week_start,outlet_code,disposition,sold FROM outlet_weeks
           WHERE edition_code=%s AND week_start BETWEEN %s AND %s ORDER BY week_start,outlet_code""",
        (edition_code, start_week, end_week),
    ).fetchall()
