"""Run with: streamlit run app.py"""
import streamlit as st

from ride_data import CACHE, META, load, prepare, TRIP_URL, ZONE_URL
import ride_pages

st.set_page_config(
    page_title="NYC Ride-Hail Wait Time Explorer",
    layout="wide", initial_sidebar_state="expanded",
)

PAGES = {
    "Overview": ride_pages.overview,
    "Hotspots": ride_pages.hotspots,
    "Segments": ride_pages.segments,
    "Rider friction": ride_pages.friction,
    "Opportunity sizing": ride_pages.opportunity,
    "Recommendation": ride_pages.recommendation,
}

with st.sidebar:
    st.title("NYC wait explorer")
    st.caption("RIDER EXPERIENCE / PM CASE STUDY")
    page = st.radio("Explore the analysis", list(PAGES), label_visibility="collapsed")
    st.divider()
    st.markdown("**January 2025**  \nUber · HV0003  \nNYC TLC completed trips")
    st.caption("Long wait ≠ observed cancellation.")
    st.link_button("TLC trip data · Parquet", TRIP_URL)
    st.link_button("Taxi zone lookup · CSV", ZONE_URL)


@st.cache_resource(show_spinner=False)
def get_data():
    # Shared read-only frame: pages make copies before adding columns.
    return load()


try:
    if not CACHE.exists() or not META.exists():
        st.title("Preparing the January 2025 TLC dataset")
        st.write("The first run downloads the full public monthly Parquet file, reads "
                 "only the requested columns, and caches a reproducible Uber sample. "
                 "This can take a few minutes; subsequent visits use the local cache.")
        with st.status("Preparing real trip data…", expanded=True) as status:
            message = st.empty()
            prepare(progress=message.write)
            status.update(label="Dataset ready", state="complete", expanded=False)
        st.rerun()
    with st.spinner("Loading the cached Uber sample…"):
        data, metadata = get_data()
except Exception as exc:
    st.error("The TLC dataset could not be prepared. No synthetic data has been substituted.")
    st.exception(exc)
    if st.button("Retry data preparation"):
        st.rerun()
    st.stop()

PAGES[page](data, metadata)
st.divider()
st.caption(f"Source: NYC Taxi & Limousine Commission · January 2025 · "
           f"{len(data):,} cleaned completed Uber trips · Random seed 42 · "
           "Estimates refer to the sample unless labeled one-month extrapolation.")
