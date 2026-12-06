from datetime import date

from fastapi import HTTPException

from domain.sales_calendar import WEEK


def authorize_quantity(edition, forecast, order):
    if forecast["status"] != "ready":
        raise HTTPException(409, "版本测算尚未完成，或已有重印批次")
    shortage = forecast["result"]["unmet_copies"]
    if not shortage:
        raise HTTPException(409, "目前可售册足以覆盖需求")
    if order.copies < max(shortage, edition["minimum_print"]) or order.copies % edition["pack_size"]:
        raise HTTPException(409, "印量须够补短、满足最低开机印数并按整包交货")
    if order.rights_ref != edition["rights_ref"]:
        raise HTTPException(409, "版权核准编号与印次不一致")
    earliest = date.fromisoformat(forecast["result"]["first_press_day"])
    if order.press_day < earliest:
        raise HTTPException(409, "开机日期不能早于统计窗口截止")
    delivery = order.press_day + edition["lead_weeks"] * WEEK
    if delivery > edition["rights_until"]:
        raise HTTPException(409, "预计交货日超出授权期限")
    return delivery
