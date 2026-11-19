"""The six case-study pages."""
import numpy as np
import pandas as pd
import streamlit as st

from ride_charts import distribution, heatmap, segment
from ride_data import DAYS, zone_summary, ensure_month_totals
from ride_analysis import (
    without_new_year, cell_medians, hotspot_takeaway,
    friction_takeaway, wait_pattern, opportunity_values,
)


def overview(df, meta):
    st.title("NYC Ride-Hail Wait Time Explorer")
    st.write("Where do long pickup waits create the greatest rider risk?")
    st.caption("PM CASE STUDY  /  UBER  /  JANUARY 2025  /  NYC TLC")
    st.warning(
        "**Long waits are a proxy for cancellation risk, not observed cancellations.** "
        "This dataset contains only completed trips. It cannot tell us how many riders "
        "cancelled, switched services, or never requested a ride."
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
    data = df if borough == "All boroughs" else df.loc[df.borough.eq(borough)]
    st.subheader("Median rider wait by day and hour")
    # Preserve the setting independently of Streamlit's page-widget cleanup.
    st.session_state["_holiday_checkbox"] = st.session_state.get("exclude_new_year", True)
    def remember_holiday():
        st.session_state["exclude_new_year"] = st.session_state["_holiday_checkbox"]
    exclude = st.checkbox("Exclude New Year's Day (Jan 1)", key="_holiday_checkbox",
                          on_change=remember_holiday)
    filtered = without_new_year(data, exclude)
    matrix, counts = cell_medians(filtered, "day_of_week", "rider_wait_min", DAYS)
    heatmap(matrix, "Minutes", hotspot_takeaway(filtered, matrix, exclude), counts)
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
    zone_data = data
    if airport_filter == "Airports only":
        zone_data = data.loc[data.is_airport]
    elif airport_filter == "Excluding airports":
        zone_data = data.loc[~data.is_airport]
    zones = zone_summary(zone_data).head(15)
    if zones.empty:
        st.info("No pickup zone meets the 2,000-trip minimum in this selection.")
        return
    table = zones[["zone", "borough", "trips", "median_wait", "long_wait_pct"]].rename(
        columns={"zone": "Pickup zone", "borough": "Borough", "trips": "Trips",
                 "median_wait": "Median wait (min)", "long_wait_pct": "Wait >8 min (%)"})
    st.dataframe(table, hide_index=True, use_container_width=True,
                 column_config={
                     "Median wait (min)": st.column_config.NumberColumn(format="%.2f"),
                     "Wait >8 min (%)": st.column_config.NumberColumn(format="%.1f%%"),
                 })
    st.download_button("Download hotspot table", table.to_csv(index=False),
                       "nyc_wait_hotspots.csv", "text/csv")


def segments(df, _meta):
    st.title("Segments")
    st.write("Compare long-wait exposure across pickup contexts and trip types.")
    data = df.copy()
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
        b.metric("Estimated lost completions", f"{lost:,.0f}")
        a.metric("Estimated revenue at risk", f"${lost * fare:,.0f}")
        b.metric("Estimated recoverable completions", f"{recovered:,.0f}")
        st.metric("Estimated recoverable base-fare value", f"${recovered * fare:,.0f}")
        st.caption("“Revenue at risk” uses gross base passenger fare as requested; it is "
                   "not platform net revenue. Estimated counts may be fractional "
                   "internally and are rounded for display.")
        if not affected:
            st.caption("No trips exceed this threshold. At-risk and recoverable values "
                       "are zero; an affected-trip average fare is not available.")
    total = ensure_month_totals()["total_cleaned_uber_trips"]
    scale = total / len(df)
    st.subheader("Scaled to full month")
    st.caption(f"One-month extrapolation · January 2025 only · {total:,} cleaned Uber "
               f"trips ÷ {len(df):,} cleaned sample trips = {scale:.4f}×. "
               "Assumes sample rates and affected-trip fares represent the cleaned month; "
               "not observed cancellations or a forecast for other months.")
    a, b, c = st.columns(3)
    a.metric("Trips affected · full month", f"{affected * scale:,.0f}")
    b.metric("Estimated lost completions · full month", f"{lost * scale:,.0f}")
    c.metric("Estimated revenue at risk · full month", f"${values['risk'] * scale:,.0f}")
    a.metric("Recoverable completions · full month", f"{recovered * scale:,.0f}")
    b.metric("Recoverable base-fare value · full month",
             f"${values['recoverable_value'] * scale:,.0f}")
    with st.expander("Show the calculation", expanded=True):
        st.write(f"Trips affected = count(wait > {threshold} min) = **{affected:,}**")
        st.write(f"Estimated lost completions = N × c / (1 − c) = "
                 f"{affected:,} × {cancel:.0%} / (1 − {cancel:.0%}) = **{lost:,.1f}**")
        st.caption("Completed affected trips N represent the (1 − c) share who did not "
                   "cancel. This assumes the hypothetical cancelled requests have the "
                   "same exposure and fare mix as completed affected trips.")
        st.write(f"Revenue at risk = {lost:,.1f} × ${fare:.2f} average base fare "
                 "of affected trips "
                 f"= **${lost * fare:,.2f}**")
        st.write(f"Recoverable completions = {lost:,.1f} × {recovery:.0%} "
                 f"= **{recovered:,.1f}**")
        st.caption("Changing the recovery assumption changes recoverable value, not "
                   "the pre-fix revenue-at-risk estimate.")
        st.write(f"Full-month outputs = sample outputs × {total:,} / {len(df):,} "
                 f"= sample outputs × **{scale:.4f}**.")


def recommendation(df, _meta):
    st.title("Recommendation")
    st.write("Test a scheduled-ride nudge in persistently high-wait pickup windows.")
    st.subheader("Problem")
    st.write("Long pickup waits may push riders to abandon a request or choose another "
             "mode. Completed-trip records reveal exposure to long waits, not lost "
             "riders; treat this as prioritization evidence, not proof of churn.")
    st.subheader("Key finding · live from this sample")
    st.write(f"- **{df.long_wait.mean():.1%}** of completed Uber trips waited more than "
             f"8 minutes; the overall median was **{df.rider_wait_min.median():.2f} minutes**.")
    zones = zone_summary(df)
    if not zones.empty:
        worst = zones.iloc[0]
        st.write(f"- **{worst.zone}** had the highest long-wait share among zones with "
                 f"≥2,000 sampled trips: **{worst.long_wait_pct:.1f}%** "
                 f"across **{int(worst.trips):,} trips**.")
    exclude = st.session_state.get("exclude_new_year", True)
    window_data = without_new_year(df, exclude)
    windows = window_data.groupby(
        ["zone", "day_of_week", "hour"], observed=True
    ).agg(trips=("long_wait", "size"), median_wait=("rider_wait_min", "median"),
          long_wait_pct=("long_wait", "mean")).reset_index()
    windows = windows.loc[windows.trips.ge(100)].sort_values(
        ["long_wait_pct", "trips"], ascending=False
    )
    if not windows.empty:
        window = windows.iloc[0]
        st.write(f"- A candidate high-risk window is **{window.zone}, "
                 f"{window.day_of_week} {int(window.hour):02d}:00–"
                 f"{(int(window.hour) + 1) % 24:02d}:00**: "
                 f"**{window.long_wait_pct:.1%}** waited >8 minutes "
                 f"({int(window.trips):,} trips; minimum 100 per window).")
    st.caption("Zone-hour windows: Jan 1 excluded." if exclude
               else "Zone-hour windows: Jan 1 included, as selected on Hotspots.")
    non_airport_zones = zone_summary(df.loc[~df.is_airport]).head(3)
    if not non_airport_zones.empty:
        st.write("- **Top 3 non-airport pickup zones** (minimum 2,000 sampled trips each): "
                 + "; ".join(f"**{row.zone}** ({row.long_wait_pct:.1f}% wait >8 min)"
                             for row in non_airport_zones.itertuples()) + ".")
    st.write("- **Weekday timing pattern (Jan 1 excluded):** "
             + wait_pattern(without_new_year(df)))
    shares = df.groupby("is_airport", observed=True).long_wait.mean()
    airport_text = f"{shares[True]:.1%}" if True in shares.index else "unavailable"
    non_airport_text = f"{shares[False]:.1%}" if False in shares.index else "unavailable"
    st.write(f"- **Airport vs non-airport long-wait share:** {airport_text} vs "
             f"{non_airport_text}, respectively (full cleaned sample).")
    st.subheader("Recommended lever")
    st.write("Target non-airport zones and rides requested ahead of time: show a "
             "scheduled-ride nudge when predicted wait is high in the worst non-airport "
             "zone/hour windows for riders planning a future departure. "
             "Explain timing and any price difference clearly; preserve an obvious "
             "ride-now choice. Historical aggregates identify candidate windows, not "
             "a production ETA model. Validate predicted waits and scheduling supply "
             "before triggering the nudge; scheduling is not a wait-time guarantee.")
    st.write("Airport pickups are a separate problem: riders commonly request after "
             "landing. Flight-linked Reserve or pickup-zone ETA improvements are "
             "follow-ups, not part of this non-airport nudge test.")
    st.subheader("Why not the alternatives")
    st.markdown(
        "- **Wait guarantee:** compensation can create cost and expectation risk "
        "without increasing supply or reducing actual waits.\n"
        "- **Driver incentives:** may improve supply but introduce recurring subsidy "
        "cost and shift drivers out of neighboring zones. Keep as a fallback if "
        "the experiment shows a supply constraint that scheduling cannot address."
    )
    st.subheader("Primary metric")
    st.write("Incremental completed trips per eligible rider intent over a fixed "
             "24-hour horizon (scheduled plus immediate), measured against control. "
             "Count by original intent and deduplicate to avoid calling shifted "
             "ride timing an incremental completion.")
    st.subheader("Guardrails")
    st.write("Monitor rider cancellation rate using request logs, p50/p90 actual wait, "
             "scheduled-trip fulfillment, rider price, contribution margin, driver "
             "earnings/utilization, support contacts, and wait-time spillovers into "
             "neighboring zones. Check accessibility and borough-level equity.")
    st.subheader("Experiment design")
    st.write("Randomization unit: matched non-airport pickup-zone clusters (geo-based). "
             "Test duration: four full weeks, covering four weekday/weekend cycles. "
             "Assumed minimum detectable effect: a 2% relative increase in incremental "
             "completed trips per eligible intent; this is a planning assumption, not "
             "a power calculation. Confirm cluster-level power before launch and "
             "extend the planned duration before starting if needed. "
             "Match pickup-zone clusters on baseline "
             "volume, wait distribution, airport mix, and time of day, then randomize "
             "clusters to nudge or control for the same calendar period. Use boundary "
             "buffers and track cross-zone driver movement. Rider-level tests suffer "
             "marketplace spillover because both groups share driver supply.")
    st.write("Primary metric: completed trips per eligible rider intent over 24 hours, "
             "including scheduled and immediate trips without double-counting. "
             "Guardrails: rider cancellations, p50/p90 actual wait, scheduled fulfillment, "
             "price and contribution margin, driver earnings/utilization, support "
             "contacts, neighboring-zone spillovers, accessibility, and borough equity.")
    st.write("Instrument eligible intents, quoted ETAs, exposures, acceptances, "
             "scheduled requests, cancellations, fulfillment, and fares. Pre-register "
             "the estimand, guardrail stop rules, horizon, and minimum detectable "
             "effect; power the test using cluster-level variation. Analyze "
             "intent-to-treat with cluster-robust uncertainty. Run through complete "
             "weekday/weekend cycles, not until a significance threshold is reached.")
    st.caption("Decision: expand only if incremental completions improve without "
               "material guardrail harm. This dataset cannot supply experimental "
               "lift, true cancellation rates, or a powered sample-size estimate.")
    st.subheader("What this data cannot tell us")
    st.write("There are no observed cancellations or app-quoted ETAs. This is one month "
             "only—January, in winter, including a holiday. Supply shortage cannot be "
             "separated from demand surge using these records. Results come from a "
             "1M-trip random sample before the wait-quality filter, not a census; "
             "monthly opportunity results are explicitly labeled extrapolations.")
