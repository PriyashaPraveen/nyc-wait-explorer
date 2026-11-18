"""Offline runtime checks, separate from the configuration-only publishing tests."""

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
# Include lazy submodules used by the app, not just each package's top level.
IMPORT_GROUPS = (
    ("streamlit",),
    ("pandas",),
    ("numpy",),
    ("pyarrow", "pyarrow.compute", "pyarrow.parquet"),
    ("plotly", "plotly.graph_objects"),
    ("requests", "requests.adapters"),
    ("filelock",),
    ("ride_data",),
    ("ride_charts",),
    ("ride_pages",),
)

PROBE = r"""
import importlib
import importlib.abc
import os
from pathlib import Path
import sys

root = Path.cwd().resolve()

def offline_only(event, args):
    if event in {"socket.connect", "socket.connect_ex", "socket.getaddrinfo",
                 "socket.bind", "urllib.Request"}:
        raise RuntimeError("Offline smoke check blocked network/server access")
    if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
        path = Path(os.fsdecode(args[0])).resolve()
        if path.is_relative_to(root / "generated-artifacts"):
            raise RuntimeError("Offline smoke check blocked dataset/cache access")

class NoApp(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname == "app":
            raise RuntimeError("Offline smoke check must not execute app.py")

sys.addaudithook(offline_only)
sys.meta_path.insert(0, NoApp())
for name in sys.argv[1:]:
    module = importlib.import_module(name)
    version = getattr(module, "__version__", "local/submodule")
    print(f"{name}: {version}", flush=True)
"""


def check_imports(modules, cwd=ROOT, timeout=45):
    """Use the invoking project interpreter and inherited project library paths."""
    command = [sys.executable, "-B", "-c", PROBE, *modules]
    label = ", ".join(modules)
    context = (
        f"Runtime import check for {label}\n"
        f"Python: {sys.executable} ({sys.version.split()[0]})\n"
        f"Working directory: {cwd}"
    )
    try:
        result = subprocess.run(
            command, cwd=cwd, capture_output=True, text=True, timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        raise AssertionError(f"{context}\nImport timed out after {timeout}s") from exc
    if result.returncode:
        raise AssertionError(
            f"{context}\nImport failed (exit {result.returncode}). "
            "A required package may be missing or incompatible, or an import "
            "attempted forbidden startup/data access.\n"
            "Check the error below and requirements.txt in this project runtime; "
            "this check does not install or repair packages.\n"
            f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )
    return result.stdout.strip()


class RuntimeImportTests(unittest.TestCase):
    def test_installed_packages_and_import_safe_local_modules(self):
        # Subtests continue after a failure, reporting every broken import group.
        for modules in IMPORT_GROUPS:
            with self.subTest(modules=modules):
                report = check_imports(modules)
                print(report, flush=True)


class ImportProbeTests(unittest.TestCase):
    """Check failure reporting and safeguards without uninstalling real packages."""

    def test_missing_dependency_reports_module_and_interpreter(self):
        with self.assertRaises(AssertionError) as caught:
            check_imports(("_nyc_smoke_missing_dependency_",))
        message = str(caught.exception)
        self.assertIn("ModuleNotFoundError", message)
        self.assertIn("_nyc_smoke_missing_dependency_", message)
        self.assertIn(sys.executable, message)

    def check_fixture_failure(self, source, expected):
        with tempfile.TemporaryDirectory() as directory:
            fixture = Path(directory)
            (fixture / "probe_fixture.py").write_text(source)
            with self.assertRaises(AssertionError) as caught:
                check_imports(("probe_fixture",), cwd=fixture)
            self.assertIn(expected, str(caught.exception))

    def test_incompatible_dependency_preserves_original_error(self):
        self.check_fixture_failure(
            "raise ImportError('incompatible binary ABI fixture')",
            "ImportError: incompatible binary ABI fixture",
        )

    def test_network_is_blocked(self):
        self.check_fixture_failure(
            "import socket; socket.create_connection(('127.0.0.1', 9))",
            "Offline smoke check blocked network/server access",
        )

    def test_dataset_access_is_blocked(self):
        self.check_fixture_failure(
            "open('generated-artifacts/uber_jan2025_v1.parquet', 'wb')",
            "Offline smoke check blocked dataset/cache access",
        )

    def test_app_entry_point_is_not_imported(self):
        self.check_fixture_failure(
            "import app",
            "Offline smoke check must not execute app.py",
        )

    def test_native_crash_reports_exit_code_and_stderr(self):
        result = subprocess.CompletedProcess([], -11, "", "native crash fixture")
        with patch.object(subprocess, "run", return_value=result):
            with self.assertRaisesRegex(AssertionError, "exit -11") as caught:
                check_imports(("numpy",))
        self.assertIn("native crash fixture", str(caught.exception))

    def test_hung_import_reports_timeout(self):
        with patch.object(subprocess, "run", side_effect=subprocess.TimeoutExpired([], 1)):
            with self.assertRaisesRegex(AssertionError, "timed out after 1s"):
                check_imports(("numpy",), timeout=1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
