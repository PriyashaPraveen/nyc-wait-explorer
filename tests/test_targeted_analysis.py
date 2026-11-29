"""Regression checks for the requested January case-study corrections."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

import ride_analysis as analysis
import ride_data
import ride_charts
import ride_pages
from streamlit.testing.v1 import AppTest


def frame_at(day, hour, wait, count, borough="Queens", delay=1.0):
    return pd.DataFrame({
        "request_datetime": [pd.Timestamp(day) + pd.Timedelta(hours=hour)] * count,
        "day_of_week": [pd.Timestamp(day).day_name()] * count,
        "hour": [hour] * count, "rider_wait_min": [wait] * count,
        "borough": [borough] * count, "pickup_delay_min": [delay] * count,
        "base_passenger_fare": [30.0] * count,
    })


class TargetedAnalysisTests(unittest.TestCase):
    def test_holiday_filter_excludes_exact_date_only(self):
        frame = pd.concat([frame_at("2025-01-01", 0, 50, 200),
                           frame_at("2025-01-08", 0, 4, 200)])
        self.assertEqual(len(analysis.without_new_year(frame)), 200)
        self.assertEqual(len(analysis.without_new_year(frame, False)), 400)

    def test_heatmap_masks_199_but_keeps_200_with_counts(self):
        frame = pd.concat([frame_at("2025-01-08", 0, 7, 199),
                           frame_at("2025-01-08", 1, 4, 200)])
        matrix, counts = analysis.cell_medians(frame, "day_of_week", "rider_wait_min")
        self.assertTrue(pd.isna(matrix.loc["Wednesday", 0]))
        self.assertEqual(matrix.loc["Wednesday", 1], 4)
        self.assertEqual(counts.loc["Wednesday", 0], 199)
        self.assertEqual(counts.loc["Wednesday", 1], 200)

    def test_hotspot_share_metric_masks_under_200_trips(self):
        frame = pd.concat([
            frame_at("2025-01-08", 0, 9, 199),
            frame_at("2025-01-08", 1, 9, 200),
        ])
        frame["long_wait"] = frame.rider_wait_min.gt(8)
        matrix, counts = analysis.cell_values(
            frame, "day_of_week", "long_wait",
            statistic="long_wait_pct", rows=["Wednesday"],
        )
        self.assertTrue(pd.isna(matrix.loc["Wednesday", 0]))
        self.assertEqual(matrix.loc["Wednesday", 1], 100)

    def test_takeaway_computes_top_cells_and_weekday_ranges(self):
        frame = pd.concat([frame_at("2025-01-08", hour, wait, 200)
                           for hour, wait in [(0, 8), (7, 9), (12, 2), (13, 3)]])
        matrix, _ = analysis.cell_medians(frame, "day_of_week", "rider_wait_min")
        text = analysis.hotspot_takeaway(frame, matrix, True)
        self.assertIn("Jan 1 excluded", text)
        self.assertLess(text.index("Wednesday 07:00"), text.index("Wednesday 00:00"))
        self.assertIn("midday 12:00–18:00", text)
        self.assertIn("07:00 weekday hour has the highest", text)

    def test_empty_heatmap_has_no_false_peak(self):
        frame = frame_at("2025-01-08", 0, 7, 1)
        matrix, _ = analysis.cell_medians(frame, "day_of_week", "rider_wait_min")
        self.assertIn("No day-hour cell", analysis.hotspot_takeaway(frame, matrix, True))

    def test_friction_spread_uses_valid_medians_and_one_minute_boundary(self):
        low = frame_at("2025-01-08", 0, 4, 200, delay=1)
        high = frame_at("2025-01-08", 1, 4, 200, delay=1.5)
        sparse = frame_at("2025-01-08", 2, 4, 199, delay=50)
        valid = pd.concat([low, high, sparse])
        matrix, _ = analysis.cell_medians(valid, "borough", "pickup_delay_min")
        self.assertIn("varies by only 0.50 min", analysis.friction_takeaway(valid, matrix))
        high["pickup_delay_min"] = 2
        valid = pd.concat([low, high, sparse])
        matrix, _ = analysis.cell_medians(valid, "borough", "pickup_delay_min")
        self.assertIn("highest valid cell is Queens at 01:00",
                      analysis.friction_takeaway(valid, matrix))

    def test_completed_trip_loss_formula_and_affected_fare(self):
        frame = pd.DataFrame({"rider_wait_min": [8, 9, 20],
                              "base_passenger_fare": [999, 10, 30]})
        values = analysis.opportunity_values(frame, 8, .25, .3)
        self.assertEqual(values["affected"], 2)
        self.assertEqual(values["fare"], 20)
        self.assertTrue(values["fare_available"])
        self.assertAlmostEqual(values["lost"], 2 / 3)
        self.assertAlmostEqual(values["risk"], 40 / 3)
        self.assertAlmostEqual(values["recovered"], .2)
        self.assertEqual(analysis.opportunity_values(frame, 60, .99, 1)["risk"], 0)
        self.assertEqual(analysis.opportunity_values(frame, 8, 0, 1)["lost"], 0)
        with self.assertRaises(ValueError):
            analysis.opportunity_values(frame, 8, 1, .3)

    def test_missing_affected_fares_do_not_create_a_revenue_takeaway(self):
        frame = pd.DataFrame({
            "rider_wait_min": [9.0, 12.0],
            "base_passenger_fare": [float("nan"), float("nan")],
        })
        values = analysis.opportunity_values(frame, 8, .25, .3)
        self.assertEqual(values["affected"], 2)
        self.assertFalse(values["fare_available"])
        self.assertEqual(values["fare"], 0)
        self.assertEqual(values["risk"], 0)

    def test_opportunity_sensitivity_covers_requested_thresholds_and_rates(self):
        frame = pd.DataFrame({
            "rider_wait_min": [9.0, 20.0, 5.0],
            "base_passenger_fare": [10.0, 30.0, 999.0],
        })
        table = analysis.opportunity_sensitivity(
            frame, (5, 8, 10, 12), (.10, .25, .40), (.20, .50)
        )
        self.assertEqual(len(table), 12)
        self.assertEqual(
            {(row["Wait threshold (min)"], row["Cancellation assumption"])
             for row in table},
            {(threshold, rate) for threshold in (5, 8, 10, 12)
             for rate in ("10%", "25%", "40%")},
        )
        self.assertAlmostEqual(table[0]["20% recovery"], 8 / 9)
        threshold_10 = next(
            row for row in table
            if row["Wait threshold (min)"] == 10
            and row["Cancellation assumption"] == "10%"
        )
        self.assertAlmostEqual(threshold_10["20% recovery"], 2 / 3)

    def test_recommendation_windows_exclude_underqualified_zones(self):
        def zone_rows(zone, location, count, hour, long_wait):
            return pd.DataFrame({
                "PULocationID": [location] * count,
                "zone": [zone] * count,
                "borough": ["Queens"] * count,
                "hour": [hour] * count,
                "day_of_week": ["Wednesday"] * count,
                "rider_wait_min": [9.0 if long_wait else 2.0] * count,
                "long_wait": [long_wait] * count,
            })

        frame = pd.concat([
            zone_rows("Eligible", 1, 100, 8, True),
            zone_rows("Eligible", 1, 1900, 9, False),
            zone_rows("Sparse", 2, 100, 10, True),
            zone_rows("Sparse", 2, 1899, 11, False),
        ], ignore_index=True)
        windows = analysis.recommendation_windows(frame)
        self.assertEqual(set(windows.zone), {"Eligible"})
        highest = windows.iloc[0]
        self.assertEqual(highest.zone, "Eligible")
        self.assertEqual(highest.trips, 100)
        self.assertEqual(highest.long_wait_pct, 1)

    def test_segments_borough_chart_excludes_unknown_before_ranking(self):
        frame = pd.DataFrame({
            "borough": ["Queens", "Unknown"],
            "long_wait": [False, True],
        })
        with patch.object(ride_charts, "show") as show, \
                patch.object(ride_charts.st, "subheader"):
            ride_charts.segment(frame, "borough", "Pickup borough")
        figure, takeaway = show.call_args.args
        self.assertEqual(list(figure.data[0].x), ["Queens"])
        self.assertNotIn("Unknown", takeaway)

    def test_airport_scope_filter_is_exact_pickup_classification(self):
        frame = pd.DataFrame({
            "is_airport": [True, False, False],
            "rider_wait_min": [10.0, 11.0, 12.0],
            "base_passenger_fare": [20.0, 30.0, 40.0],
            "pickup_delay_min": [1.0, 1.0, 2.0],
            "PULocationID": [132, 86, 203],
            "zone": ["JFK", "Far Rockaway", "Roseddale"],
            "borough": ["Queens", "Queens", "Queens"],
        })
        non_airport = frame.loc[~frame.is_airport]
        airports = frame.loc[frame.is_airport]
        self.assertEqual(len(non_airport), 2)
        self.assertEqual(len(airports), 1)

    def test_non_airport_reliability_is_trip_weighted_and_dynamic(self):
        frame = pd.DataFrame({
            "is_airport": [False, False, False, True],
            "rider_wait_min": [9.0, 2.0, 2.0, 20.0],
            "pickup_delay_min": [1.0, 1.0, 1.0, 2.0],
            "PULocationID": [86, 86, 203, 132],
            "zone": ["Far Rockaway", "Far Rockaway", "Roseddale", "JFK"],
            "borough": ["Queens", "Queens", "Queens", "Queens"],
            "long_wait": [True, False, False, True],
        })
        summary = analysis.non_airport_reliability(frame, minimum=1)
        self.assertEqual(summary["trips"], 3)
        self.assertAlmostEqual(summary["baseline"], 1 / 3)
        self.assertAlmostEqual(summary["arrival_pickup_median"], 1.0)
        self.assertEqual(summary["top_zones"][0]["zone"], "Far Rockaway")

    def test_prototype_component_state_keeps_zone_and_confirmation_dynamic(self):
        zones = ["Far Rockaway", "Rosendale"]
        current = {
            "stage": 1, "pickup": zones[0], "destination": "Grand Central",
            "timing": "Ride now", "action": "", "date": "", "time": "",
            "revision": 0,
        }
        scheduled = ride_pages._prototype_state({
            "stage": 3, "pickup": zones[1], "destination": "Penn Station",
            "timing": "Plan a future ride", "action": "scheduled",
            "date": "2025-02-01", "time": "17:30", "revision": 2,
        }, current, zones)
        self.assertEqual(scheduled["pickup"], "Rosendale")
        self.assertEqual(scheduled["stage"], 3)
        self.assertEqual(scheduled["action"], "scheduled")
        self.assertEqual(scheduled["date"], "2025-02-01")
        self.assertEqual(scheduled["time"], "17:30")

        invalid = ride_pages._prototype_state({
            "stage": 4, "pickup": "JFK", "action": "cancelled",
            "revision": 3,
        }, scheduled, zones)
        self.assertEqual(invalid["stage"], 3)
        self.assertEqual(invalid["pickup"], "Rosendale")
        self.assertEqual(invalid["action"], "scheduled")

    def test_prototype_frontend_is_local_and_contains_all_three_paths(self):
        component_html = (
            Path(__file__).resolve().parents[1]
            / "components" / "ride_nudge" / "index.html"
        ).read_text()
        for interaction in (
            "data-timing", "id=\"continue\"", "id=\"schedule\"",
            "id=\"ride-now\"", "id=\"reset\"", "streamlit:setComponentValue",
            "Illustrative map",
        ):
            self.assertIn(interaction, component_html)
        self.assertNotIn("https://", component_html)

    def test_recommendation_prototype_component_renders_without_runtime_errors(self):
        app = AppTest.from_file(
            str(Path(__file__).resolve().parents[1] / "app.py"),
            default_timeout=180,
        )
        app.run(timeout=180)
        nav = next(r for r in app.radio if r.label == "Explore the analysis")
        nav.set_value("Recommendation")
        app.run(timeout=180)
        self.assertEqual(len(app.exception), 0)
        self.assertTrue(any(metric.label.endswith("wait >8 min") for metric in app.metric))

    def test_histogram_hides_only_strictly_over_20(self):
        frame = pd.DataFrame({"rider_wait_min": [0, 8, 20, 20.1, 60],
                              "long_wait": [False, False, True, True, True]})
        with patch.object(ride_charts, "show") as show, \
                patch.object(ride_charts.st, "caption") as caption:
            ride_charts.distribution(frame)
        fig = show.call_args.args[0]
        self.assertEqual(list(fig.layout.xaxis.range), [0, 20])
        self.assertEqual(sum(fig.data[0].y), 3)
        self.assertIn("2 trips", caption.call_args.args[0])

    def test_population_count_matches_cleaning_before_sampling(self):
        start = pd.Timestamp("2025-01-08")
        waits = [0, 60, -1, 60.1, None, 5, 5]
        frame = pd.DataFrame({
            "hvfhs_license_num": ["HV0003"] * 6 + ["HV0005"],
            "request_datetime": [start] * len(waits),
            "on_scene_datetime": [
                start + pd.Timedelta(minutes=w) if w is not None else pd.NaT
                for w in waits
            ],
        })
        frame.loc[5, "request_datetime"] = pd.NaT
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "month.parquet"
            pq.write_table(pa.Table.from_pandas(frame), path)
            self.assertEqual(ride_data.count_population(pq.ParquetFile(path)), (5, 2))
            totals = Path(temp) / "totals.json"
            with patch.object(ride_data, "MONTH_TOTALS", totals):
                ride_data.save_month_totals(5, 2)
                self.assertEqual(json.loads(totals.read_text())["total_cleaned_uber_trips"], 2)

    def test_existing_sample_is_not_rebuilt_when_backfilling_month_total(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            cache, meta = base / "sample.parquet", base / "sample.json"
            cache.write_bytes(b"unchanged cache")
            meta.write_text('{"unchanged": true}')
            with patch.multiple(ride_data, DATA=base, RAW=base / "raw",
                                CACHE=cache, META=meta), \
                    patch.object(ride_data, "ensure_month_totals") as ensure:
                ride_data.prepare()
            ensure.assert_called_once()
            self.assertEqual(cache.read_bytes(), b"unchanged cache")
            self.assertEqual(meta.read_text(), '{"unchanged": true}')

    def test_bundled_production_assets_are_complete_and_load_without_download(self):
        parquet = pq.ParquetFile(ride_data.CACHE)
        metadata = json.loads(ride_data.META.read_text())
        month_totals = json.loads(ride_data.MONTH_TOTALS.read_text())

        self.assertEqual(parquet.metadata.num_rows, 988_238)
        self.assertEqual(metadata["cleaned_rows"], parquet.metadata.num_rows)
        self.assertEqual(metadata["sampled_rows"], 1_000_000)
        self.assertEqual(metadata["source_rows"], 20_405_666)
        self.assertEqual(
            metadata["sampled_rows"] - metadata["cleaned_rows"],
            metadata["removed_wait_rows"],
        )
        self.assertEqual(month_totals["month"], "2025-01")
        self.assertEqual(
            month_totals["eligible_uber_rows"], metadata["eligible_uber_rows"]
        )
        self.assertEqual(
            month_totals["total_cleaned_uber_trips"], 15_177_101
        )
        self.assertTrue({
            "rider_wait_min", "pickup_delay_min", "PULocationID",
            "borough", "zone", "is_airport", "long_wait",
        }.issubset(parquet.schema_arrow.names))
        self.assertEqual(
            parquet.schema_arrow.field("is_airport").type, pa.bool_()
        )
        decoded_rows = sum(batch.num_rows for batch in parquet.iter_batches())
        self.assertEqual(decoded_rows, metadata["cleaned_rows"])

        with patch.object(ride_data, "FileLock"), patch.object(
            ride_data, "download", side_effect=AssertionError("unexpected download")
        ):
            ride_data.prepare()


if __name__ == "__main__":
    unittest.main()
