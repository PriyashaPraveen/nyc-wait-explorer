"""Check actual Streamlit CLI parsing and watcher scope without starting a server."""

import os
from pathlib import Path
import shlex
import subprocess
import tomllib
import unittest
from unittest.mock import patch

from click.testing import CliRunner
from streamlit import config
from streamlit.watcher.folder_black_list import FolderBlackList
from streamlit.watcher.path_watcher import (
    NoOpPathWatcher,
    get_default_path_watcher_class,
)
from streamlit.watcher.polling_path_watcher import PollingPathWatcher
from streamlit.web import cli


ROOT = Path(__file__).resolve().parents[1]
ARTIFACT = ROOT / "artifacts/nyc-wait-explorer"


class StreamlitWatchingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with (ARTIFACT / ".replit-artifact/artifact.toml").open("rb") as file:
            cls.service = tomllib.load(file)["services"][0]

    def load_command_config(self, mode, cwd):
        command = self.service[mode]["run"]
        args = shlex.split(command) if isinstance(command, str) else list(command)
        self.assertEqual(args[:3], ["python", "-m", "streamlit"])
        args = ["23964" if arg == "$PORT" else arg for arg in args[3:]]
        previous_cwd = Path.cwd()
        try:
            os.chdir(cwd)
            # Parse the real CLI flags, but do not launch a server or run app.py.
            with patch("streamlit.web.bootstrap.run") as run:
                result = CliRunner().invoke(cli.main, args)
            self.assertEqual(result.exit_code, 0, result.output or str(result.exception))
            run.assert_called_once()
        finally:
            os.chdir(previous_cwd)
        self.addCleanup(config.get_config_options, force_reparse=True)

    def test_preview_polls_sources_and_excludes_non_app_trees(self):
        self.load_command_config("development", ARTIFACT)
        self.assertIs(get_default_path_watcher_class(), PollingPathWatcher)
        self.assertEqual(config.get_option("server.folderWatchList"), [],
                         "Do not recursively poll extra directories")
        excluded = FolderBlackList(config.get_option("server.folderWatchBlacklist"))
        for folder in (
            "generated-artifacts/raw", "node_modules/package",
            ".pythonlibs/lib/python3.11/site-packages", "__pycache__",
            "artifacts/mockup-sandbox/src", "artifacts/api-server/src",
            "artifacts/nyc-wait-explorer/src", "lib", "scripts", "tests", "dist",
        ):
            with self.subTest(folder=folder):
                self.assertTrue(excluded.is_blacklisted(str(ROOT / folder / "file.py")))
        for filename in ("app.py", "ride_data.py", "ride_pages.py", "ride_charts.py"):
            with self.subTest(filename=filename):
                self.assertFalse(excluded.is_blacklisted(str(ROOT / filename)))

    def test_production_does_not_watch_files(self):
        self.load_command_config("production", ROOT)
        self.assertIs(get_default_path_watcher_class(), NoOpPathWatcher)

    def test_preview_shell_preserves_exclusion_globs(self):
        command = self.service["development"]["run"]
        self.assertIsInstance(command, str, "Quote globs in the managed shell command")
        # Replace only the python executable with a shell function that prints
        # its arguments. This exercises shell expansion without running the app.
        result = subprocess.run(
            ["sh", "-c", "PORT=23964; python() { printf '%s\\n' \"$@\"; }; " + command],
            cwd=ARTIFACT, capture_output=True, text=True, check=True,
        )
        expected = ["23964" if arg == "$PORT" else arg
                    for arg in shlex.split(command)[1:]]
        self.assertEqual(result.stdout.splitlines(), expected)


if __name__ == "__main__":
    unittest.main()
