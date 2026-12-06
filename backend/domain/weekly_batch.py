"""每周唯一重印批次的跨卷仲裁。

印厂每周一只接一卷重印。签批前从所有 ``ready`` 且尚未签单的测算卷里挑选，
用周需求预测（``weekly_rate``）、库存（``on_hand``）和交期（``lead_weeks``，
另加测算时的供货覆盖周 ``coverage_weeks``）计算“晚一周交货”会多缺的册数
``delay_extra_shortage``。

裁决口径（与任务剧本一致）：

1. 本周开机、按标准交期交货仍晚于授权到期日的卷直接不排
   （``delivery > rights_until`` 由 ``press_constraints.authorize_quantity`` 与
   本模块的 ``deliverable_this_week`` 双重把关）；
2. 可印卷按 ``delay_extra_shortage`` 降序，缺册增量最大者优先；
3. 增量相同时，“只剩本周可印”（本周交货在授权内、顺延一周即越过授权到期日）
   的卷优先；再以卷号稳定排序；
4. 每个候选都在决策单里写明处置：``selected`` / ``deferred_next_week`` /
   ``blocked_rights`` / ``excluded_rights``，即“选谁、另一卷会怎样”。
"""

from __future__ import annotations

import math
from datetime import date, timedelta
from typing import Any

from domain.sales_calendar import WEEK

RULE_VERSION = "weekly-delay-shortage@1"

# 与周起始日 hashtext 组成双整数 advisory lock 键，串行化同周并发签批。
BATCH_LOCK_NAMESPACE = 813701


def monday_of(day: date) -> date:
    """返回某天所在自然周的周一（销售/印厂周均按周一核销）。"""
    return day - timedelta(days=day.weekday())


def _iso(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def volume_label(candidate: dict[str, Any]) -> str:
    return f"《{candidate['series_title']}》第{candidate['volume_number']}卷（{candidate['edition_code']}）"


def candidate_metrics(row: Any, press_day: date) -> dict[str, Any]:
    """把一条 ready 测算 + 印次登记行折算成仲裁候选指标。

    ``row`` 为 psycopg dict_row（列名见 :func:`build_weekly_decision` 的 SQL）。
    所有日期字段在输出中转为 ISO 字符串，便于直接写入 jsonb 与 API 响应。
    """
    result = row["result"] if isinstance(row["result"], dict) else dict(row["result"])
    edition_code = row["edition_code"]
    lead_weeks = int(row["lead_weeks"])
    coverage_weeks = int(row["coverage_weeks"])
    planning_weeks = int(result.get("planning_weeks") or (lead_weeks + coverage_weeks))
    weekly_rate = float(result["weekly_rate"])
    on_hand = int(row["on_hand"])

    def shortage_at(horizon_weeks: int) -> int:
        return max(0, math.ceil(weekly_rate * horizon_weeks) - on_hand)

    current_shortage = int(result.get("unmet_copies") or shortage_at(planning_weeks))
    late_planning_weeks = planning_weeks + 1
    late_shortage = shortage_at(late_planning_weeks)
    # 晚一周交货：需求覆盖时钟多一周；增量即多缺册数（不为负）。
    delay_extra = max(0, late_shortage - current_shortage)

    rights_until = row["rights_until"]
    this_week_delivery = press_day + lead_weeks * WEEK
    next_week_delivery = press_day + (lead_weeks + 1) * WEEK
    deliverable_this_week = this_week_delivery <= rights_until
    only_this_week = deliverable_this_week and next_week_delivery > rights_until

    return {
        "edition_code": edition_code,
        "series_title": row["series_title"],
        "volume_number": int(row["volume_number"]),
        "edition_tag": row["edition_tag"],
        "rights_ref": row["rights_ref"],
        "rights_until": _iso(rights_until),
        "forecast_code": str(row["forecast_code"]),
        "start_week": _iso(row["start_week"]),
        "end_week": _iso(row["end_week"]),
        "coverage_weeks": coverage_weeks,
        "weekly_rate": weekly_rate,
        "lead_weeks": lead_weeks,
        "planning_weeks": planning_weeks,
        "on_hand": on_hand,
        "minimum_print": int(row["minimum_print"]),
        "pack_size": int(row["pack_size"]),
        "press_day": press_day.isoformat(),
        "current_demand": int(result.get("projected_demand") or math.ceil(weekly_rate * planning_weeks)),
        "current_shortage": current_shortage,
        "late_planning_weeks": late_planning_weeks,
        "late_demand": math.ceil(weekly_rate * late_planning_weeks),
        "late_shortage": late_shortage,
        "delay_extra_shortage": delay_extra,
        "this_week_delivery": this_week_delivery.isoformat(),
        "next_week_delivery": next_week_delivery.isoformat(),
        "deliverable_this_week": bool(deliverable_this_week),
        "only_this_week": bool(only_this_week),
        "rank": None,
        "selected": False,
        "disposition": None,
        "message": None,
    }


def _disposition_message(c: dict[str, Any], selected: dict[str, Any] | None) -> str:
    label = volume_label(c)
    extra = c["delay_extra_shortage"]
    if selected is not None and c["edition_code"] == selected["edition_code"]:
        urgent = (
            " 该卷若再顺延一周，预计交货 "
            f"{c['next_week_delivery']} 已晚于授权到期日 {c['rights_until']}，本周是唯一可签窗口。"
            if c["only_this_week"]
            else ""
        )
        return (
            f"选中 {label}：周需求预测 {c['weekly_rate']:.4g} 册/有效周、库存 {c['on_hand']} 册、"
            f"交期 {c['lead_weeks']} 周；本周交货短缺 {c['current_shortage']} 册，"
            f"晚一周交货将短缺 {c['late_shortage']} 册、多缺 {extra} 册，缺册增量为候选最大。{urgent}"
        )
    if not c["deliverable_this_week"]:
        return (
            f"未排 {label}：本周开机按 {c['lead_weeks']} 周交期预计 {c['this_week_delivery']} 交货，"
            f"晚于授权到期日 {c['rights_until']}，按“交货晚于授权到期日的卷不排”不予排印。"
        )
    if c["only_this_week"]:
        return (
            f"未选 {label}：它只剩本周可印——若顺延一周开机，预计 {c['next_week_delivery']} 交货，"
            f"晚于授权到期日 {c['rights_until']}，错过本周即赶不上版权期限，本期重印无法再排；"
            f"其晚一周缺册增量为 {extra} 册。"
        )
    return (
        f"顺延 {label} 至下一周批次：本周批次名额让给缺册增量更大的卷；"
        f"若晚一周交货将多缺 {extra} 册（本周短缺 {c['current_shortage']} 册、顺延短缺 "
        f"{c['late_shortage']} 册），该增量并入下周测算。"
    )


def arbitrate(candidates: list[dict[str, Any]], week_start: date, press_day: date | None = None) -> dict[str, Any]:
    """按裁决规则对候选指标排序并生成决策单。纯函数，便于单测。"""
    press_day = press_day or week_start
    ws = week_start.isoformat() if isinstance(week_start, date) else str(week_start)
    pd = press_day.isoformat() if isinstance(press_day, date) else str(press_day)

    deliverable: list[dict[str, Any]] = []
    excluded: list[dict[str, Any]] = []
    for c in candidates:
        c.setdefault("week_start", ws)
        c["week_start"] = ws
        if c["deliverable_this_week"]:
            deliverable.append(c)
        else:
            excluded.append(c)

    # 主排序：缺册增量降序；并列时只剩本周可印者优先；再按卷号保证确定性。
    deliverable.sort(
        key=lambda c: (
            -int(c["delay_extra_shortage"]),
            0 if c["only_this_week"] else 1,
            c["edition_code"],
        )
    )
    for rank, c in enumerate(deliverable, start=1):
        c["rank"] = rank

    selected = deliverable[0] if deliverable else None
    if selected is not None:
        selected["selected"] = True
        selected["disposition"] = "selected"
        selected["message"] = _disposition_message(selected, selected)
    for c in deliverable[1:]:
        c["selected"] = False
        c["disposition"] = "blocked_rights" if c["only_this_week"] else "deferred_next_week"
        c["message"] = _disposition_message(c, selected)
    for c in excluded:
        c["rank"] = None
        c["selected"] = False
        c["disposition"] = "excluded_rights"
        c["message"] = _disposition_message(c, None)

    ordered = deliverable + excluded
    summary_parts = [f"本周 {ws} 印厂只接一卷重印，仲裁结果："]
    if selected is not None:
        summary_parts.append(_disposition_message(selected, selected))
    else:
        summary_parts.append("所有已测算卷本周预计交货均晚于授权到期日，本周不签任何批次。")
    for c in ordered:
        if selected is not None and c["edition_code"] == selected["edition_code"]:
            continue
        summary_parts.append(c["message"])

    return {
        "rule": RULE_VERSION,
        "week_start": ws,
        "press_day": pd,
        "weekly_capacity": 1,
        "candidate_count": len(candidates),
        "selected_edition_code": selected["edition_code"] if selected else None,
        "selected_forecast_code": selected["forecast_code"] if selected else None,
        "selected": selected,
        "candidates": ordered,
        "summary": " ".join(summary_parts),
    }


_CANDIDATE_SQL = """
SELECT f.forecast_code, f.edition_code, f.start_week, f.end_week,
       f.coverage_weeks, f.result,
       e.series_title, e.volume_number, e.edition_tag, e.rights_ref,
       e.rights_until, e.on_hand, e.minimum_print, e.pack_size, e.lead_weeks
FROM print_forecasts f
JOIN comic_editions e ON e.edition_code = f.edition_code
WHERE f.status = 'ready'
  AND f.result IS NOT NULL
  AND NOT EXISTS (SELECT 1 FROM press_orders po WHERE po.forecast_code = f.forecast_code)
  AND f.end_week + INTERVAL '7 days' <= %s
ORDER BY f.end_week, f.edition_code
"""


def build_weekly_decision(conn: Any, week_start: date, press_day: date | None = None) -> dict[str, Any]:
    """从数据库汇总本周全部已测算卷并产出仲裁决策单。"""
    press_day = press_day or week_start
    rows = conn.execute(_CANDIDATE_SQL, (week_start,)).fetchall()
    candidates = [candidate_metrics(row, press_day) for row in rows]
    return arbitrate(candidates, week_start, press_day)
