"""Reproducible, bounded-memory preparation of the public TLC data."""
from pathlib import Path
import json

from filelock import FileLock
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "generated-artifacts"
RAW = DATA / "raw"
CACHE = DATA / "uber_jan2025_v1.parquet"
META = DATA / "uber_jan2025_v1.json"
MONTH_TOTALS = DATA / "uber_jan2025_month_totals.json"
TRIP_URL = "https://d37ci6vzurychx.cloudfront.net/trip-data/fhvhv_tripdata_2025-01.parquet"
ZONE_URL = "https://d37ci6vzurychx.cloudfront.net/misc/taxi_zone_lookup.csv"
COLUMNS = [
    "hvfhs_license_num", "request_datetime", "on_scene_datetime",
    "pickup_datetime", "PULocationID", "DOLocationID", "trip_miles",
    "base_passenger_fare",
]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
SAMPLE_SIZE = 1_000_000
SEED = 42


def download(url, target, progress):
    if target.exists():
        return
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=Retry(
        total=3, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504]
    )))
    temporary = target.with_suffix(target.suffix + ".part")
    with session.get(url, stream=True, timeout=(15, 120)) as response:
        response.raise_for_status()
        total = int(response.headers.get("Content-Length", 0))
        received = 0
        with temporary.open("wb") as out:
            for chunk in response.iter_content(4 * 1024 * 1024):
                out.write(chunk)
                received += len(chunk)
                progress(f"Downloading {target.name}: {received / 1e6:.0f}"
                         + (f" / {total / 1e6:.0f} MB" if total else " MB"))
        if total and received != total:
            raise IOError("The TLC download was incomplete. Please retry.")
    temporary.replace(target)


def eligible(batch):
    return pc.and_(
        pc.equal(batch.column("hvfhs_license_num"), "HV0003"),
        pc.is_valid(batch.column("on_scene_datetime")),
    )


def count_population(parquet):
    """Count both the pre-sample population and the same 0–60 min cleaned cohort."""
    eligible_count, cleaned_count = 0, 0
    for batch in parquet.iter_batches(
        batch_size=250_000,
        columns=["hvfhs_license_num", "on_scene_datetime", "request_datetime"],
    ):
        table = pa.Table.from_batches([batch]).filter(eligible(batch))
        eligible_count += table.num_rows
        frame = table.select(["request_datetime", "on_scene_datetime"]).to_pandas()
        waits = (
            frame.on_scene_datetime - frame.request_datetime
        ).dt.total_seconds() / 60
        cleaned_count += int(waits.between(0, 60, inclusive="both").sum())
    return eligible_count, cleaned_count


def remove_source_downloads():
    """Release first-run disk space after the cache and metadata are durable."""
    for path in (
        RAW / "fhvhv_tripdata_2025-01.parquet",
        RAW / "taxi_zone_lookup.csv",
    ):
        path.unlink(missing_ok=True)


def save_month_totals(eligible_count, cleaned_count):
    temporary = MONTH_TOTALS.with_suffix(".tmp.json")
    temporary.write_text(json.dumps({
        "month": "2025-01", "source": TRIP_URL,
        "eligible_uber_rows": eligible_count,
        "total_cleaned_uber_trips": cleaned_count,
        "cleaning": "HV0003, non-null arrival, rider wait inclusive 0–60 minutes",
    }, indent=2))
    temporary.replace(MONTH_TOTALS)


def ensure_month_totals(progress=print):
    """Backfill a small population JSON without changing existing sample files."""
    if not MONTH_TOTALS.exists():
        trips = RAW / "fhvhv_tripdata_2025-01.parquet"
        download(TRIP_URL, trips, progress)
        progress("Counting cleaned full-month Uber trips; keeping the existing sample…")
        save_month_totals(*count_population(pq.ParquetFile(trips)))
    return json.loads(MONTH_TOTALS.read_text())


def derive(frame, zones):
    frame = frame.copy()
    frame["rider_wait_min"] = (
        frame.on_scene_datetime - frame.request_datetime
    ).dt.total_seconds() / 60
    frame["pickup_delay_min"] = (
        frame.pickup_datetime - frame.on_scene_datetime
    ).dt.total_seconds() / 60
    frame = frame.loc[frame.rider_wait_min.between(0, 60)].copy()
    dt = frame.request_datetime.dt
    frame["hour"] = dt.hour.astype("int8")
    frame["day_of_week"] = dt.day_name()
    # Friday/Saturday nights include Saturday/Sunday mornings before 04:00.
    frame["is_weekend_night"] = (
        (dt.dayofweek.isin([4, 5]) & dt.hour.ge(20))
        | (dt.dayofweek.isin([5, 6]) & dt.hour.lt(4))
    )
    lookup = zones.set_index("LocationID")
    frame["borough"] = frame.PULocationID.map(lookup.Borough).fillna("Unknown")
    frame["zone"] = frame.PULocationID.map(lookup.Zone).fillna("Unknown zone")
    frame["is_airport"] = frame.PULocationID.isin([1, 132, 138])
    frame["long_wait"] = frame.rider_wait_min.gt(8)
    frame["trip_length"] = pd.cut(
        frame.trip_miles.where(frame.trip_miles.ge(0)),
        [-0.001, 3, 10, np.inf],
        labels=["Short · 0–3 mi", "Medium · >3–10 mi", "Long · >10 mi"],
    ).astype("string").fillna("Unknown distance")
    for col in ["borough", "zone", "day_of_week", "trip_length"]:
        frame[col] = frame[col].astype("category")
    return frame.reset_index(drop=True)


def prepare(progress=print):
    DATA.mkdir(exist_ok=True)
    RAW.mkdir(exist_ok=True)
    with FileLock(str(DATA / "prepare.lock"), timeout=1800):
        if CACHE.exists() and META.exists():
            ensure_month_totals(progress)
            return
        trips = RAW / "fhvhv_tripdata_2025-01.parquet"
        zones = RAW / "taxi_zone_lookup.csv"
        download(TRIP_URL, trips, progress)
        download(ZONE_URL, zones, progress)
        parquet = pq.ParquetFile(trips)
        progress("Counting eligible Uber trips in batches…")
        count, cleaned_month_count = count_population(parquet)
        save_month_totals(count, cleaned_month_count)
        if count == 0:
            raise ValueError("No Uber trips with arrival timestamps were found.")
        # A uniform sample WITHOUT replacement across the entire month, not
        # the first million records. Two passes avoid loading the month in RAM.
        selected = np.sort(np.random.default_rng(SEED).choice(
            count, size=min(SAMPLE_SIZE, count), replace=False
        ))
        progress(f"Sampling {len(selected):,} of {count:,} eligible trips…")
        pieces, offset = [], 0
        for batch in parquet.iter_batches(batch_size=250_000, columns=COLUMNS):
            table = pa.Table.from_batches([batch]).filter(eligible(batch))
            end = offset + len(table)
            left, right = np.searchsorted(selected, [offset, end])
            if right > left:
                pieces.append(table.take(pa.array(selected[left:right] - offset)))
            offset = end
        progress("Calculating waits, joining pickup zones, and saving the local cache…")
        sampled = pa.concat_tables(pieces).to_pandas()
        cleaned = derive(sampled, pd.read_csv(zones))
        if cleaned.empty:
            raise ValueError("No trips remain after the 0–60 minute wait filter.")
        metadata = {
            "source": TRIP_URL, "zone_source": ZONE_URL, "seed": SEED,
            "source_rows": parquet.metadata.num_rows,
            "eligible_uber_rows": count, "sampled_rows": len(sampled),
            "cleaned_rows": len(cleaned),
            "removed_wait_rows": len(sampled) - len(cleaned),
            "invalid_pickup_delay_rows": int(
                (cleaned.pickup_delay_min.isna() | cleaned.pickup_delay_min.lt(0)).sum()
            ),
        }
        temp = CACHE.with_suffix(".tmp.parquet")
        cleaned.to_parquet(temp, index=False)
        temp.replace(CACHE)
        tmp_meta = META.with_suffix(".tmp.json")
        tmp_meta.write_text(json.dumps(metadata, indent=2))
        tmp_meta.replace(META)
        remove_source_downloads()
        progress(f"Ready: {len(cleaned):,} cleaned completed Uber trips.")


def load():
    prepare()
    return pd.read_parquet(CACHE), json.loads(META.read_text())


def zone_summary(frame, minimum=2000):
    grouped = frame.groupby(["PULocationID", "zone", "borough"], observed=True).agg(
        trips=("rider_wait_min", "size"),
        median_wait=("rider_wait_min", "median"),
        long_wait_pct=("long_wait", "mean"),
    ).reset_index()
    grouped["long_wait_pct"] *= 100
    return grouped.loc[grouped.trips.ge(minimum)].sort_values(
        ["long_wait_pct", "trips"], ascending=[False, False]
    )


if __name__ == "__main__":
    prepare()
