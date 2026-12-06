from fastapi import HTTPException

from domain.edition_register import read_edition


def register_outlet(conn, edition_code, sheet):
    read_edition(conn, edition_code, lock=True)
    if conn.execute("SELECT 1 FROM print_forecasts WHERE edition_code=%s", (edition_code,)).fetchone():
        raise HTTPException(409, "已有预测留档，先为渠道范围变化设新印次")
    return conn.execute(
        """INSERT INTO edition_outlets(edition_code,outlet_code,outlet_kind)
           VALUES (%s,%s,%s) RETURNING *""",
        (edition_code, sheet.outlet_code, sheet.outlet_kind),
    ).fetchone()


def edition_outlets(conn, edition_code):
    return conn.execute(
        "SELECT * FROM edition_outlets WHERE edition_code=%s ORDER BY outlet_code", (edition_code,)
    ).fetchall()
