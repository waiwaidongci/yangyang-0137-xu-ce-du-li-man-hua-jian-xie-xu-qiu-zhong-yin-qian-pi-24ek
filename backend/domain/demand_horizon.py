import math

from domain.sales_calendar import WEEK
from domain.sba_model import intermittent_rate


def build_reprint_guidance(edition, dataset, end_week, coverage_weeks):
    model = intermittent_rate(dataset["sales"])
    horizon = edition["lead_weeks"] + coverage_weeks
    expected = math.ceil(model["weekly_rate"] * horizon)
    unmet = max(0, expected - edition["on_hand"])
    pack = edition["pack_size"]
    quantity = math.ceil(max(unmet, edition["minimum_print"]) / pack) * pack if unmet else 0
    earliest = end_week + WEEK
    return {
        "edition_code": edition["edition_code"],
        "observed_week_count": len(dataset["sales"]),
        "censored_weeks": dataset["censored_weeks"],
        "outlet_count": dataset["outlet_count"],
        "positive_week_count": sum(n > 0 for n in dataset["sales"]),
        "model": "croston_sba",
        **model,
        "planning_weeks": horizon,
        "projected_demand": expected,
        "unmet_copies": unmet,
        "proposed_copies": quantity,
        "first_press_day": earliest.isoformat(),
        "minimum_delivery_day": (earliest + edition["lead_weeks"] * WEEK).isoformat(),
    }
