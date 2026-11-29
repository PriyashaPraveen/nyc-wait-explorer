"""Offline publishing checks; never execute the configured build/run commands."""

import copy
from fnmatch import fnmatchcase
from pathlib import Path
import shlex
import tomllib
import unittest


ROOT = Path(__file__).resolve().parents[1]
ARTIFACT = ROOT / "artifacts/nyc-wait-explorer"
CONFIG = ARTIFACT / ".replit-artifact/artifact.toml"
REQUIRED_RELEASE_FILES = (
    "app.py", "ride_data.py", "ride_pages.py", "ride_charts.py", "ride_analysis.py",
    "requirements.txt",
)
RAW_RELEASE_FIXTURES = (
    "generated-artifacts/raw/trips.parquet",
    "generated-artifacts/raw/2025/01/trips.parquet",
    "generated-artifacts/raw/README.txt",
)


def release_excludes(ignore_text, path):
    """Evaluate the project's supported Dockerignore-style rules, offline.

    Paths are relative to the package root, not the artifact directory. Match
    directory ancestors as well as files, and apply rules in order (last wins).
    This deliberately isn't a full publishing engine: unfamiliar syntax fails
    closed so extending .replitignore requires extending these fixtures too.
    """
    def matches(pattern, parts):
        if not pattern:
            return not parts
        if pattern[0] == "**":
            return (matches(pattern[1:], parts)
                    or bool(parts) and matches(pattern, parts[1:]))
        return (bool(parts) and fnmatchcase(parts[0], pattern[0])
                and matches(pattern[1:], parts[1:]))

    parts = tuple(path.split("/"))
    excluded = False
    for line_number, line in enumerate(ignore_text.splitlines(), 1):
        rule = line.strip()
        if not rule or rule.startswith("#"):
            continue
        negated = rule.startswith("!")
        rule = rule[1:] if negated else rule
        rule = rule.strip("/")
        pattern = tuple(rule.split("/"))
        if (not rule or any(char in rule for char in "\\[]!#")
                or any(part in ("", ".", "..") for part in pattern)
                or any("**" in part and part != "**" for part in pattern)):
            raise AssertionError(
                f"Unsupported .replitignore syntax on line {line_number}: {line!r}; "
                "extend the offline packaging check before changing this rule"
            )
        if any(matches(pattern, parts[:end]) for end in range(1, len(parts) + 1)):
            excluded = not negated
    return excluded


def check_release_contents(ignore_text):
    """Check inclusion policy without scanning caches or creating an archive."""
    missing = [name for name in REQUIRED_RELEASE_FILES
               if release_excludes(ignore_text, name)]
    if missing:
        raise AssertionError(
            ".replitignore excludes required release files: " + ", ".join(missing)
        )
    included_raw = [name for name in RAW_RELEASE_FIXTURES
                    if not release_excludes(ignore_text, name)]
    if included_raw:
        raise AssertionError(
            ".replitignore must exclude generated-artifacts/raw/ and all its "
            "contents; included fixture paths: " + ", ".join(included_raw)
        )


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


class ReleasePackageTests(unittest.TestCase):
    def test_requirements_have_no_duplicate_entries(self):
        requirements = [
            line.strip().lower()
            for line in (ROOT / "requirements.txt").read_text().splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        ]
        self.assertEqual(len(requirements), len(set(requirements)))

    def test_deployment_config_has_no_secrets_or_file_watching(self):
        config = ROOT / ".streamlit/config.toml"
        self.assertTrue(config.is_file())
        parsed = tomllib.loads(config.read_text())
        self.assertEqual(parsed["server"]["fileWatcherType"], "none")
        self.assertFalse(parsed["browser"]["gatherUsageStats"])

    def test_required_sources_exist_and_survive_publishing_exclusions(self):
        for name in REQUIRED_RELEASE_FILES:
            with self.subTest(file=name):
                self.assertTrue((ROOT / name).is_file(),
                                f"Missing required release file: {name}")
        check_release_contents((ROOT / ".replitignore").read_text(encoding="utf-8"))

    def test_rejects_exclusion_of_each_required_file(self):
        for name in REQUIRED_RELEASE_FILES:
            with self.subTest(file=name), self.assertRaisesRegex(
                AssertionError, "excludes required release files"
            ):
                check_release_contents(f"/generated-artifacts/raw/\n/{name}\n")

    def test_rejects_broad_source_exclusions(self):
        for rule in ("*.py", "**/*.py", "ride_*.py", "*", "**", "*.txt"):
            with self.subTest(rule=rule), self.assertRaisesRegex(
                AssertionError, "excludes required release files"
            ):
                check_release_contents(f"/generated-artifacts/raw/\n{rule}\n")

    def test_rejects_missing_partial_or_negated_raw_exclusions(self):
        for rules in (
            "", "# /generated-artifacts/raw/\n",
            "/generated-artifacts/raw/*.parquet",
            "/generated-artifacts/raw/\n!generated-artifacts/raw/2025/01/trips.parquet",
        ):
            with self.subTest(rules=rules), self.assertRaisesRegex(
                AssertionError, "must exclude generated-artifacts/raw/"
            ):
                check_release_contents(rules)

    def test_supports_comments_whitespace_and_ordered_negation(self):
        check_release_contents(
            "  # Exclude local data, not runtime sources\n\n"
            " *.py \n*.txt\n"
            + "\n".join(f"!/{name}" for name in REQUIRED_RELEASE_FILES)
            + "\n /generated-artifacts/raw/ \n"
        )
        with self.assertRaisesRegex(AssertionError, "app.py"):
            check_release_contents(
                "/generated-artifacts/raw/\n*.py\n!app.py\napp.py\n"
            )

    def test_directory_boundaries_and_glob_matching(self):
        cases = (
            ("/generated-artifacts/raw/", "generated-artifacts/raw/a/b.parquet", True),
            ("/generated-artifacts/raw/", "generated-artifacts/rawish/a.parquet", False),
            ("/generated-artifacts/raw/", "other/generated-artifacts/raw/a", False),
            ("*.py", "nested/app.py", False),
            ("**/*.py", "nested/app.py", True),
            ("ride_????.py", "ride_data.py", True),
            ("__pycache__/", "__pycache__/app.pyc", True),
            ("*.pyc", "app.pyc", True),
        )
        for rules, path, expected in cases:
            with self.subTest(rules=rules, path=path):
                self.assertEqual(release_excludes(rules, path), expected)

    def test_unmodeled_ignore_syntax_fails_explicitly(self):
        for rule in ("[ar]*.py", r"\!app.py", "!", "foo/**bar", "a/../app.py"):
            with self.subTest(rule=rule), self.assertRaisesRegex(
                AssertionError, "Unsupported .replitignore syntax"
            ):
                check_release_contents(f"/generated-artifacts/raw/\n{rule}\n")


if __name__ == "__main__":
    unittest.main()
