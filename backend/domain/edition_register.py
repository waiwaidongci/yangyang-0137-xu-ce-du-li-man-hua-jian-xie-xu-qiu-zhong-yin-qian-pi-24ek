from fastapi import HTTPException


def create_edition(conn, sheet):
    return conn.execute(
        """INSERT INTO comic_editions
           (edition_code,series_title,volume_number,edition_tag,rights_ref,rights_until,
            on_hand,minimum_print,pack_size,lead_weeks)
           VALUES (%(edition_code)s,%(series_title)s,%(volume_number)s,%(edition_tag)s,%(rights_ref)s,
                   %(rights_until)s,%(on_hand)s,%(minimum_print)s,%(pack_size)s,%(lead_weeks)s)
           RETURNING *""",
        sheet.model_dump(),
    ).fetchone()


def read_edition(conn, edition_code, lock=False):
    sql = "SELECT * FROM comic_editions WHERE edition_code=%s"
    if lock:
        sql += " FOR UPDATE"
    edition = conn.execute(sql, (edition_code,)).fetchone()
    if not edition:
        raise HTTPException(404, "此卷册印次不存在")
    return edition


def public_editions(conn):
    return conn.execute(
        """SELECT edition_code,series_title,volume_number,edition_tag
           FROM comic_editions ORDER BY series_title,volume_number,edition_code"""
    ).fetchall()
