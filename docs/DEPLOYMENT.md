# Deployment guide

## Production data strategy

The production app should ship with these three January 2025 assets:

| Asset | Purpose | Current size |
|---|---|---:|
| `generated-artifacts/uber_jan2025_v1.parquet` | Cleaned 988,238-row analysis sample | 27,755,808 bytes (about 26.47 MiB) |
| `generated-artifacts/uber_jan2025_v1.json` | Sample size, cleaning counts, seed, and source provenance | 373 bytes |
| `generated-artifacts/uber_jan2025_month_totals.json` | Full cleaned-month population for opportunity extrapolation | 274 bytes |
| **Total** | | **27,756,455 bytes (about 26.47 MiB)** |

The sample metadata records 20,405,666 source rows, 15,356,455 eligible Uber rows, 1,000,000 sampled rows, and 988,238 cleaned rows. The full cleaned January population is 15,177,101 trips.

All three files are required for an offline cold start. `ride_data.prepare()` can fall back to source preparation if the cleaned sample or sample metadata is missing. If the sample exists but the month-total JSON is missing, `ensure_month_totals()` may download and scan the raw source to rebuild that denominator. Bundle the month totals as well as the Parquet and sample metadata.

`.gitignore` selectively permits only those three files under `generated-artifacts/`; the `raw/` directory, temporary files, and preparation lock remain excluded. The source TLC Parquet is about 468 MiB and is not required for normal production startup. A dry-run package check showed only the three named processed assets would be added.

The reproducible source pipeline remains available through `python ride_data.py`; see [Development](DEVELOPMENT.md) and [Methodology](METHODOLOGY.md).

## Streamlit Community Cloud settings

Recommended settings after the reviewed changes and required assets are published:

| Setting | Value |
|---|---|
| Repository | `PriyashaPraveen/nyc-wait-explorer` |
| Branch | `improvements/analytics-refinement` (current local branch; publish it only after review) |
| Main file path | `app.py` |
| Python version | **3.12** (the documented Community Cloud default) |
| Dependencies | Root `requirements.txt` |
| Secrets | None required |

The app needs no external API keys, paid map service, database, or secret configuration. `.streamlit/config.toml` supplies the light theme, disables usage telemetry, and disables file watching. Community Cloud behavior has **not** been tested; a deployment URL is not available.

## Local production-simulation results

The following checks were run locally in clean temporary copies with only the processed assets, no raw TLC dataset, and data downloads blocked:

- All six pages loaded from the 988,238-row sample.
- The default Opportunity Sizing scope was non-airport pickups; the monthly scale was 15,177,101 / 988,238 = **15.3577×**.
- Twenty-seven native filter states rendered without Streamlit exceptions.
- An actual-data parity check confirmed cached reliability, recommendation evidence, both heatmap metrics, and opportunity sensitivity results match their direct calculations.
- Full Parquet batch decoding confirmed the asset row count and required schema.
- No raw TLC file was created or downloaded.

The latest complete local test run passed **60 tests with 0 failures** on Python 3.14.2. The latest local asset-only AppTest measured:

| Fresh-process measurement | Before page-level optimization | After optimization |
|---|---:|---:|
| Six-page AppTest startup/render | 6.37 s | 5.125 s |
| Peak process RSS for six-page flow | 903.2 MiB | 692.0 MiB |
| Processed-data load only | 0.487 s | 0.377 s |
| Peak RSS for load-only process | 297.6 MiB | 303.7 MiB |

These are local process measurements, not Cloud cold-start or production telemetry. The load-only RSS is effectively unchanged; memory improvement is from the measured full-page flow and should not be treated as a cloud capacity guarantee.

## Resource and release risks

- `st.cache_resource` shares the read-only cleaned DataFrame within one Streamlit process. Bounded `st.cache_data` entries reuse filtered aggregates. This avoids rereading or copying the entire source on every widget rerun.
- The local six-page AppTest still peaked at **692 MiB RSS**. Charts, filtered results, and serialization add memory beyond the loaded Parquet; concurrent sessions can increase working memory. Cloud concurrency and resource limits have not been measured.
- Each new process reads the bundled Parquet into its resource cache. The compressed asset is small enough for repository delivery, but actual Cloud build and startup times remain unverified.
- The local development environment ran Python 3.14.2. Select Python 3.12 in Community Cloud for the documented default; a Python 3.12 cloud build has not been performed.
- At the time of this documentation review, the app changes and assets are local and uncommitted. The current branch must be published with all three allowed assets before Cloud can build the reviewed version.
- The embedded rider prototype was not visually inspected in a browser. AppTest, Python state tests, and static local-component checks passed, but browser layout and JavaScript click-through remain unverified.

This is a local production simulation only. Do not describe the application as deployed or Community Cloud-verified until it has been published and checked there.
