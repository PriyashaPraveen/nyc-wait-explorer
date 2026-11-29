"""Shared calculations for the targeted case-study corrections."""
import numpy as np
from ride_data import zone_summary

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


def cell_values(frame, row, value, statistic="median", rows=None):
    """Aggregate heatmap cells after applying the 200-trip minimum mask."""
    if statistic == "long_wait_pct":
        grouped = frame.groupby([row, "hour"], observed=True)[value].agg(
            ["mean", "size"]
        )
        values = grouped["mean"].unstack("hour").reindex(columns=range(24)) * 100
    else:
        grouped = frame.groupby([row, "hour"], observed=True)[value].agg(
            ["median", "size"]
        )
        values = grouped["median"].unstack("hour").reindex(columns=range(24))
    counts = grouped["size"].unstack("hour").reindex(columns=range(24)).fillna(0)
    if rows is not None:
        values = values.reindex(index=rows)
        counts = counts.reindex(index=rows).fillna(0)
    return values.where(counts.ge(MIN_CELL_TRIPS)), counts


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
    fare_available = bool(n and np.isfinite(fare))
    if not fare_available:
        fare = 0.0
    lost = n * cancel / (1 - cancel)
    return {
        "affected": n, "fare": fare, "lost": lost,
        "recovered": lost * recovery, "risk": lost * fare,
        "recoverable_value": lost * recovery * fare,
        "fare_available": fare_available,
    }


def opportunity_sensitivity(frame, thresholds, cancellation_rates, recovery_rates):
    """Build scoped threshold/cancellation/recovery scenarios."""
    rows = []
    for threshold in thresholds:
        affected = frame.loc[frame.rider_wait_min.gt(threshold)]
        count = len(affected)
        fare = float(affected.base_passenger_fare.mean()) if count else 0.0
        fare_available = bool(count and np.isfinite(fare))
        if not fare_available:
            fare = 0.0
        for cancellation in cancellation_rates:
            if not 0 <= cancellation < 1:
                raise ValueError("The cancellation assumption must be below 100%.")
            lost = count * cancellation / (1 - cancellation)
            row = {
                "Wait threshold (min)": threshold,
                "Cancellation assumption": f"{cancellation:.0%}",
                "Trips affected": count,
                "Fare available": fare_available,
            }
            for recovery in recovery_rates:
                row[f"{recovery:.0%} recovery"] = (
                    lost * recovery * fare if fare_available else 0.0
                )
            rows.append(row)
    return rows


def non_airport_reliability(frame, minimum=2000):
    """Dynamic, trip-weighted non-airport reliability evidence."""
    non_airport = frame.loc[~frame.is_airport]
    eligible = zone_summary(non_airport, minimum=minimum).head(3)
    baseline = float(non_airport.long_wait.mean()) if len(non_airport) else 0.0
    top_zones = [
        {
            "zone": str(row.zone),
            "trips": int(row.trips),
            "long_wait_pct": float(row.long_wait_pct) / 100,
        }
        for row in eligible.itertuples()
    ]
    valid = frame.loc[
        frame.pickup_delay_min.ge(0) & frame.pickup_delay_min.notna()
    ]
    valid_non_airport = valid.loc[~valid.is_airport]
    return {
        "trips": len(non_airport),
        "baseline": baseline,
        "median_wait": (
            float(non_airport.rider_wait_min.median()) if len(non_airport) else np.nan
        ),
        "arrival_pickup_median": (
            float(valid_non_airport.pickup_delay_min.median())
            if len(valid_non_airport) else np.nan
        ),
        "top_zones": top_zones,
    }


def recommendation_windows(frame, minimum_zone_trips=2000, minimum_window_trips=100):
    """Rank non-airport zone-hour windows after both eligibility masks."""
    eligible_zones = zone_summary(frame, minimum=minimum_zone_trips)["zone"].unique()
    eligible = frame.loc[frame.zone.isin(eligible_zones)]
    windows = eligible.groupby(
        ["zone", "day_of_week", "hour"], observed=True
    ).agg(
        trips=("long_wait", "size"),
        median_wait=("rider_wait_min", "median"),
        long_wait_pct=("long_wait", "mean"),
    ).reset_index()
    return windows.loc[windows.trips.ge(minimum_window_trips)].sort_values(
        ["long_wait_pct", "trips"], ascending=False
    )
