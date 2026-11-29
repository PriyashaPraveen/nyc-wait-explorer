# Waiting in the Big Apple

## NYC Ride-Hail Wait Time Explorer

Pickup reliability is not captured by a citywide wait average: this case study analyzes 988,238 cleaned completed Uber trips from January 2025 NYC Taxi and Limousine Commission (TLC) records to find where long waits concentrate. It turns those observed patterns into a testable, choice-preserving scheduled-ride nudge and an experiment plan; cancellations, live supply, and causal impact are not observed in these data.

[![Live Demo](https://img.shields.io/badge/Live-Demo-FF4B4B?logo=streamlit&logoColor=white)](https://waiting-in-the-big-apple.streamlit.app)

![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-1.45%2B-FF4B4B?logo=streamlit&logoColor=white)
![Plotly](https://img.shields.io/badge/Plotly-6%2B-3F4F75?logo=plotly&logoColor=white)
![NYC TLC data](https://img.shields.io/badge/Data-NYC_TLC-222222)

**Live application:** [Waiting in the Big Apple](https://waiting-in-the-big-apple.streamlit.app) · **Status:** Deployed on Streamlit Community Cloud

## 2. Project at a glance

| January 2025 sample metric | Observed value |
|---|---:|
| Cleaned completed Uber trips analyzed | **988,238** |
| Median request-to-driver-arrival wait | **2.8 min** |
| Trips with wait strictly greater than 8 minutes | **7.5%** |
| Highest eligible non-airport zone | **Far Rockaway: 24.3%**, or **3.58×** the 6.8% trip-weighted non-airport baseline |

These are descriptive sample statistics, not live service predictions. The app recomputes its metrics from the loaded dataset. See [methodology and definitions](docs/METHODOLOGY.md).

## 3. Product problem

A rider's wait for a driver to arrive is a core part of pickup reliability. A citywide median can look modest while a smaller set of places and times has a much higher share of long waits. A blanket intervention may add friction or cost where the problem is not present; a focused pilot can preserve choice while testing whether a targeted response helps.

The observed data identifies completed-trip wait patterns. It does **not** show why those waits occurred. Thin driver supply is one possible explanation, but the records do not contain live driver availability, demand, app-quoted ETAs, or observed cancellations. The product proposal treats supply constraints as a hypothesis to investigate, not a finding.

## 4. Product discovery and analytical approach

The analysis follows the path from problem sizing to a testable product decision:

1. Establish the overall request-to-driver-arrival wait distribution.
2. Locate geographic and day/hour hotspots, masking sparse cells.
3. Compare airport and non-airport pickups and other rider/trip segments.
4. Examine arrival-to-pickup delay as a separate source of rider-side friction.
5. Prioritize eligible high-risk non-airport zones and zone-hour windows.
6. Size an illustrative opportunity under explicit assumptions.
7. Propose a contextual scheduled-ride nudge and a cluster-based experiment.

Airport pickups are separated because airport trips have a markedly different observed wait profile and operating context. Minimum sample thresholds reduce the chance of ranking groups from a handful of trips. The Hotspots holiday control excludes January 1 by default and also controls the Recommendation page's zone-hour analysis; it does not change the separate zone table. Exact filters and thresholds are documented in [Methodology](docs/METHODOLOGY.md).

## 5. Key findings

All figures below are calculated from the bundled January sample. Long wait means **more than** 8 minutes.

| Eligible non-airport pickup zone | Trips | Wait >8 min | Multiple of non-airport baseline |
|---|---:|---:|---:|
| Far Rockaway | 2,390 | **24.3%** | **3.58×** |
| Rosedale | 2,074 | **17.0%** | **2.50×** |
| Saint George/New Brighton | 2,069 | **15.9%** | **2.35×** |

The trip-weighted non-airport baseline is **6.8% across 951,802 trips**. These zones meet the 2,000-trip eligibility threshold; their percentages describe this sample, not the experience of every rider in those neighborhoods.

- **Airport context differs:** 36,436 sampled trips were airport pickups (3.7%). Their median wait was **5.4 minutes** and **25.9%** waited over 8 minutes, versus a **2.75-minute** median and **6.8%** long-wait share for non-airport trips. Including airports can materially change broad comparisons; this difference does not establish a cause.
- **Risk also varies by time:** with January 1 excluded, the highest eligible non-airport zone-hour cell was **Times Sq/Theatre District, Thursday 21:00–22:00**: **39.2%** long waits across 263 sampled trips. This is a historical candidate for study, not a forecast.
- **Arrival-to-pickup friction is distinct:** the median delay from driver arrival to trip pickup was **0.75 minutes** for valid non-airport records. This is small relative to the request-to-arrival wait, but descriptive data cannot identify the cause of the earlier wait.
- **Overall averages hide the tail:** the sample-wide median was 2.8 minutes while 7.5% of trips exceeded 8 minutes. The median alone would not reveal the highest-risk eligible locations.

## 6. Product recommendation

Test a **contextual nudge to consider scheduling** when a rider plans a future trip from a selected high-risk non-airport pilot zone and eligible time window.

- **Customer:** riders who already express intent to travel later in an eligible pilot area.
- **Trigger and eligibility:** a future-ride planning interaction in a pre-registered non-airport zone-hour cluster. The pilot should use validated product eligibility rules and live operational safeguards; historical wait shares are not rider-facing predictions.
- **Pain point:** uncertainty when planning a pickup in a place and time with elevated historical long-wait exposure.
- **Experience:** show an optional scheduling choice with timing and pricing information, while keeping “Ride now” equally clear.
- **Customer value:** more planning flexibility and a chance to review options before requesting a ride. No shorter wait, available driver, or savings is promised.
- **Potential business value:** if an experiment supports the hypothesis, improved completed-trip performance and marketplace reliability may follow.
- **Why test this first:** a reversible, targeted nudge is a lower-cost learning step than citywide incentives. Consider targeted driver incentives next only if rider adoption is adequate but fulfillment or wait outcomes remain weak, and separate operational data supports a supply-capacity constraint.

Scheduled rides are an established product concept; this is a proposed contextual intervention, not a claim that scheduling is new or that this is an existing Uber feature.

## 7. Interactive product prototype

The Recommendation page includes **“Proposed rider experience — interactive concept.”** The local prototype lets a reviewer:

1. Choose among the three highest-risk eligible non-airport pickup zones, edit an illustrative destination, and choose “Ride now” or a future ride.
2. Review the “Heading out later?” nudge, select a date and time, and see clearly labeled illustrative fare information.
3. Simulate either a scheduled-ride confirmation or a ride-now confirmation, then reset to explore again.

Pickup changes also update the adjacent historical zone KPI cards. Those historical values stay outside the rider interface and are not predictions. All interactions are local: the concept does not request a real ride, contact a ride-hailing API, reserve a driver, or process payment.

**Visual preview:** screenshots have not been captured into this repository. Add actual reviewed screenshots here when available; no image links are fabricated.

## 8. Business opportunity sizing

Opportunity Sizing is an interactive scenario model, not an estimate of measured cancellations or revenue loss. Reviewers can change the pickup scope (non-airport is the default), wait threshold, hypothetical cancellation rate, and assumed recovery rate. A sensitivity table compares wait thresholds of **5, 8, 10, and 12 minutes** with cancellation assumptions of **10%, 25%, and 40%**, across illustrative recovery assumptions.

The page applies these assumptions to completed trips, then shows a January-only extrapolation using the cleaned monthly total. It labels gross base-fare exposure separately: this is **not** Uber revenue, profit, take-rate revenue, or an observed financial loss. See the [methodology](docs/METHODOLOGY.md) for formulas and denominator details.

## 9. Experiment design

| Element | Proposed design |
|---|---|
| Hypothesis | A contextual scheduling nudge in eligible high-risk clusters may improve completed trips per eligible rider intent without material guardrail harm. |
| Target population | Future-trip intents in pre-registered eligible non-airport zone-hour clusters. |
| Treatment | Contextual nudge with transparent timing and pricing information and a clear ride-now alternative. |
| Control | Existing ride-request experience. |
| Randomization | Matched geographic clusters assigned to treatment or control for the same calendar period; use boundary buffers and monitor cross-zone driver movement. |
| Primary success metric | Incremental completed trips per eligible rider intent over a pre-registered horizon; count scheduled and immediate outcomes once per original intent. |
| Supporting metrics | Scheduled-ride fulfillment, actual p50/p90 waits, cancellations from request logs, and rider experience. |
| Guardrails | Rider pricing, driver earnings and utilization, support contacts, adjacent-zone spillovers, accessibility, and borough equity. |
| Decision criteria | Expand only if intent-to-treat, cluster-robust analysis supports improvement in the primary metric and no material guardrail harm. Set the power-based horizon and threshold before launch. |

Comparing riders who choose to schedule with those who do not would introduce selection bias. Because treatment and control can share drivers, marketplace spillovers are also possible. Assign and analyze by original eligible intent at cluster level, use boundary buffers, and track movement across adjacent areas. No statistically justified duration, MDE, or numeric success threshold has been established.

## 10. Application walkthrough

| Page | Product or business question |
|---|---|
| Overview | How large is the wait-time tail, and what can completed-trip data tell us? |
| Hotspots | Which borough, day, hour, and pickup zones have persistent long waits? |
| Segments | How do airport status, borough, time context, and trip length relate to long waits? |
| Rider friction | How much time passes between driver arrival and trip pickup? |
| Opportunity sizing | How sensitive is an explicitly hypothetical scenario to scope and assumptions? |
| Recommendation | Which pilot opportunity is worth testing, and how could the rider experience work? |

### Visual preview

| Screen | Preview |
|---|---|
| Overview | _Screenshot pending_ |
| Hotspots | _Screenshot pending_ |
| Segments | _Screenshot pending_ |
| Rider friction | _Screenshot pending_ |
| Opportunity sizing | _Screenshot pending_ |
| Recommendation and prototype | _Screenshot pending_ |

## 11. Technical implementation

**Stack:** Python, Streamlit, pandas, NumPy, PyArrow, Plotly, Requests, and FileLock. The browser prototype is a local HTML/CSS/JavaScript Streamlit component; no map service or API key is used.

The data pipeline reads the January TLC Parquet in batches, selects a reproducible 1,000,000-row Uber sample (seed 42), derives wait and pickup features, joins the official zone lookup, and writes the cleaned Parquet plus metadata. The cleaned sample contains 988,238 rows after wait-quality filtering. Streamlit caches the read-only DataFrame per process; bounded caches reuse filtered summaries and avoid hashing the full DataFrame on each rerun.

The latest full local test run passed **60 tests with 0 failures**. The app is deployed on Streamlit Community Cloud; all six pages, filters, and interactive prototype flows have been manually tested, and public accessibility has been verified in an incognito browser. Cloud performance has not been benchmarked, and the proposed intervention has not been validated in the real world.

```text
.
├── app.py
├── ride_data.py
├── ride_analysis.py
├── ride_charts.py
├── ride_pages.py
├── components/ride_nudge/index.html
├── generated-artifacts/          # processed sample + two JSON sidecars
├── .streamlit/config.toml
├── requirements.txt
├── tests/
└── docs/
    ├── METHODOLOGY.md
    ├── DEVELOPMENT.md
    └── DEPLOYMENT.md
```

For data definitions and calculations, see [Methodology](docs/METHODOLOGY.md); for setup and tests, see [Development](docs/DEVELOPMENT.md); for production assets and deployment status, see [Deployment](docs/DEPLOYMENT.md).

## 12. Running locally

Normal startup uses the bundled processed assets and does not download the raw TLC file:

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Streamlit opens on `http://localhost:8501`. The checked-in configuration disables file watching, so restart the process after editing Python files. The application requires no secrets, database, or external service credentials.

To reproduce the sample from TLC sources rather than use the bundled assets, first remove the local processed sample and metadata, then run `python ride_data.py`. The preparation script downloads the January source Parquet and taxi-zone lookup only when they are not already cached, applies the documented sampling and cleaning rules, and writes the processed artifacts. Normal startup does not need this step. See [Development](docs/DEVELOPMENT.md) and [Deployment](docs/DEPLOYMENT.md) for details.

## 13. Limitations and future work

- **Completed-trip survivorship bias:** trips that never completed, including riders who may have abandoned or switched services, are absent.
- **No observed cancellations:** cancellation assumptions in the scenario model are illustrative, not measured.
- **No live marketplace state:** the data has no live driver availability, contemporaneous demand, or app-quoted ETA.
- **Descriptive, not causal:** geography, trip mix, demand, and other factors may explain observed differences.
- **One historical month:** January 2025 includes winter conditions and a holiday; it does not establish year-round behavior.
- **Assumption-dependent sizing:** monthly figures extrapolate sample rates to the cleaned monthly population; they are not forecasts.
- **Unvalidated intervention:** scheduling’s effect on reliability, fulfillment, and completed trips has not been tested.

The next meaningful step is a powered, privacy-aware pilot using eligible rider-intent, cancellation, fulfillment, actual-wait, pricing, and driver-outcome data, with cluster-level analysis and pre-registered guardrails.

## 14. Data sources and disclaimer

- [NYC TLC For-Hire Vehicle Trip Records — January 2025 Parquet](https://d37ci6vzurychx.cloudfront.net/trip-data/fhvhv_tripdata_2025-01.parquet)
- [NYC TLC Taxi Zone Lookup](https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv)

The sample uses Uber (`HV0003`) records with a non-null driver-arrival timestamp, sampled uniformly without replacement with seed 42. The final analysis retains waits from 0 through 60 minutes inclusive. See [Methodology](docs/METHODOLOGY.md) for the full, reproducible definition.

This is an independent educational and product-management portfolio case study. It is not affiliated with, endorsed by, or commissioned by Uber or the NYC Taxi and Limousine Commission.
