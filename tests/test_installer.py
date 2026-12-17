import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
DESTINATION_NAME = ".dotfiles"
URL = "https://github.com/conao3/dotfiles.git"
SHELLS = tuple(shutil.which(shell) for shell in ("sh", "bash"))

RECORDER = """import json
import os
from pathlib import Path
import sys

kind, *args = sys.argv[1:]
with Path(os.environ["CALLS"]).open("a", encoding="utf-8") as stream:
    stream.write(json.dumps([kind, os.getcwd(), args]) + "\\n")
status = int(os.environ.get(kind.upper() + "_STATUS", "0"))
if kind == "git" and status == 0:
    Path(args[-1]).mkdir()
sys.exit(status)
"""


class InstallerTests(unittest.TestCase):
    def setUp(self):
        # Keep all files within a disposable directory in this checkout.
        self.temp = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.home = self.root / "home with spaces"
        self.home.mkdir()
        self.destination = self.home / DESTINATION_NAME
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.calls = self.root / "calls.jsonl"
        recorder = self.root / "record.py"
        recorder.write_text(RECORDER, encoding="utf-8")
        for tool in ("git", "make"):
            mock = self.bin / tool
            mock.write_text(
                '#!/bin/sh\nexec "$TEST_PYTHON" "$TEST_RECORDER" '
                + tool
                + ' "$@"\n',
                encoding="utf-8",
            )
            mock.chmod(0o700)
        self.env = {
            "HOME": str(self.home),
            "PATH": str(self.bin),
            "CALLS": str(self.calls),
            "TEST_PYTHON": sys.executable,
            "TEST_RECORDER": str(recorder),
        }

    def install(self, shell, **env):
        return subprocess.run(
            [shell, str(ROOT / "install.sh")],
            cwd=self.root,
            env=self.env | env,
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )

    def call_records(self):
        if not self.calls.exists():
            return []
        return [json.loads(line) for line in self.calls.read_text().splitlines()]

    def test_successful_install_preserves_spaces_and_order(self):
        for shell in SHELLS:
            with self.subTest(shell=shell):
                result = self.install(shell, HOME=str(self.home) + "/")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(
                    self.call_records(),
                    [
                        [
                            "git",
                            str(self.root),
                            ["clone", "--depth", "1", "--", URL, str(self.destination)],
                        ],
                        ["make", str(self.destination), []],
                    ],
                )
                self.destination.rmdir()
                self.calls.unlink()

    def test_clone_failure_stops_before_make(self):
        result = self.install(SHELLS[0], GIT_STATUS="27")
        self.assertEqual(result.returncode, 27, result.stderr)
        self.assertEqual([record[0] for record in self.call_records()], ["git"])

    def test_make_failure_is_propagated(self):
        result = self.install(SHELLS[0], MAKE_STATUS="29")
        self.assertEqual(result.returncode, 29, result.stderr)
        self.assertEqual([record[0] for record in self.call_records()], ["git", "make"])

    def test_existing_destination_does_not_run_any_command(self):
        self.destination.mkdir()
        marker = self.destination / "keep"
        marker.write_text("existing checkout", encoding="utf-8")
        result = self.install(SHELLS[0])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("already exists", result.stderr)
        self.assertEqual(marker.read_text(), "existing checkout")
        self.assertFalse(self.calls.exists())

    def test_dangling_destination_symlink_is_rejected(self):
        self.destination.symlink_to(self.root / "missing")
        result = self.install(SHELLS[0])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("already exists", result.stderr)
        self.assertTrue(self.destination.is_symlink())
        self.assertFalse(self.calls.exists())

    def test_missing_required_tool_is_reported_before_cloning(self):
        (self.bin / "make").unlink()
        result = self.install(SHELLS[0])
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("required command not found: make", result.stderr)
        self.assertFalse(self.calls.exists())

    def test_empty_or_relative_home_is_rejected(self):
        for home in ("", "relative"):
            with self.subTest(home=home):
                result = self.install(SHELLS[0], HOME=home)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("HOME must be set", result.stderr)
                self.assertFalse(self.calls.exists())
