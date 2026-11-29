"""Small Plotly charts: aggregate before sending data to the browser."""
import numpy as np
import plotly.graph_objects as go
import streamlit as st

PRIMARY = "#61A9BD"
SECONDARY = "#E98E2E"
PALETTE = [PRIMARY, "#CED14E", "#44986D", "#DD83C9", "#1F74AD", SECONDARY]


def show(fig, takeaway):
    fig.update_layout(
        template="plotly_white", height=380,
        margin=dict(l=10, r=20, t=30, b=30),
        font=dict(size=13), colorway=PALETTE,
    )
    st.plotly_chart(fig, width="stretch", config={"displaylogo": False})
    st.caption(f"Takeaway: {takeaway}")


def distribution(frame):
    if frame.empty:
        fig = go.Figure()
        fig.update_layout(xaxis_title="Rider wait (minutes)", yaxis_title="Completed trips")
        show(fig, "No completed trips remain in the selected scope.")
        st.caption("No trips are drawn; all metrics are unavailable for this scope.")
        return
    counts, edges = np.histogram(
        frame.loc[frame.rider_wait_min.le(20), "rider_wait_min"], bins=np.arange(0, 21)
    )
    fig = go.Figure(go.Bar(
        x=edges[:-1] + .5, y=counts, width=.94, marker_color=PRIMARY,
        customdata=np.stack([edges[:-1], edges[1:]], axis=1),
        hovertemplate="%{customdata[0]}–%{customdata[1]} min<br>%{y:,} trips<extra></extra>",
    ))
    fig.add_vline(x=8, line_dash="dash", line_color=SECONDARY,
                  annotation_text="8-minute proxy threshold")
    fig.update_layout(xaxis_title="Rider wait (minutes)", yaxis_title="Completed trips")
    fig.update_xaxes(range=[0, 20])
    fig.update_yaxes(rangemode="tozero")
    show(fig, f"{frame.long_wait.mean():.1%} of completed trips waited more than 8 minutes; "
         f"the median was {frame.rider_wait_min.median():.1f} minutes.")
    st.caption(f"{int(frame.rider_wait_min.gt(20).sum()):,} trips waiting over 20 minutes "
               "are not drawn; they remain in all analysis metrics.")


def heatmap(matrix, unit, takeaway, counts=None):
    value_label = "Share" if unit == "Percent" else "Median"
    if unit == "Percent":
        hover_value = "%{z:.2f}%"
    else:
        hover_value = "%{z:.2f} min"
    fig = go.Figure(go.Heatmap(
        z=matrix.to_numpy(dtype=float), x=list(matrix.columns), y=list(matrix.index),
        colorscale=[[0, "#EAF4F6"], [.5, PRIMARY], [1, "#154C75"]],
        colorbar=dict(title=unit), hoverongaps=False,
        customdata=counts.to_numpy() if counts is not None else None,
        hovertemplate=(f"%{{y}} · %{{x}}:00<br>{value_label}: {hover_value}"
                       + ("<br>Trips: %{customdata:,.0f}" if counts is not None else "")
                       + "<extra></extra>"),
    ))
    fig.update_layout(xaxis_title="Request hour · NYC local time", yaxis_title=None)
    fig.update_xaxes(tickmode="array", tickvals=list(range(0, 24, 2)))
    fig.update_yaxes(autorange="reversed")
    show(fig, takeaway)


def segment(frame, column, title):
    st.subheader(title)
    grouped_frame = frame
    if column == "borough":
        grouped_frame = frame.loc[frame.borough.ne("Unknown")]
    grouped = grouped_frame.groupby(column, observed=True).agg(
        pct=("long_wait", "mean"), trips=("long_wait", "size")
    ).reset_index()
    if grouped.empty:
        st.info("No completed trips remain in this selection.")
        return
    grouped["pct"] *= 100
    fig = go.Figure(go.Bar(
        x=grouped[column].astype(str), y=grouped.pct, marker_color=PRIMARY,
        text=grouped.pct.map(lambda x: f"{x:.1f}%"), textposition="outside",
        customdata=grouped.trips,
        hovertemplate="%{x}<br>%{y:.2f}% waited >8 min<br>%{customdata:,} trips<extra></extra>",
    ))
    fig.update_layout(yaxis_title="Completed trips with wait >8 min (%)", xaxis_title=None)
    fig.update_yaxes(range=[0, max(5, grouped.pct.max() * 1.25)])
    worst = grouped.loc[grouped.pct.idxmax()]
    show(fig, f"{worst[column]} had the highest long-wait share at {worst.pct:.1f}% "
         f"across {int(worst.trips):,} sampled trips. Differences are descriptive, not causal.")
