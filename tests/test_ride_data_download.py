"""Offline tests for publishing only completed TLC downloads."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, Mock, patch

from requests.exceptions import ChunkedEncodingError

import ride_data
from ride_data import download


URL = "https://example.invalid/trips.parquet"


def streaming_response(chunks, content_length=None):
    response = MagicMock()
    response.__enter__.return_value = response
    response.headers = (
        {} if content_length is None else {"Content-Length": str(content_length)}
    )
    response.iter_content.return_value = iter(chunks)
    return response


class DownloadTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.target = Path(directory.name) / "trips.parquet"
        self.partial = self.target.with_suffix(".parquet.part")
        self.progress = Mock()

        session_patch = patch("ride_data.requests.Session")
        self.session_factory = session_patch.start()
        self.addCleanup(session_patch.stop)
        self.get = self.session_factory.return_value.get

    def test_truncated_content_length_does_not_publish_target(self):
        self.get.return_value = streaming_response([b"abc", b"def"], content_length=9)

        with self.assertRaisesRegex(OSError, "download was incomplete"):
            download(URL, self.target, self.progress)

        self.assertFalse(self.target.exists())
        self.assertEqual(self.partial.read_bytes(), b"abcdef")
        self.get.assert_called_once()
        self.assertIs(self.get.call_args.kwargs["stream"], True)

    def test_interrupted_stream_does_not_publish_target_and_retry_replaces_partial(self):
        def interrupted_chunks():
            yield b"stale partial bytes"
            raise ChunkedEncodingError("connection interrupted")

        retry_chunks = [b"new", b" data"]
        retry_payload = b"".join(retry_chunks)
        self.get.side_effect = [
            streaming_response(interrupted_chunks()),
            streaming_response(retry_chunks, content_length=len(retry_payload)),
        ]

        with self.assertRaisesRegex(ChunkedEncodingError, "connection interrupted"):
            download(URL, self.target, self.progress)

        self.assertFalse(self.target.exists())
        self.assertEqual(self.partial.read_bytes(), b"stale partial bytes")

        download(URL, self.target, self.progress)

        self.assertEqual(self.get.call_count, 2)
        self.assertEqual(self.target.read_bytes(), retry_payload)
        self.assertFalse(self.partial.exists())

    def test_existing_complete_target_skips_network(self):
        payload = b"already downloaded"
        self.target.write_bytes(payload)

        download(URL, self.target, self.progress)

        self.session_factory.assert_not_called()
        self.assertEqual(self.target.read_bytes(), payload)
        self.assertFalse(self.partial.exists())

    def test_raw_source_cleanup_removes_only_source_files(self):
        with TemporaryDirectory() as directory:
            raw = Path(directory)
            trips = raw / "fhvhv_tripdata_2025-01.parquet"
            zones = raw / "taxi_zone_lookup.csv"
            keep = raw / "README.txt"
            trips.write_bytes(b"trips")
            zones.write_bytes(b"zones")
            keep.write_bytes(b"keep")
            with patch.object(ride_data, "RAW", raw):
                ride_data.remove_source_downloads()
            self.assertFalse(trips.exists())
            self.assertFalse(zones.exists())
            self.assertTrue(keep.exists())
