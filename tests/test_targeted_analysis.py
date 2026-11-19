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
        self.assertAlmostEqual(values["lost"], 2 / 3)
        self.assertAlmostEqual(values["risk"], 40 / 3)
        self.assertAlmostEqual(values["recovered"], .2)
        self.assertEqual(analysis.opportunity_values(frame, 60, .99, 1)["risk"], 0)
        self.assertEqual(analysis.opportunity_values(frame, 8, 0, 1)["lost"], 0)
        with self.assertRaises(ValueError):
            analysis.opportunity_values(frame, 8, 1, .3)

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


if __name__ == "__main__":
    unittest.main()
