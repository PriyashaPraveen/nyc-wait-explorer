# NYC Ride-Hail Wait Time Explorer

A six-page **Python + Streamlit + Plotly** app for a PM case study about long
pickup waits on completed Uber trips in NYC, using January 2025 TLC data.

## Run

Requires Python 3.11 or newer.

```sh
pip install -r requirements.txt
streamlit run app.py --server.address 0.0.0.0 --server.port 5000
```

In Replit, run the **NYC Ride-Hail Wait Time Explorer** workflow. Its assigned
port is supplied automatically. No account, API key, or database is required.
The Python app is the running product; the unused TypeScript files in the
artifact directory are scaffolding, not a separate implementation.

### Background file watching

The managed Preview command uses Streamlit's polling watcher for the app and
its imported Python source files. It excludes generated data, Python and Node
dependencies, bytecode caches, and unrelated workspace scaffolding. Streamlit's
event-based watcher recursively watches the parent directory even for a single
source file; folder exclusions alone do not prevent that recursive inotify load.
Polling avoids it while preserving source-change detection in Preview.

The production command disables file watching entirely: deployed code does not
need hot reload. Neither setting changes data loading, caching, or the analysis.
These options are startup flags in the artifact configuration, not `st.set_option`
calls in `app.py`, so they apply before any watcher starts and work from both
Preview's artifact directory and production's project root.

To check the watcher configuration with the installed Streamlit version:

```sh
python -m unittest discover -s tests -p 'test_streamlit_watching.py' -v
```

### Publishing configuration regression check

Run from the project root (Python 3.11+, no extra test dependencies):

```sh
python -m unittest discover -s tests -p 'test_artifact_paths.py' -v
```

This reads the actual artifact TOML and checks production paths from the project
root, Preview paths from the artifact directory, and pip's project-local install
target against the Python version in `.replit`. It does not install packages,
start Streamlit, download data, or publish. Negative cases also verify that
swapped working-directory paths and unsafe installation settings are rejected.

The same command checks `.replitignore` against the five required release files:
`app.py`, `ride_data.py`, `ride_pages.py`, `ride_charts.py`, and `requirements.txt`.
Each must exist and remain included, while representative files directly inside
and nested under `generated-artifacts/raw/` must remain excluded. Offline fixtures
cover accidental broad exclusions, rule ordering, negation, and directory
boundaries. The lightweight rule matcher supports the ignore syntax used here
(including `*`, `?`, and whole-directory `**` patterns); unfamiliar syntax fails
explicitly rather than silently passing. This checks packaging policy, not an
actual published image, and never scans or opens the raw-data directory.

### Offline Python runtime smoke check

Run this separately with the same project `python` used to launch Streamlit:

```sh
python -m unittest discover -s tests -p 'test_runtime_imports.py' -v
```

Unlike the publishing configuration check, this imports the installed Streamlit,
pandas, NumPy, PyArrow (including compute and Parquet), Plotly, requests, and
filelock packages. It also imports the safe local modules `ride_data`,
`ride_charts`, and `ride_pages`, but never runs `app.py` or calls data preparation.
Each import group runs in a fresh subprocess using `sys.executable`, the inherited
project library paths, and a 45-second timeout. Successful imports report their
versions where available; failures report the module, interpreter, exit code,
and original error, including missing-package and binary-compatibility errors.
The command exits nonzero on failure and continues checking the other groups.

The check blocks network/server access and dataset-cache file access, disables
bytecode writes, and does not install packages, read/download TLC data, start
Streamlit, or publish. It needs only the standard library as its test runner,
so missing app dependencies are reported as test failures rather than preventing
test discovery. It verifies importability, not chart rendering or full runtime
API/version compatibility.

### First run and caching

The app downloads the full monthly Parquet file and zone CSV. Allow several
minutes and roughly 1 GB of free disk space for the raw file, cache, and
temporary files. Network access is needed on the first run. Errors are shown
explicitly; there is no fake/demo fallback. Optionally prepare before starting:

```sh
python ride_data.py
```

Data is stored under `generated-artifacts/`:

- `raw/`: source Parquet and taxi zone CSV (excluded from Git and publishing).
- `uber_jan2025_v1.parquet`: cleaned local sample (excluded from Git).
- `uber_jan2025_v1.json`: preparation counts and source provenance.
- `uber_jan2025_month_totals.json`: full cleaned-month population counted before
  sampling (or backfilled from the raw file without modifying an existing sample).

The cleaned cache can be bundled when publishing; if absent, it is rebuilt
on first visit. Downloads use retries, atomic completion, and an interprocess
lock. Streamlit shares the cached frame across sessions; pages do not mutate it.
Delete the two `uber_jan2025_v1` files and restart the app to regenerate the
cleaned cache. Deleting `raw/` additionally forces a fresh source download.

## Data and definitions

Sources:

- https://d37ci6vzurychx.cloudfront.net/trip-data/fhvhv_tripdata_2025-01.parquet
- https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv

PyArrow reads only `hvfhs_license_num`, `request_datetime`,
`on_scene_datetime`, `pickup_datetime`, `PULocationID`, `DOLocationID`,
`trip_miles`, and `base_passenger_fare`. A first count pass projects only
license, request, and driver-arrival timestamps to count eligible and cleaned
monthly populations. A second pass selects the sample
without loading the full month into memory.

1. Keep Uber (`HV0003`) and non-null driver-arrival timestamps.
2. Uniformly sample 1,000,000 rows **without replacement**, seed 42.
3. Compute rider wait, then remove missing, negative, or >60-minute waits.
   Therefore, the final analyzed count may be below 1,000,000.
4. Join pickup borough and zone via `PULocationID`; retain unknown zones.

Definitions:

- Rider wait = `(on_scene_datetime − request_datetime)` / 60 seconds.
- Pickup delay = `(pickup_datetime − on_scene_datetime)` / 60 seconds.
  Negative/missing pickup delays are excluded from the friction page only;
  their count is disclosed. Positive outliers remain; medians are used.
- Hour/day come from request time, in NYC local time as recorded by TLC.
- Airport means **pickup** at Newark (1), JFK (132), or LaGuardia (138).
- Weekend night means Friday/Saturday 20:00–24:00, plus Saturday/Sunday
  00:00–04:00. Friday before 04:00 is not a Friday-night session.
- Distance: short 0–3 miles, medium >3–10, long >10; missing/negative is unknown.
- Long wait is strictly **greater than** 8 minutes, not greater-than-or-equal.
- Zone rankings require 2,000 cleaned sampled trips per zone within the
  borough selection. Recommendation candidate windows require 100 trips.
- Hotspots excludes Jan 1 by default; the checkbox also controls Recommendation
  zone-hour windows. Heatmap cells require 200 trips. Airport table filtering
  is separate from the holiday filter. The friction heatmap omits Unknown borough.

## Pages

1. **Overview**: trip count, median wait, long-wait share, average base fare,
   histogram, and completed-trip/proxy limitations.
2. **Hotspots**: borough-filtered hour/day heatmap, top 15 qualified zones,
   downloadable hotspot table.
3. **Segments**: airport, borough, time-context, and distance comparisons.
4. **Rider friction**: median arrival-to-pickup delay by hour and borough.
5. **Opportunity sizing**: assumption sliders and auditable scenario math.
6. **Recommendation**: live findings, scheduled-ride nudge, alternatives,
   metrics, guardrails, and a geo-cluster experiment design.

All charts are aggregated Plotly figures with a one-line takeaway.

## Opportunity-sizing formulas

For threshold `t`, cancellation assumption `c`, recovery assumption `r`:

```text
affected = count(cleaned sample rider_wait_min > t)
hypothetical lost completions = affected × c / (1 − c), where 0 ≤ c < 1
revenue at risk = hypothetical lost completions × affected-trip average base fare
recoverable completions = hypothetical lost completions × r
recoverable base-fare value = recoverable completions × affected-trip average base fare
monthly scaling factor = full cleaned-month population / cleaned sample size
full-month results = sample results × monthly scaling factor
```

These are **scenario assumptions, not measured cancellations**. All input
records actually completed. The second results row is a one-month extrapolation
to the January 2025 cleaned Uber population, assuming the sample's rates and
affected-trip fares are representative. It is not a forecast for other months.
Gross base passenger fare is not Uber net revenue, take rate, or profit.
Comparisons are descriptive, subject to selection bias and confounding.
Recommendation windows are historical candidates, not an ETA prediction model.

## Code

- `app.py`: entry point, navigation, loading/error states.
- `ride_data.py`: downloading, reproducible sampling, derivation, disk cache.
- `ride_charts.py`: compact Plotly figures.
- `ride_pages.py`: six page implementations.
- `ride_analysis.py`: holiday filtering, minimum-count heatmap cells, computed
  takeaways, and the completed-trip opportunity formula.
- `requirements.txt`: Python dependencies.
