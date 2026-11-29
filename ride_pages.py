"""The six case-study pages."""
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from ride_charts import distribution, heatmap, segment
from ride_data import DAYS, zone_summary, ensure_month_totals
from ride_analysis import (
    without_new_year, cell_medians, cell_values, hotspot_takeaway,
    friction_takeaway, wait_pattern, opportunity_values,
    opportunity_sensitivity, non_airport_reliability, recommendation_windows,
)

_ride_nudge_component = components.declare_component(
    "ride_nudge_prototype",
    path=str(Path(__file__).resolve().parent / "components" / "ride_nudge"),
)

def _frame_identity(frame):
    return id(frame)


_FRAME_CACHE_HASH = {pd.DataFrame: _frame_identity}


@st.cache_data(show_spinner=False, max_entries=48, hash_funcs=_FRAME_CACHE_HASH)
def _cached_hotspot_result(borough, exclude_new_year, metric, frame):
    data = frame if borough == "All boroughs" else frame.loc[frame.borough.eq(borough)]
    filtered = without_new_year(data, exclude_new_year)
    if metric == "Wait >8 min share":
        matrix, counts = cell_values(
            filtered, "day_of_week", "long_wait",
            statistic="long_wait_pct", rows=DAYS,
        )
        unit = "Percent"
    else:
        matrix, counts = cell_values(
            filtered, "day_of_week", "rider_wait_min",
            statistic="median", rows=DAYS,
        )
        unit = "Minutes"
    return matrix, counts, unit, hotspot_takeaway(filtered, matrix, exclude_new_year)


@st.cache_data(show_spinner=False, max_entries=24, hash_funcs=_FRAME_CACHE_HASH)
def _cached_zone_ranking(borough, airport_filter, frame):
    data = frame if borough == "All boroughs" else frame.loc[frame.borough.eq(borough)]
    if airport_filter == "Airports only":
        data = data.loc[data.is_airport]
    elif airport_filter == "Excluding airports":
        data = data.loc[~data.is_airport]
    return zone_summary(data).head(15)


@st.cache_data(show_spinner=False, max_entries=4, hash_funcs=_FRAME_CACHE_HASH)
def _cached_non_airport_reliability(frame):
    return non_airport_reliability(frame)


@st.cache_data(show_spinner=False, max_entries=8, hash_funcs=_FRAME_CACHE_HASH)
def _cached_recommendation_evidence(exclude_new_year, frame):
    data = without_new_year(frame, exclude_new_year)
    data = data.loc[~data.is_airport]
    return recommendation_windows(data), wait_pattern(data)


def _prototype_state(component_value, current, zone_names):
    """Keep component output within the prototype's supported state and zones."""
    state = dict(current)
    if str(state.get("stage")) in ("1", "2", "3"):
        state["stage"] = int(state["stage"])
    else:
        state["stage"] = 1
    revision = state.get("revision", 0)
    state["revision"] = revision if isinstance(revision, int) and revision >= 0 else 0
    if not isinstance(component_value, dict):
        return state
    stage = component_value.get("stage")
    if stage in (1, 2, 3):
        state["stage"] = stage
    revision = component_value.get("revision")
    if isinstance(revision, int) and revision >= state["revision"]:
        state["revision"] = revision
    pickup = component_value.get("pickup")
    if pickup in zone_names:
        state["pickup"] = pickup
    for key in ("destination", "timing", "action", "date", "time"):
        value = component_value.get(key)
        if isinstance(value, str) and (
            key != "action" or value in ("", "scheduled", "now")
        ):
            state[key] = value[:200]
    if state.get("timing") not in ("Ride now", "Plan a future ride"):
        state["timing"] = "Ride now"
    if state.get("action") not in ("", "scheduled", "now"):
        state["action"] = ""
    return state


def overview(df, meta):
    st.title("NYC Ride-Hail Wait Time Explorer")
    st.write("Where do pickup reliability gaps concentrate in underserved, "
             "potentially thin-supply pockets?")
    st.caption("PM CASE STUDY  /  UBER  /  JANUARY 2025  /  NYC TLC")
    st.warning(
        "**Long waits indicate pickup reliability risk, not observed cancellations.** "
        "This dataset contains only completed trips; it cannot tell us how many riders "
        "cancelled or switched services."
    )
    cards = st.columns(4)
    for col, label, value in zip(cards,
        ["Trips analyzed", "Median rider wait", "Waited more than 8 min", "Average base fare"],
        [f"{len(df):,}", f"{df.rider_wait_min.median():.2f} min",
         f"{df.long_wait.mean():.1%}", f"${df.base_passenger_fare.mean():.2f}"]):
        col.metric(label, value)
    st.divider()
    st.subheader("Most riders wait a little. Some wait much longer.")
    distribution(df)
    with st.expander("Proxy limitations & methodology", expanded=True):
        st.write(
            "Completed-trip selection creates survivorship bias: the least patient riders "
            "may be absent. Waits measure request-to-driver-arrival, not app-quoted ETAs. "
            "Geography, demand, trip mix, and time can confound comparisons. No chart "
            "estimates a causal effect or a measured cancellation rate."
        )
        st.write(
            f"Read {meta['source_rows']:,} TLC records; kept Uber (HV0003) with a non-null "
            f"driver arrival ({meta['eligible_uber_rows']:,} eligible). Drew "
            f"{meta['sampled_rows']:,} rows uniformly without replacement (seed 42), then "
            f"removed {meta['removed_wait_rows']:,} rows with missing or outside-0–60-minute "
            f"rider waits. Final analysis: {len(df):,} trips."
        )
        st.caption("All times use request_datetime in NYC local time. Fare is base passenger "
                   "fare, not Uber revenue, profit, or total rider payment. Results describe "
                   "the cleaned sample; they are not scaled to all NYC trips.")


def hotspots(df, _meta):
    st.title("Hotspots")
    st.write("Find the pickup windows and zones where waits are most persistent.")
    borough = st.selectbox("Pickup borough", ["All boroughs"] + sorted(df.borough.unique()))
    st.subheader("Median rider wait by day and hour")
    # Preserve the setting independently of Streamlit's page-widget cleanup.
    st.session_state["_holiday_checkbox"] = st.session_state.get("exclude_new_year", True)
    def remember_holiday():
        st.session_state["exclude_new_year"] = st.session_state["_holiday_checkbox"]
    exclude = st.checkbox("Exclude New Year's Day (Jan 1)", key="_holiday_checkbox",
                          on_change=remember_holiday)
    metric = st.radio(
        "Heatmap metric",
        ["Median wait", "Wait >8 min share"],
        horizontal=True,
    )
    matrix, counts, unit, takeaway = _cached_hotspot_result(
        borough, exclude, metric, df
    )
    heatmap(matrix, unit, takeaway, counts)
    st.caption("Cells with fewer than 200 trips are blank. The holiday setting also "
               "applies to Recommendation zone-hour windows; the zone table below "
               "continues to use the full sample.")
    st.subheader("15 pickup zones with the highest long-wait share")
    airport_filter = st.radio(
        "Pickup zone selection", ["All zones", "Airports only", "Excluding airports"],
        horizontal=True,
    )
    st.caption("Ranked by share of completed trips with wait >8 min; at least 2,000 "
               "sampled trips per zone within the selected borough.")
    zones = _cached_zone_ranking(borough, airport_filter, df)
    if zones.empty:
        st.info("No pickup zone meets the 2,000-trip minimum in this selection.")
        return
    table = zones[["zone", "borough", "trips", "median_wait", "long_wait_pct"]].rename(
        columns={"zone": "Pickup zone", "borough": "Borough", "trips": "Trips",
                 "median_wait": "Median wait (min)", "long_wait_pct": "Wait >8 min (%)"})
    st.dataframe(table, hide_index=True, width="stretch",
                 column_config={
                     "Median wait (min)": st.column_config.NumberColumn(format="%.2f"),
                     "Wait >8 min (%)": st.column_config.NumberColumn(format="%.1f%%"),
                 })
    st.download_button("Download hotspot table", table.to_csv(index=False),
                       "nyc_wait_hotspots.csv", "text/csv")


def segments(df, _meta):
    st.title("Segments")
    st.write("Compare long-wait exposure across pickup contexts and trip types.")
    pickup_scope = st.radio(
        "Pickup scope",
        ["All pickups", "Non-airport pickups", "Airport pickups"],
        horizontal=True,
    )
    segment_columns = [
        "is_airport", "is_weekend_night", "request_datetime",
        "borough", "trip_length", "long_wait",
    ]
    if pickup_scope == "Non-airport pickups":
        data = df.loc[~df.is_airport, segment_columns].copy()
    elif pickup_scope == "Airport pickups":
        data = df.loc[df.is_airport, segment_columns].copy()
    else:
        data = df.loc[:, segment_columns].copy()
    data["Airport pickup"] = np.where(data.is_airport, "Airport", "Non-airport")
    data["Time segment"] = np.select(
        [data.is_weekend_night, data.request_datetime.dt.dayofweek.lt(5)],
        ["Weekend night", "Weekday outside weekend nights"],
        default="Other weekend hours",
    )
    st.caption("Airport = pickup zone JFK (132), LaGuardia (138), or Newark (1). "
               "Weekend nights = Friday/Saturday 20:00–24:00 plus Saturday/Sunday "
               "00:00–04:00. The remaining weekday and weekend hours are shown separately.")
    left, right = st.columns(2)
    with left:
        segment(data, "Airport pickup", "Airport vs non-airport")
        segment(data, "Time segment", "Weekdays vs weekend nights")
    with right:
        segment(data, "borough", "Pickup borough")
        segment(data, "trip_length", "Short vs long trips")
    st.caption("Distance buckets: short 0–3 miles; medium >3–10 miles; long >10 miles. "
               "Negative/missing distance is labeled unknown, not discarded.")


def friction(df, meta):
    st.title("Rider friction")
    st.write("After the driver arrives, how long until the trip actually starts?")
    st.info("Pickup delay = pickup_datetime − on_scene_datetime. It can reflect curb access, "
            "airport queues, GPS/timestamp error, or rider readiness—not just riders "
            "keeping drivers waiting.")
    valid = df.loc[df.pickup_delay_min.ge(0) & df.pickup_delay_min.notna()]
    st.caption(f"Excluded {meta['invalid_pickup_delay_rows']:,} negative or missing pickup "
               "delays from this page only. Non-negative outliers remain in the median.")
    if valid.empty:
        st.info("No valid pickup delays available.")
        return
    st.metric("Median arrival-to-pickup delay", f"{valid.pickup_delay_min.median():.2f} min")
    st.subheader("Median pickup delay by hour and borough")
    known = valid.loc[valid.borough.ne("Unknown")]
    matrix, counts = cell_medians(known, "borough", "pickup_delay_min")
    heatmap(matrix, "Minutes", friction_takeaway(valid, matrix), counts)
    st.caption("Unknown borough is excluded from the heatmap. Cells with fewer than "
               "200 trips are blank; the range uses only the remaining cell medians.")


def opportunity(df, _meta):
    st.title("Opportunity sizing")
    st.write("A transparent scenario—not a forecast of measured cancellations.")
    st.warning("These are hypothetical counterfactual losses applied to a completed-trip "
               "sample. Every trip in the source actually completed. Results do not "
               "identify observed lost trips or infer Uber's take rate.")
    source_sample_size = len(df)
    pickup_scope = st.radio(
        "Opportunity scope",
        ["All pickups", "Non-airport pickups", "Airport pickups"],
        index=1,
        horizontal=True,
    )
    if pickup_scope == "Non-airport pickups":
        df = df.loc[
            ~df.is_airport, ["rider_wait_min", "base_passenger_fare"]
        ]
    elif pickup_scope == "Airport pickups":
        df = df.loc[
            df.is_airport, ["rider_wait_min", "base_passenger_fare"]
        ]
    else:
        df = df.loc[:, ["rider_wait_min", "base_passenger_fare"]]
    left, right = st.columns([1, 2])
    with left:
        st.subheader("Scenario assumptions")
        threshold = st.slider("Assumption · Wait threshold (minutes)", 1, 60, 8, 1)
        cancel = st.slider("Assumption · Riders who would cancel above threshold (%)",
                           0, 99, 25, 1) / 100
        st.caption("Cancellation is capped at 99% because the lost-trip estimate is "
                   "undefined at 100%.")
        recovery = st.slider("Assumption · At-risk riders recoverable by the fix (%)",
                             0, 100, 30, 1) / 100
    values = opportunity_values(df, threshold, cancel, recovery)
    affected, lost, recovered, fare = (
        values["affected"], values["lost"], values["recovered"], values["fare"]
    )
    with right:
        st.subheader("Scenario results · cleaned sample only")
        a, b = st.columns(2)
        a.metric("Trips affected", f"{affected:,}")
        b.metric("Hypothetical lost completions", f"{lost:,.0f}")
        a.metric("Illustrative gross base-fare exposure",
                 f"${lost * fare:,.0f}" if values["fare_available"] else "Unavailable")
        b.metric("Estimated recoverable completions", f"{recovered:,.0f}")
        if values["fare_available"]:
            st.metric("Estimated recoverable base-fare value", f"${recovered * fare:,.0f}")
        else:
            st.metric("Estimated recoverable base-fare value", "Unavailable")
        st.caption("“Gross base-fare exposure” uses gross base passenger fare; it is "
                   "not Uber net revenue or profit. Scenario counts may be fractional "
                   "internally and are rounded for display.")
        if not affected:
            st.caption("No trips exceed this threshold. At-risk and recoverable values "
                       "are zero; an affected-trip average fare is not available.")
    total = ensure_month_totals()["total_cleaned_uber_trips"]
    scale = total / source_sample_size if source_sample_size else 0.0
    st.subheader("Scaled to full month")
    st.caption(f"One-month extrapolation · January 2025 only · {total:,} cleaned Uber "
               f"trips ÷ {source_sample_size:,} cleaned sample trips = {scale:.4f}×. "
               "Assumes sample rates and affected-trip fares represent the cleaned month; "
               "not observed cancellations or a forecast for other months.")
    a, b, c = st.columns(3)
    a.metric("Trips affected · full month", f"{affected * scale:,.0f}")
    b.metric("Hypothetical lost completions · full month", f"{lost * scale:,.0f}")
    c.metric("Illustrative gross base-fare exposure · full month",
             f"${values['risk'] * scale:,.0f}" if values["fare_available"] else "Unavailable")
    a.metric("Recoverable completions · full month", f"{recovered * scale:,.0f}")
    b.metric("Recoverable base-fare value · full month",
             f"${values['recoverable_value'] * scale:,.0f}"
             if values["fare_available"] else "Unavailable")
    st.subheader("Sensitivity · recoverable gross base-fare value")
    st.caption("Rows vary the cancellation assumption and columns vary the recovery "
               "assumption. Both assumptions remain illustrative and apply only to "
               "the currently loaded, filtered trip scope.")
    recovery_rates = tuple(dict.fromkeys((0.10, recovery, 0.50)))
    sensitivity = opportunity_sensitivity(
        df,
        thresholds=(5, 8, 10, 12),
        cancellation_rates=(0.10, 0.25, 0.40),
        recovery_rates=recovery_rates,
    )
    sensitivity_table = pd.DataFrame(sensitivity)
    recovery_columns = [f"{rate:.0%} recovery" for rate in recovery_rates]
    for column in recovery_columns:
        sensitivity_table[column] = [
            (
                "Unavailable" if row["Trips affected"] else "$0.00"
            ) if not row["Fare available"] else f"${row[column]:,.2f}"
            for _, row in sensitivity_table.iterrows()
        ]
    sensitivity_table = sensitivity_table.drop(columns="Fare available")
    st.dataframe(sensitivity_table, hide_index=True, width="stretch")
    with st.expander("Show the calculation", expanded=True):
        st.write(f"Trips affected = count(wait > {threshold} min) = **{affected:,}**")
        st.write(f"Estimated lost completions = N × c / (1 − c) = "
                 f"{affected:,} × {cancel:.0%} / (1 − {cancel:.0%}) = **{lost:,.1f}**")
        st.caption("Completed affected trips N represent the (1 − c) share who did not "
                   "cancel. This assumes the hypothetical cancelled requests have the "
                   "same exposure and fare mix as completed affected trips.")
        st.write(f"Gross base-fare exposure = {lost:,.1f} × ${fare:.2f} average base fare "
                 "of affected trips "
                 f"= **${lost * fare:,.2f}**")
        st.write(f"Recoverable completions = {lost:,.1f} × {recovery:.0%} "
                 f"= **{recovered:,.1f}**")
        st.caption("Changing the recovery assumption changes recoverable value, not "
                   "the pre-fix revenue-at-risk estimate.")
        st.write(f"Full-month outputs = sample outputs × {total:,} / "
                 f"{source_sample_size:,} "
                 f"= sample outputs × **{scale:.4f}**.")
        st.caption(f"The same uniform-sample scaling factor applies to the selected "
                   f"scope's {len(df):,} cleaned sample trips.")


def ride_nudge_prototype(reliability):
    """Lightweight, simulated three-stage rider experience."""
    st.subheader("Proposed rider experience — interactive concept")
    st.caption("Simulation only — no ride will be requested, no payment will be processed.")

    zone_choices = reliability["top_zones"]
    if not zone_choices:
        st.info("No eligible non-airport zone meets the 2,000-trip minimum.")
        return
    zone_names = [zone["zone"] for zone in zone_choices]
    if "_prototype_pickup" not in st.session_state:
        st.session_state["_prototype_pickup"] = zone_names[0]
    if "_prototype_destination" not in st.session_state:
        st.session_state["_prototype_destination"] = "Grand Central Terminal"
    if "_prototype_stage" not in st.session_state:
        st.session_state["_prototype_stage"] = 1
    if "_prototype_timing" not in st.session_state:
        st.session_state["_prototype_timing"] = "Ride now"
    if "_prototype_action" not in st.session_state:
        st.session_state["_prototype_action"] = ""
    if "_prototype_revision" not in st.session_state:
        st.session_state["_prototype_revision"] = 0

    current = {
        "stage": st.session_state["_prototype_stage"],
        "pickup": st.session_state["_prototype_pickup"],
        "destination": st.session_state["_prototype_destination"],
        "timing": st.session_state["_prototype_timing"],
        "action": st.session_state["_prototype_action"],
        "date": st.session_state.get("_prototype_date_iso", ""),
        "time": st.session_state.get("_prototype_time_iso", ""),
        "revision": st.session_state["_prototype_revision"],
    }
    if current["pickup"] not in zone_names:
        current["pickup"] = zone_names[0]
    component_args = {
        "zones": zone_names,
        "state": current,
        "analytics": {
            "baseline": float(reliability["baseline"]),
            "zones": [
                {
                    "zone": zone["zone"],
                    "long_wait_pct": float(zone["long_wait_pct"]),
                }
                for zone in zone_choices
            ],
        },
    }
    left, right = st.columns([0.9, 1.1], gap="large")
    with left:
        component_value = _ride_nudge_component(
            **component_args,
            key="ride_nudge_interactive",
            default=None,
        )
    updated = _prototype_state(component_value, current, zone_names)
    for key, session_key in (
        ("stage", "_prototype_stage"),
        ("pickup", "_prototype_pickup"),
        ("destination", "_prototype_destination"),
        ("timing", "_prototype_timing"),
        ("action", "_prototype_action"),
        ("date", "_prototype_date_iso"),
        ("time", "_prototype_time_iso"),
        ("revision", "_prototype_revision"),
    ):
        st.session_state[session_key] = updated[key]

    with right:
        selected = updated["pickup"] or zone_names[0]
        selected_zone = next(
            (zone for zone in zone_choices if zone["zone"] == selected),
            zone_choices[0],
        )
        selected_share = selected_zone["long_wait_pct"]
        baseline = reliability["baseline"]
        multiple = selected_share / baseline if baseline else 0
        st.caption("HISTORICAL ANALYTICAL CONTEXT")
        kpi_a, kpi_b = st.columns(2)
        kpi_a.metric(f"{selected} · wait >8 min", f"{selected_share:.1%}")
        kpi_b.metric("Relative to non-airport baseline", f"{multiple:.2f}×")
        st.caption(f"Trip-weighted non-airport baseline: {baseline:.1%}. "
                   "Historical share, not a live rider-facing prediction.")

        st.markdown("**Who are we targeting?**")
        st.write("Riders planning future trips in high-risk non-airport zones.")
        st.markdown("**What are we testing?**")
        st.write("A contextual scheduling nudge that may help supply operations prepare "
                 "for advance pickup demand.")
        st.markdown("**Why does it matter?**")
        st.write("Customer value is greater predictability and flexibility. Business "
                 "value may include stronger completed-trip performance and marketplace "
                 "reliability, while preserving an equally clear ride-now choice.")
        st.caption("Full treatment, outcome and guardrail details remain in "
                   "Experiment design below.")


def recommendation(df, _meta):
    st.title("Recommendation")
    st.write("Target a scheduled-ride nudge where pickup reliability is weakest.")
    st.subheader("Problem · pickup reliability")
    st.write("In underserved or potentially thin-supply pockets, persistent waits can make "
             "a pickup unreliable. Completed-trip records show exposure to those waits, "
             "not observed cancellations or causal supply shortages.")
    st.subheader("Key finding · observed in this sample")
    reliability = _cached_non_airport_reliability(df)
    baseline = reliability["baseline"]
    st.write(f"- The **trip-weighted non-airport baseline** is **{baseline:.1%}** "
             f"of **{reliability['trips']:,}** completed trips waiting more than 8 minutes.")
    if reliability["top_zones"]:
        zone_text = "; ".join(
            f"**{zone['zone']}** ({zone['long_wait_pct']:.1%} across "
            f"{zone['trips']:,} trips)"
            for zone in reliability["top_zones"]
        )
        st.write("- The three highest-risk eligible non-airport zones are " + zone_text + ".")
        ratios = [
            zone["long_wait_pct"] / baseline
            for zone in reliability["top_zones"] if baseline > 0
        ]
        if ratios:
            st.write(f"- These zones' long-wait shares are **{ratios[-1]:.2f}×–"
                     f"{ratios[0]:.2f}×** the trip-weighted non-airport baseline.")
    arrival_median = reliability["arrival_pickup_median"]
    if np.isfinite(arrival_median):
        st.write(f"- The median arrival-to-pickup delay is **{arrival_median:.2f} minutes** "
                 "for valid non-airport trips. This rider-side curb/availability delay is "
                 "small relative to request-to-arrival wait, pointing more toward "
                 "driver-arrival reliability than rider readiness.")
    exclude = st.session_state.get("exclude_new_year", True)
    windows, concentration = _cached_recommendation_evidence(exclude, df)
    if not windows.empty:
        window = windows.iloc[0]
        st.write(f"- A candidate high-risk window is **{window.zone}, "
                 f"{window.day_of_week} {int(window.hour):02d}:00–"
                 f"{(int(window.hour) + 1) % 24:02d}:00**: "
                 f"**{window.long_wait_pct:.1%}** waited >8 minutes "
                 f"({int(window.trips):,} trips; minimum 100 per window).")
    st.caption(("Zone-hour windows: Jan 1 excluded." if exclude
                else "Zone-hour windows: Jan 1 included, as selected on Hotspots.")
               + " Eligible zones require at least 2,000 completed trips.")
    st.write("- **Geographic and temporal concentration:** " + concentration)
    st.subheader("Recommended lever")
    st.write("For eligible riders planning ahead in the highest-risk non-airport "
             "zones and windows, test a scheduled-ride nudge with clear timing and "
             "price information. Preserve an obvious ride-now option.")
    st.subheader("Why this lever")
    st.markdown(
        "- **Targeted instead of citywide:** reliability gaps are concentrated in "
        "specific zones and windows, so a broad nudge may add scheduling demand "
        "where reliability is already adequate.\n"
        "- **Scheduling hypothesis:** advance requests may give supply operations "
        "more time to allocate drivers, improving pickup reliability. This is a "
        "hypothesis to test, not an established causal effect.\n"
        "- **Test before incentives:** a nudge is lower-cost and reversible. Targeted "
        "driver incentives are next only if the test shows weak fulfillment or "
        "available-supply constraints despite successful rider adoption."
    )
    ride_nudge_prototype(reliability)
    st.subheader("Experiment design")
    st.markdown(
        "- **Target users:** riders planning a future trip in eligible high-risk "
        "non-airport zone-hour clusters.\n"
        "- **Treatment and control:** treatment receives the scheduling nudge and "
        "transparent timing/price information; control receives the existing ride choice.\n"
        "- **Randomization:** matched geographic clusters assigned to treatment or "
        "control for the same calendar period. Use boundary buffers and track cross-zone "
        "driver movement.\n"
        "- **Primary metric:** incremental completed trips per eligible rider intent "
        "over a fixed, pre-registered horizon, counting scheduled and immediate trips "
        "once by original intent.\n"
        "- **Secondary metrics and guardrails:** scheduled fulfillment, p50/p90 actual "
        "wait, cancellations from request logs, rider price, contribution margin, "
        "driver earnings/utilization, support contacts, adjacent-zone spillovers, "
        "accessibility, and borough equity.\n"
        "- **Decision rule:** expand only if the primary metric improves in "
        "intent-to-treat cluster-robust analysis and no material guardrail harm occurs."
    )
    st.caption("The prior four-week duration and 2% relative MDE are planning placeholders, "
               "not statistically justified targets. Confirm cluster power and select "
               "the outcome horizon and duration from eligible-intent logs before launch.")
    st.write("Scheduled rides may differ systematically from on-demand rides, and both "
             "groups share driver supply. Comparing adopters after scheduling would "
             "introduce selection bias and marketplace spillover bias; assign and analyze "
             "at cluster level by original eligible intent.")
    st.subheader("What this data cannot tell us")
    st.write("There are no observed cancellations or app-quoted ETAs. This is one month "
             "only—January, in winter, including a holiday. Supply shortage cannot be "
             "separated from demand surge using these records. Results come from a "
             "1M-trip random sample before the wait-quality filter, not a census; "
             "monthly opportunity results are explicitly labeled extrapolations.")
