from datetime import timedelta

from fastapi import HTTPException

WEEK = timedelta(days=7)


def closed_window(current, last):
    if current.weekday() != 0 or last.weekday() != 0 or current > last:
        raise HTTPException(409, "销售窗口需要按周一开始，且起止日期顺序有效")
    length = (last - current).days // WEEK.days + 1
    if not 8 <= length <= 52:
        raise HTTPException(409, "预测需要连续 8 至 52 个销售周")
    return [current + step * WEEK for step in range(length)]
