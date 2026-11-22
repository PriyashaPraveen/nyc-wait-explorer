"""Offline cache-format check using only tiny, in-memory trip fixtures."""

from io import BytesIO
import unittest

import pandas as pd
from pandas.testing import assert_frame_equal

from ride_data import COLUMNS, derive


class ParquetRoundTripTests(unittest.TestCase):
    def test_derived_trip_cache_preserves_columns_values_and_dtypes(self):
        trips = pd.DataFrame({
            "hvfhs_license_num": ["HV0003"] * 3,
            "request_datetime": pd.to_datetime([
                "2025-01-03 21:00:00", "2025-01-06 12:00:00",
                "2025-01-07 09:00:00",
            ]),
            "on_scene_datetime": pd.to_datetime([
                "2025-01-03 21:10:00", "2025-01-06 12:02:30",
                "2025-01-07 09:05:00",
            ]),
            "pickup_datetime": pd.to_datetime([
                "2025-01-03 21:11:00", "2025-01-06 12:03:00", None,
            ]),
            "PULocationID": [132, 100, 999],
            "DOLocationID": [100, 132, 100],
            "trip_miles": [12.5, 1.25, float("nan")],
            "base_passenger_fare": [42.75, 8.5, float("nan")],
        })
        zones = pd.DataFrame({
            "LocationID": [132, 100],
            "Borough": ["Queens", "Manhattan"],
            "Zone": ["JFK Airport", "Garment District"],
        })
        # Use the real, pure transformation, never prepare()/load() or disk caches.
        expected = derive(trips, zones)
        required_columns = set(COLUMNS) | {
            "rider_wait_min", "pickup_delay_min", "hour", "day_of_week",
            "is_weekend_night", "borough", "zone", "is_airport",
            "long_wait", "trip_length",
        }
        self.assertEqual(set(expected.columns), required_columns)
        self.assertEqual(len(expected), 3)
        for column in ("request_datetime", "on_scene_datetime", "pickup_datetime"):
            self.assertTrue(pd.api.types.is_datetime64_any_dtype(expected[column]))
        for column in ("borough", "zone", "day_of_week", "trip_length"):
            self.assertIsInstance(expected[column].dtype, pd.CategoricalDtype)
        for column in ("is_weekend_night", "is_airport", "long_wait"):
            self.assertEqual(expected[column].dtype, "bool")
            self.assertEqual(set(expected[column]), {True, False})
        self.assertEqual(expected["hour"].dtype, "int8")
        for column in ("PULocationID", "DOLocationID"):
            self.assertTrue(pd.api.types.is_integer_dtype(expected[column]))
        for column in (
            "trip_miles", "base_passenger_fare", "rider_wait_min", "pickup_delay_min",
        ):
            self.assertTrue(pd.api.types.is_float_dtype(expected[column]))

        with BytesIO() as buffer:
            expected.to_parquet(buffer, engine="pyarrow", index=False)
            buffer.seek(0)
            actual = pd.read_parquet(buffer, engine="pyarrow")

        self.assertEqual(set(actual.columns), required_columns)
        # Parquet preserves categories but not pandas StringDtype for their labels.
        # Normalize only label storage, retaining category values/order/ordered flag.
        for column in ("borough", "zone", "day_of_week", "trip_length"):
            self.assertIsInstance(actual[column].dtype, pd.CategoricalDtype)
            expected[column] = expected[column].cat.rename_categories(
                expected[column].cat.categories.astype(object)
            )
        # Includes nulls, timestamps, category metadata, numeric widths and order.
        assert_frame_equal(actual, expected, check_exact=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
