from domain.demo_issues import EDITION, OUTLETS
from domain.demo_sales import observations


def seed(conn):
    conn.execute(
        """INSERT INTO comic_editions
           (edition_code,series_title,volume_number,edition_tag,rights_ref,rights_until,
            on_hand,minimum_print,pack_size,lead_weeks)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (edition_code) DO NOTHING""",
        EDITION,
    )
    for outlet in OUTLETS:
        conn.execute(
            """INSERT INTO edition_outlets(edition_code,outlet_code,outlet_kind)
               VALUES (%s,%s,%s) ON CONFLICT (edition_code,outlet_code) DO NOTHING""",
            outlet,
        )
    for sales in observations(EDITION[0]):
        conn.execute(
            """INSERT INTO outlet_weeks(edition_code,outlet_code,week_start,disposition,sold)
               VALUES (%s,%s,%s,%s,%s) ON CONFLICT (edition_code,outlet_code,week_start) DO NOTHING""",
            sales,
        )
