"""Offline cutoff tests using only in-memory trip and zone fixtures."""
import unittest

import pandas as pd
from pandas.testing import assert_frame_equal

from ride_data import derive, zone_summary


def trip(case, request="2025-01-10 12:00:00", wait_seconds=300, **overrides):
    request_at = pd.Timestamp(request)
    arrival_at = request_at + pd.Timedelta(seconds=wait_seconds)
    return {
        "case": case,
        "request_datetime": request_at,
        "on_scene_datetime": arrival_at,
        "pickup_datetime": arrival_at + pd.Timedelta(minutes=1),
        "PULocationID": 2,
        "DOLocationID": 2,
        "trip_miles": 2.0,
        **overrides,
    }


class DeriveBoundaryTests(unittest.TestCase):
    def derive_cases(self, rows):
        trips = pd.DataFrame(rows).set_index("case", drop=False)
        zones = pd.DataFrame({
            "LocationID": [1, 2, 132, 138, 139],
            "Borough": ["EWR", "Queens", "Queens", "Queens", "Queens"],
            "Zone": ["Newark Airport", "Jamaica Bay", "JFK Airport",
                     "LaGuardia Airport", "Laurelton"],
        })
        original_trips = trips.copy(deep=True)
        original_zones = zones.copy(deep=True)
        result = derive(trips, zones)
        assert_frame_equal(trips, original_trips)
        assert_frame_equal(zones, original_zones)
        return result.set_index("case")

    def test_wait_cleaning_includes_zero_and_sixty_minutes(self):
        result = self.derive_cases([
            trip("below zero", wait_seconds=-1),
            trip("zero", wait_seconds=0),
            trip("sixty", wait_seconds=3600),
            trip("above sixty", wait_seconds=3601),
        ])
        self.assertEqual(result.rider_wait_min.to_dict(), {"zero": 0.0, "sixty": 60.0})

    def test_long_wait_is_strictly_more_than_eight_minutes(self):
        result = self.derive_cases([
            trip("just below", wait_seconds=479),
            trip("exactly eight", wait_seconds=480),
            trip("just above", wait_seconds=481),
        ])
        self.assertEqual(result.long_wait.to_dict(), {
            "just below": False, "exactly eight": False, "just above": True,
        })

    def test_missing_request_or_arrival_is_removed_but_missing_pickup_is_kept(self):
        result = self.derive_cases([
            trip("missing request", request_datetime=pd.NaT),
            trip("missing arrival", on_scene_datetime=pd.NaT),
            trip("missing pickup", pickup_datetime=pd.NaT),
            trip("complete trip"),
        ])
        self.assertEqual(result.rider_wait_min.to_dict(), {
            "missing pickup": 5.0, "complete trip": 5.0,
        })
        self.assertTrue(pd.isna(result.loc["missing pickup", "pickup_delay_min"]))
        self.assertEqual(result.loc["complete trip", "pickup_delay_min"], 1.0)

    def test_weekend_nights_use_request_time_and_stop_at_four(self):
        expected = {
            "2025-01-09 20:00:00": False,  # Thursday evening
            "2025-01-10 03:59:59": False,  # Friday morning
            "2025-01-10 19:59:59": False,
            "2025-01-10 20:00:00": True,
            "2025-01-10 23:59:59": True,
            "2025-01-11 00:00:00": True,
            "2025-01-11 03:59:59": True,
            "2025-01-11 04:00:00": False,
            "2025-01-11 19:59:59": False,
            "2025-01-11 20:00:00": True,
            "2025-01-11 23:59:59": True,
            "2025-01-12 00:00:00": True,
            "2025-01-12 03:59:59": True,
            "2025-01-12 04:00:00": False,
            "2025-01-12 20:00:00": False,
        }
        result = self.derive_cases([trip(at, request=at) for at in expected])
        self.assertEqual(result.is_weekend_night.to_dict(), expected)

    def test_airport_flag_uses_only_airport_pickup_ids(self):
        result = self.derive_cases([
            trip("Newark", PULocationID=1),
            trip("JFK", PULocationID=132),
            trip("LaGuardia", PULocationID=138),
            trip("other pickup", PULocationID=139),
            trip("airport dropoff only", DOLocationID=132),
        ])
        self.assertEqual(result.is_airport.to_dict(), {
            "Newark": True, "JFK": True, "LaGuardia": True,
            "other pickup": False, "airport dropoff only": False,
        })

    def test_distance_bins_include_upper_endpoints_and_label_invalid_values(self):
        cases = [
            ("negative", -0.0005, "Unknown distance"),
            ("missing", None, "Unknown distance"),
            ("zero", 0.0, "Short · 0–3 mi"),
            ("three", 3.0, "Short · 0–3 mi"),
            ("above three", 3.001, "Medium · >3–10 mi"),
            ("ten", 10.0, "Medium · >3–10 mi"),
            ("above ten", 10.001, "Long · >10 mi"),
        ]
        result = self.derive_cases([trip(case, trip_miles=miles) for case, miles, _ in cases])
        self.assertEqual(result.trip_length.to_dict(), {
            case: expected for case, _, expected in cases
        })


class ZoneSummaryBoundaryTests(unittest.TestCase):
    def test_minimum_count_is_inclusive(self):
        trips = pd.DataFrame({
            "PULocationID": [1, 2, 2, 3, 3, 3],
            "zone": pd.Categorical(["Below", "At", "At", "Above", "Above", "Above"]),
            "borough": pd.Categorical(["Queens"] * 6),
            "rider_wait_min": [30.0, 8.0, 12.0, 3.0, 4.0, 5.0],
            "long_wait": [True, False, True, False, False, False],
        })
        original = trips.copy(deep=True)
        result = zone_summary(trips, minimum=2)
        self.assertCountEqual(result.PULocationID, [2, 3])
        self.assertEqual(result.set_index("PULocationID").trips.to_dict(), {2: 2, 3: 3})
        assert_frame_equal(trips, original)
