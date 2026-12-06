from datetime import date

from domain.sales_calendar import WEEK

WEEK_START = date(2026, 8, 10)
NORTH_ORDERS = (0, 7, 0, 4, 0, 6, 0, 0, 6, 0, 2, 5)
DIRECT_ORDERS = (0, 5, 0, 41, 0, 4, 0, 0, 5, 0, 0, 4)


def observations(edition):
    for i, (north, direct) in enumerate(zip(NORTH_ORDERS, DIRECT_ORDERS)):
        day = WEEK_START + i * WEEK
        yield edition, "NORTH-BOOKS", day, "stockout" if i == 3 else "complete", north
        if i != 11:
            yield edition, "OFFICIAL-MAIL", day, "stockout" if i == 10 else "complete", direct
