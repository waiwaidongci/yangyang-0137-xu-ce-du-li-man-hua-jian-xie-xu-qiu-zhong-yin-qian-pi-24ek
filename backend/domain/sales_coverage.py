from collections import defaultdict

from fastapi import HTTPException

from domain.channel_register import edition_outlets
from domain.sales_calendar import closed_window
from domain.sales_register import edition_sales


def sampled_weeks(conn, edition_code, start, end):
    weeks = closed_window(start, end)
    outlets = {row["outlet_code"] for row in edition_outlets(conn, edition_code)}
    if not outlets:
        raise HTTPException(409, "印次需要至少一个锁定的销售渠道")
    by_week = defaultdict(dict)
    for row in edition_sales(conn, edition_code, start, end):
        by_week[row["week_start"]][row["outlet_code"]] = row
    eligible, censored, gaps = [], [], []
    for week in weeks:
        reports = by_week[week]
        missing = outlets - reports.keys()
        if missing:
            gaps.append({"week": week.isoformat(), "outlets": sorted(missing)})
        elif any(report["disposition"] == "stockout" for report in reports.values()):
            censored.append(week.isoformat())
        else:
            eligible.append(sum(report["sold"] for report in reports.values()))
    if gaps:
        raise HTTPException(409, {"message": "销售窗口有未上报渠道周，需补记零售或显式登记断货", "gaps": gaps})
    if len(eligible) < 6 or sum(units > 0 for units in eligible) < 3:
        raise HTTPException(409, "剔除缺货周后需要六个完整周，且至少三个周有销量")
    return {"sales": eligible, "censored_weeks": censored, "outlet_count": len(outlets)}
