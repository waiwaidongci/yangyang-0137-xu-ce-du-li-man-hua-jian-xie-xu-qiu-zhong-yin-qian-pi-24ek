def intermittent_rate(sales, alpha=0.2):
    demand_level = interval_level = None
    interval = 0
    for units in sales:
        interval += 1
        if units <= 0:
            continue
        if demand_level is None:
            demand_level, interval_level = float(units), float(interval)
        else:
            demand_level += alpha * (units - demand_level)
            interval_level += alpha * (interval - interval_level)
        interval = 0

    return {
        "weekly_rate": (1 - alpha / 2) * demand_level / interval_level,
        "positive_size": demand_level,
        "interarrival_weeks": interval_level,
        "alpha": alpha,
    }
