# Methodology and analytical definitions

This document records the source population, cleaning rules, thresholds, formulas, and interpretation limits used by the NYC Ride-Hail Wait Time Explorer. The app computes page metrics from the loaded dataset; the numerical summary below describes the currently bundled January 2025 sample.

## Data sources and population

- [NYC TLC For-Hire Vehicle Trip Records — January 2025](https://d37ci6vzurychx.cloudfront.net/trip-data/fhvhv_tripdata_2025-01.parquet)
- [NYC TLC Taxi Zone Lookup](https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv)

The source contains **20,405,666** trip rows. The eligible population for the sample consists of Uber (`HV0003`) rows with a non-null `on_scene_datetime`: **15,356,455** rows. The preparation pipeline samples up to **1,000,000** eligible rows uniformly without replacement using NumPy's random generator with seed **42**.

The sampled records are cleaned after sampling:

1. Compute request-to-driver-arrival wait from `request_datetime` and `on_scene_datetime`.
2. Retain waits from **0 through 60 minutes inclusive**.
3. Remove records with missing or out-of-range waits. Of 1,000,000 sampled rows, **11,762** were removed, leaving **988,238** analyzed trips.
4. Join borough and zone names to `PULocationID`; unrecognized locations remain labeled `Unknown` rather than being silently dropped.

The preparation code reads selected Parquet columns in batches and does not load the full month into memory. A separate count pass records the full-month eligible and cleaned populations. The bundled cleaned-month total is **15,177,101** Uber trips.

## Definitions

| Measure | Definition |
|---|---|
| Rider wait | `(on_scene_datetime − request_datetime)` in minutes. This is request-to-driver-arrival, not a quoted ETA. |
| Long wait | `rider_wait_min > 8`. Exactly 8 minutes is not counted as a long wait. |
| Pickup delay | `(pickup_datetime − on_scene_datetime)` in minutes. Negative or missing values are excluded from valid-delay summaries; positive outliers remain and medians are used. |
| Airport pickup | Pickup location ID 1 (Newark), 132 (JFK), or 138 (LaGuardia). Airport drop-offs alone do not make a trip an airport pickup. |
| Weekend night | Friday/Saturday from 20:00 to midnight, plus Saturday/Sunday from 00:00 to 04:00, based on request time. |
| Trip length | Short: 0–3 miles; medium: over 3–10 miles; long: over 10 miles. Missing or negative distance is labeled unknown. |
| Local time | Hour and weekday are derived from TLC `request_datetime`, as recorded in New York local time. |

## Analytical filters and thresholds

- **Airport scope:** Overview describes the full sample. Segments provides all/non-airport/airport scopes. Recommendation excludes airport pickups. Hotspots' borough selector scopes both the heatmap and zone ranking; its airport selector applies to the zone table only.
- **Unknown borough:** excluded from the Segments borough ranking and from the Rider friction borough heatmap. Unknown locations are otherwise retained in the data.
- **Heatmap cell minimum:** cells with fewer than **200** trips are masked. The median-wait and long-wait-share heatmaps use the same threshold.
- **Zone minimum:** a zone must have at least **2,000** sampled trips in the selected scope before zone ranking or Recommendation zone eligibility.
- **Recommendation window minimum:** a zone-hour cell must have at least **100** trips after applying the eligible-zone and scope filters.
- **Holiday setting:** Hotspots excludes **January 1, 2025** by default. Its checkbox also controls Recommendation's zone-hour windows. It does not change the Hotspots zone table or the other pages' sample metrics.
- **Missing pickup delay:** invalid negative/missing pickup delays are excluded only from the friction calculation; the Overview wait sample is not reduced by this condition.

The current sample-level reference findings are:

| Finding | Current computed value |
|---|---:|
| Overall median rider wait | 2.8 min |
| Overall share waiting >8 min | 7.5% |
| Non-airport trips | 951,802 |
| Trip-weighted non-airport share waiting >8 min | 6.7992% |
| Valid non-airport median arrival-to-pickup delay | 0.75 min |

Eligible non-airport zone results are ranked by long-wait share, with trip count used to break ties:

| Zone | Sample trips | Wait >8 min | Multiple of non-airport baseline |
|---|---:|---:|---:|
| Far Rockaway | 2,390 | 24.31% | 3.58× |
| Rosedale | 2,074 | 16.97% | 2.50× |
| Saint George/New Brighton | 2,069 | 15.95% | 2.35× |

These figures are observed in the cleaned sample, not predictions for an individual rider. The eligible highest-risk zone-hour cell with January 1 excluded is Times Sq/Theatre District on Thursday at 21:00: 263 trips and a 39.16% long-wait share. This is a descriptive historical comparison.

## Opportunity-sizing model

The page defaults to non-airport pickups. Its controls let the reviewer select pickup scope, a wait threshold (1–60 minutes; default 8), a cancellation assumption (0–99%; default 25%), and an at-risk recovery assumption (0–100%; default 30%). Cancellation is capped below 100% because the formula would otherwise divide by zero.

For a selected scope and threshold:

```text
N = count of cleaned sample trips with rider_wait_min > threshold
c = assumed cancellation fraction among at-risk requests
r = assumed fraction of hypothetical lost completions recovered

hypothetical lost completions = N × c / (1 − c)
affected-trip average base fare = mean(base_passenger_fare for those N trips)
illustrative gross base-fare exposure = hypothetical lost completions × affected-trip average base fare
recoverable completions = hypothetical lost completions × r
recoverable gross base-fare value = recoverable completions × affected-trip average base fare
```

The sensitivity table fixes wait thresholds at **5, 8, 10, and 12 minutes** and cancellation assumptions at **10%, 25%, and 40%**. Recovery columns use **10%**, the selected recovery assumption, and **50%**, with duplicate percentages removed.

For the January-only extrapolation:

```text
monthly scale = full cleaned-month population / cleaned sample size
               = 15,177,101 / 988,238
               = 15.3577 (rounded)
full-month scenario output = selected-scope sample scenario output × monthly scale
```

The same expansion factor is applied to the selected scope's sample results. This assumes the uniformly selected sample's rates and affected-trip fares represent the cleaned month. It does not project other months or directly count non-completers.

All cancellation and recovery inputs are assumptions. Every source record used in the model completed. Gross base passenger fare is not Uber revenue, take rate, profit, or an observed financial loss. The model cannot estimate actual cancellations without request/cancellation logs.

## Interpretation limits

- The data includes completed trips, creating survivorship bias: riders who abandoned, cancelled, or switched services are not represented.
- There are no observed cancellation events, app-quoted ETAs, live supply counts, or contemporaneous demand measures.
- Geography and time comparisons are descriptive and may reflect trip mix, demand, infrastructure, or other unmeasured differences. They do not establish causal driver shortages.
- Airport operations are a distinct context. Airport waits can influence an all-trip comparison, but this dataset cannot isolate the cause of the difference.
- This is one sampled winter month. January 1 is excluded only where the relevant page filter says so; seasonality and year-round patterns are unknown.
- A proposed scheduling nudge and its operational impact are hypotheses. No intervention effectiveness has been measured.
