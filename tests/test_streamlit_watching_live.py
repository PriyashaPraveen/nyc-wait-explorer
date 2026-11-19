"""Exercise real polling/rerun notifications without starting the NYC app.

The child process owns Streamlit's global config, imported fixture modules, and
polling threads. Only CLI server startup is intercepted; the source watcher,
module discovery, filesystem changes, and rerun callbacks are real.
"""

import json
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import tomllib
import unittest


ROOT = Path(__file__).resolve().parents[1]
ARTIFACT = ROOT / "artifacts/nyc-wait-explorer"

PROBE = r"""
import json
import os
from pathlib import Path
from queue import Empty, Queue
import runpy
import sys
import time
from unittest.mock import patch

from click.testing import CliRunner
from streamlit.runtime.pages_manager import PagesManager
from streamlit.watcher.local_sources_watcher import LocalSourcesWatcher
from streamlit.watcher.polling_path_watcher import _POLLING_PERIOD_SECS
from streamlit.web import cli

fixture = Path.cwd()
main = fixture / "preview_fixture.py"
helper = fixture / "preview_helper.py"
generated = fixture / "generated-artifacts"
generated.mkdir()
payload = generated / "generated_payload.py"
data = generated / "sample.parquet"
main.write_text(
    "import preview_helper\n"
    "import generated_payload\n"
    "RESULT = preview_helper.VALUE\n"
)
helper.write_text("VALUE = 'initial'\n")
payload.write_text("VALUE = 'generated initial'\n")
data.write_bytes(b"disposable data, not a real parquet file")
sys.path[:0] = [str(fixture), str(generated)]

# Use the real Preview options, replacing only its script and unused port.
args = json.loads(sys.argv[1])
args[1] = str(main)
args = ["23965" if arg == "$PORT" else arg for arg in args]
with patch("streamlit.web.bootstrap.run") as startup:
    result = CliRunner().invoke(cli.main, args)
assert result.exit_code == 0, result.output or repr(result.exception)
startup.assert_called_once()

# Run only the disposable entry point to populate sys.modules, just as a script
# run does before Streamlit discovers the imported modules it needs to watch.
assert runpy.run_path(str(main))["RESULT"] == "initial"
events = Queue()
watcher = LocalSourcesWatcher(PagesManager(str(main)))
try:
    watcher.register_file_change_callback(events.put)
    watcher.update_watched_modules()

    def change(path, content):
        old_mtime = path.stat().st_mtime_ns
        path.write_bytes(content)
        # Avoid filesystem timestamp granularity causing a false negative.
        mtime = max(time.time_ns(), old_mtime + 2_000_000_000)
        os.utime(path, ns=(mtime, mtime))

    def expect_helper_change(label):
        try:
            changed = events.get(timeout=8)
        except Empty:
            raise AssertionError(f"{label}: helper edit produced no rerun callback")
        assert Path(changed).resolve() == helper, (
            f"{label}: unexpected rerun callback for {changed}"
        )
        print(label, flush=True)

    change(helper, b"VALUE = 'first source edit'\n")
    expect_helper_change("first helper edit detected")

    # Importing a Python payload makes this a meaningful exclusion test: without
    # the generated-artifacts blacklist this module would be watched. Also
    # exercise creation/modification/deletion of ordinary generated data.
    change(payload, b"VALUE = 'changed generated payload'\n")
    change(data, b"changed disposable data")
    extra = generated / "new-data.parquet"
    extra.write_bytes(b"new generated data")
    data.unlink()
    quiet_seconds = max(1.5, 5 * _POLLING_PERIOD_SECS)
    try:
        unexpected = events.get(timeout=quiet_seconds)
    except Empty:
        print("generated changes produced no rerun callback", flush=True)
    else:
        raise AssertionError(f"Generated changes triggered rerun for {unexpected}")

    # A second positive control rules out a stopped watcher falsely passing the
    # negative check. No callback is invoked directly and no polling is mocked.
    change(helper, b"VALUE = 'second source edit after generated changes'\n")
    expect_helper_change("second helper edit detected")
finally:
    watcher.close()
"""


class LiveStreamlitWatchingTests(unittest.TestCase):
    def test_preview_detects_imported_sources_but_ignores_generated_data(self):
        with (ARTIFACT / ".replit-artifact/artifact.toml").open("rb") as file:
            command = tomllib.load(file)["services"][0]["development"]["run"]
        args = shlex.split(command) if isinstance(command, str) else list(command)
        self.assertEqual(args[:3], ["python", "-m", "streamlit"])
        self.assertEqual(args[3], "run")

        # The parent owns cleanup even if the probe fails or times out.
        # subprocess.run kills and reaps the child on timeout, including its
        # polling threads. The probe starts no server or descendant processes.
        with tempfile.TemporaryDirectory(prefix="streamlit-preview-watch-") as directory:
            try:
                result = subprocess.run(
                    [sys.executable, "-B", "-c", PROBE, json.dumps(args[3:])],
                    cwd=directory,
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
            except subprocess.TimeoutExpired as exc:
                self.fail(
                    "Live Preview watcher check exceeded 30s; child was stopped.\n"
                    f"stdout:\n{exc.stdout}\nstderr:\n{exc.stderr}"
                )
            self.assertEqual(
                result.returncode, 0,
                f"Live Preview watcher check failed (exit {result.returncode}).\n"
                f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}",
            )
            for checkpoint in (
                "first helper edit detected",
                "generated changes produced no rerun callback",
                "second helper edit detected",
            ):
                self.assertIn(checkpoint, result.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
