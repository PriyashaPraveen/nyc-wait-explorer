"""Shared calculations for the targeted case-study corrections."""
import numpy as np

MIN_CELL_TRIPS = 200


def without_new_year(frame, exclude=True):
    if not exclude:
        return frame
    return frame.loc[frame.request_datetime.dt.strftime("%Y-%m-%d").ne("2025-01-01")]


def cell_medians(frame, row, value, rows=None):
    grouped = frame.groupby([row, "hour"], observed=True)[value].agg(["median", "size"])
    medians = grouped["median"].unstack("hour").reindex(columns=range(24))
    counts = grouped["size"].unstack("hour").reindex(columns=range(24)).fillna(0)
    if rows is not None:
        medians = medians.reindex(index=rows)
        counts = counts.reindex(index=rows).fillna(0)
    return medians.where(counts.ge(MIN_CELL_TRIPS)), counts


def wait_pattern(frame):
    """Disjoint time windows on Monday–Friday, calculated from trip-level waits."""
    weekday = frame.loc[frame.request_datetime.dt.dayofweek.lt(5)]
    windows = [
        ("overnight 00:00–06:00", 0, 6),
        ("06:00 weekday hour", 6, 7),
        ("07:00 weekday hour", 7, 8),
        ("morning 08:00–12:00", 8, 12),
        ("midday 12:00–18:00", 12, 18),
        ("evening 18:00–24:00", 18, 24),
    ]
    values = {}
    for label, start, end in windows:
        waits = weekday.loc[weekday.hour.ge(start) & weekday.hour.lt(end), "rider_wait_min"]
        if len(waits) >= MIN_CELL_TRIPS:
            values[label] = float(waits.median())
    if not values:
        return "No weekday hour range has at least 200 trips."
    high, low = max(values, key=values.get), min(values, key=values.get)
    comparison = "; ".join(
        f"{label}: {values[label]:.2f} min"
        for label in ["overnight 00:00–06:00", "07:00 weekday hour", "midday 12:00–18:00"]
        if label in values
    )
    return (f"Among weekday ranges, {high} has the highest median ({values[high]:.2f} min) "
            f"and {low} the lowest ({values[low]:.2f} min). {comparison}.")


def hotspot_takeaway(frame, medians, exclude):
    top = medians.stack().nlargest(3)
    prefix = "Jan 1 excluded. " if exclude else "Jan 1 included. "
    if top.empty:
        return prefix + "No day-hour cell meets the 200-trip minimum."
    leaders = "; ".join(
        f"{day} {hour:02d}:00 ({value:.2f} min)"
        for (day, hour), value in top.items()
    )
    return prefix + f"Highest valid day-hour cells: {leaders}. " + wait_pattern(frame)


def friction_takeaway(valid, medians):
    cells = medians.stack()
    if cells.empty:
        return "No borough-hour cell meets the 200-trip minimum."
    overall = valid.pickup_delay_min.median()
    spread = cells.max() - cells.min()
    if spread < 1:
        return (f"Median arrival-to-pickup delay is {overall:.2f} min and varies by only "
                f"{spread:.2f} min across boroughs and hours, so rider-side delay is not "
                "a major driver of long waits; the wait is mostly time to driver arrival.")
    borough, hour = cells.idxmax()
    return (f"Median arrival-to-pickup delay is {overall:.2f} min; valid borough-hour "
            f"medians span {spread:.2f} min. The highest valid cell is {borough} at "
            f"{hour:02d}:00 ({cells.max():.2f} min).")


def opportunity_values(frame, threshold, cancel, recovery):
    if not 0 <= cancel < 1:
        raise ValueError("The cancellation assumption must be below 100%.")
    affected = frame.loc[frame.rider_wait_min.gt(threshold)]
    n = len(affected)
    fare = float(affected.base_passenger_fare.mean()) if n else 0.0
    if not np.isfinite(fare):
        raise ValueError("Affected trips have no usable average base fare.")
    lost = n * cancel / (1 - cancel)
    return {
        "affected": n, "fare": fare, "lost": lost,
        "recovered": lost * recovery, "risk": lost * fare,
        "recoverable_value": lost * recovery * fare,
    }
