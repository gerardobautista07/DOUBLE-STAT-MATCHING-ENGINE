import os
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

SCRIPT = Path("data/publish.sh").resolve()


class Publication(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.remote = self.root / "remote.git"
        self.work = self.root / "job"
        self.other = self.root / "other"
        self.git(self.root, "init", "--bare", "-b", "main", self.remote)
        self.git(self.root, "clone", self.remote, self.other)
        self.add("reports/ledger/first")
        self.git(self.root, "clone", "--depth=1", self.remote.as_uri(), self.work)
        (self.work / "reports/operation").mkdir()
        (self.work / "reports/operation/report").write_text("daily")

    def git(self, path, *args):
        subprocess.run(
            ["git", "-c", "user.name=Test", "-c", "user.email=t@example.org", *args],
            cwd=path,
            capture_output=True,
            check=True,
        )

    def add(self, name):
        f = self.other / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("original")
        self.git(self.other, "add", ".")
        self.git(self.other, "commit", "-m", "other")
        self.git(self.other, "push")

    def publish(self, mode="daily"):
        return subprocess.run(
            ["bash", SCRIPT, mode],
            cwd=self.work,
            env=dict(os.environ, GITHUB_RUN_ID="test"),
            capture_output=True,
            text=True,
        )

    def test_disjoint_push(self):
        self.add("reports/weekly/weekly.json")
        proc = self.publish()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.git(self.other, "pull", "--ff-only")
        for path in (
            "reports/operation/report",
            "reports/weekly/weekly.json",
            "reports/ledger/first",
        ):
            self.assertTrue((self.other / path).is_file())

    def test_stop_weekly_if_ledger_changed(self):
        self.add("reports/ledger/second")
        folder = self.work / "reports/weekly"
        folder.mkdir()
        for name in ("weekly.md", "weekly.json", "starts.json", "start_errors.json"):
            (folder / name).write_text("stale")
        self.assertEqual(self.publish("weekly").returncode, 6)

    def test_no_overwrite(self):
        (self.work / "reports/ledger/first").write_text("changed")
        self.assertEqual(self.publish().returncode, 4)

    def test_retry_after_push_rejected_once(self):
        hooks = self.remote / "hooks"
        hook = hooks / "pre-receive"
        hook.write_text(
            "#!/bin/sh\nif ! test -f attempted; then touch attempted; exit 1; fi\n"
        )
        hook.chmod(0o755)
        result = self.publish()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("attempt=2", result.stdout)

    def test_limit_three_attempts(self):
        hook = self.remote / "hooks/pre-receive"
        hook.write_text("#!/bin/sh\nexit 1\n")
        hook.chmod(0o755)
        result = self.publish()
        self.assertEqual(result.returncode, 7)
        self.assertEqual(result.stdout.count("attempt="), 3)
