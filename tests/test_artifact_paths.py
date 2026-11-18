"""Offline publishing checks; never execute the configured build/run commands."""

import copy
from pathlib import Path
import shlex
import tomllib
import unittest


ROOT = Path(__file__).resolve().parents[1]
ARTIFACT = ROOT / "artifacts/nyc-wait-explorer"
CONFIG = ARTIFACT / ".replit-artifact/artifact.toml"


def command_args(command):
    """Read supported artifact command forms without invoking a shell."""
    if isinstance(command, dict):
        command = command["args"]
    args = shlex.split(command) if isinstance(command, str) else list(command)
    if args[:2] == ["sh", "-c"] and len(args) == 3:
        args = shlex.split(args[2])
    # Fail closed rather than pretending to understand compound shell commands.
    if any(any(char in arg for char in ";|&`\n<>") for arg in args):
        raise AssertionError("Compound shell commands need an explicit test update")
    return args


def option_value(args, *names):
    values = []
    for index, arg in enumerate(args):
        for name in names:
            if arg == name:
                if index + 1 == len(args):
                    raise AssertionError(f"Missing value for {name}")
                values.append(args[index + 1])
            elif arg.startswith(name + "="):
                values.append(arg.split("=", 1)[1])
    if len(values) != 1:
        raise AssertionError(f"Expected exactly one {'/'.join(names)} option")
    return values[0]


def resolved_path(cwd, value):
    path = Path(value)
    if path.is_absolute() or "$" in value or "~" in value:
        raise AssertionError(f"Expected a portable relative path, got {value!r}")
    return (cwd / path).resolve()


class ArtifactPathTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with CONFIG.open("rb") as file:
            config = tomllib.load(file)
        cls.service = next(s for s in config["services"] if s["name"] == "web")
        with (ROOT / ".replit").open("rb") as file:
            modules = tomllib.load(file)["modules"]
        cls.python_version = next(m.removeprefix("python-") for m in modules
                                  if m.startswith("python-"))

    def check_run(self, command, cwd):
        args = command_args(command)
        self.assertEqual(args[:4], ["python", "-m", "streamlit", "run"])
        self.assertGreater(len(args), 4, "Streamlit needs an app entry point")
        entry = resolved_path(cwd, args[4])
        self.assertEqual(entry, ROOT / "app.py", f"Wrong entry point from {cwd}")
        self.assertTrue(entry.is_file(), f"Missing entry point: {entry}")

    def check_build(self, command):
        args = command_args(command)
        # The existing publishing command overrides pip's inherited user setting.
        if args[0] == "PIP_USER=0":
            args = args[1:]
        if args[:3] == ["python", "-m", "pip"]:
            args = args[3:]
        else:
            self.assertEqual(args[0], "pip", "Expected a pip dependency install")
            args = args[1:]
        self.assertEqual(args[0], "install")
        forbidden = {"--break-system-packages", "--user", "--prefix", "--root"}
        self.assertFalse(forbidden.intersection(a.split("=")[0] for a in args),
                         "Do not bypass interpreter protection or redirect installation")
        requirements = resolved_path(ROOT, option_value(args, "-r", "--requirement"))
        self.assertEqual(requirements, ROOT / "requirements.txt")
        self.assertTrue(requirements.is_file(), f"Missing requirements: {requirements}")
        target = resolved_path(ROOT, option_value(args, "--target", "-t"))
        expected = ROOT / f".pythonlibs/lib/python{self.python_version}/site-packages"
        self.assertEqual(target, expected, "Install into the project runtime libraries")
        # The target need not exist yet on a clean publishing build.

    def test_production_paths_from_project_root(self):
        self.check_build(self.service["production"]["build"])
        self.check_run(self.service["production"]["run"], ROOT)

    def test_development_paths_from_artifact_directory(self):
        self.check_run(self.service["development"]["run"], ARTIFACT)

    def test_preview_entry_point_cannot_be_reused_in_production(self):
        with self.assertRaises(AssertionError):
            self.check_run(self.service["development"]["run"], ROOT)

    def test_production_entry_point_cannot_be_reused_in_preview(self):
        with self.assertRaises(AssertionError):
            self.check_run(self.service["production"]["run"], ARTIFACT)

    def test_rejects_broken_requirements_and_unsafe_install_targets(self):
        base = ["pip", "install", "--target",
                f".pythonlibs/lib/python{self.python_version}/site-packages",
                "-r", "requirements.txt"]
        broken_requirements = copy.copy(base)
        broken_requirements[-1] = "../../requirements.txt"
        system_target = copy.copy(base)
        system_target[3] = "/usr/lib/python3.11/site-packages"
        wrong_runtime = copy.copy(base)
        wrong_runtime[3] = ".pythonlibs/lib/python0.0/site-packages"
        for command in (
            broken_requirements, system_target, wrong_runtime,
            ["pip", "install", "-r", "requirements.txt"],
            ["python", "-m", "pip", "install", "-r", "requirements.txt"],
            base + ["--break-system-packages"],
            base + ["--user"],
        ):
            with self.subTest(command=command), self.assertRaises(AssertionError):
                self.check_build(command)

    def test_supported_command_forms(self):
        for command in (
            "python -m pip install --target=.pythonlibs/lib/python"
            f"{self.python_version}/site-packages --requirement=requirements.txt",
            {"args": self.service["production"]["build"]},
        ):
            with self.subTest(command=command):
                self.check_build(command)

    def test_rejects_shell_side_effects(self):
        with self.assertRaises(AssertionError):
            command_args("pip install -r requirements.txt && echo unsafe")


if __name__ == "__main__":
    unittest.main()
