"""End-to-end CLI tests: offline briefing, stepwise flow, history, prune,
failure modes, determinism. All runs are offline (no network in CI)."""
import filecmp
import os
import subprocess
import sys
import tempfile
import unittest

from util import FIXTURES, REPO_ROOT

STAMP = "20261202T120000Z"


def run_desk(*args, cwd=REPO_ROOT):
    return subprocess.run(
        [sys.executable, os.path.join(REPO_ROOT, "desk.py"), *args],
        capture_output=True, text=True, cwd=cwd, timeout=120,
    )


class BriefingCommandTests(unittest.TestCase):
    def test_offline_briefing_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "briefing.md")
            result = run_desk(
                "briefing", "--offline", FIXTURES,
                "--topic", "electric vehicles", "--window", "daily",
                "--stamp", STAMP, "--data-dir", tmp, "--out", out,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(os.path.isfile(out))
            text = open(out, encoding="utf-8").read()
            self.assertIn("Social Intelligence Briefing", text)
            self.assertIn("electric vehicles", text)
            snap = os.path.join(tmp, "electric-vehicles", STAMP,
                                "snapshot.json")
            self.assertTrue(os.path.isfile(snap))
            self.assertTrue(os.path.isfile(
                os.path.join(tmp, "electric-vehicles", STAMP, "analysis.json")))

    def test_briefing_is_deterministic(self):
        with tempfile.TemporaryDirectory() as tmp:
            out1 = os.path.join(tmp, "one.md")
            out2 = os.path.join(tmp, "two.md")
            for out in (out1, out2):
                result = run_desk(
                    "briefing", "--offline", FIXTURES,
                    "--topic", "electric vehicles", "--stamp", STAMP,
                    "--data-dir", os.path.join(tmp, "data"), "--out", out,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(filecmp.cmp(out1, out2, shallow=False))

    def test_all_sources_failing_exits_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            empty = os.path.join(tmp, "empty-fixtures")
            os.makedirs(empty)
            result = run_desk(
                "briefing", "--offline", empty, "--topic", "x",
                "--stamp", STAMP, "--data-dir", os.path.join(tmp, "data"),
            )
            self.assertEqual(result.returncode, 2)
            self.assertIn("fixture missing", result.stderr)

    def test_unknown_source_exits_3(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_desk(
                "briefing", "--offline", FIXTURES, "--topic", "x",
                "--sources", "twitter", "--stamp", STAMP,
                "--data-dir", os.path.join(tmp, "data"),
            )
            self.assertEqual(result.returncode, 3)

    def test_bad_stamp_is_a_usage_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_desk(
                "briefing", "--offline", FIXTURES, "--topic", "x",
                "--stamp", "not-a-stamp",
                "--data-dir", os.path.join(tmp, "data"),
            )
            self.assertEqual(result.returncode, 64)

    def test_unknown_flag_is_a_usage_error_with_exit_64(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_desk(
                "briefing", "--nope",
                "--data-dir", os.path.join(tmp, "data"),
            )
            self.assertEqual(result.returncode, 64)

    def test_corrupt_snapshot_fails_cleanly(self):
        with tempfile.TemporaryDirectory() as tmp:
            stamp_dir = os.path.join(tmp, "t", STAMP)
            os.makedirs(stamp_dir)
            with open(os.path.join(stamp_dir, "snapshot.json"), "w") as fh:
                fh.write("{ this is not json")
            result = run_desk("report", "--topic", "t", "--data-dir", tmp)
            self.assertEqual(result.returncode, 3)
            self.assertIn("cannot read snapshot", result.stderr)

    def test_malformed_snapshot_item_fails_cleanly(self):
        import json as _json
        with tempfile.TemporaryDirectory() as tmp:
            stamp_dir = os.path.join(tmp, "t", STAMP)
            os.makedirs(stamp_dir)
            with open(os.path.join(stamp_dir, "snapshot.json"), "w") as fh:
                _json.dump({"stamp": STAMP, "items": [{"title": "x"}]}, fh)
            result = run_desk("analyze", "--topic", "t", "--data-dir", tmp)
            self.assertEqual(result.returncode, 3)
            self.assertIn("malformed item", result.stderr)

    def test_weekly_window_label(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "briefing.md")
            result = run_desk(
                "briefing", "--offline", FIXTURES,
                "--topic", "electric vehicles", "--window", "weekly",
                "--stamp", STAMP, "--data-dir", tmp, "--out", out,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Weekly", open(out, encoding="utf-8").read())


class StepwiseCommandTests(unittest.TestCase):
    def test_collect_analyze_report_matches_one_shot(self):
        with tempfile.TemporaryDirectory() as tmp:
            step_dir = os.path.join(tmp, "step")
            one_dir = os.path.join(tmp, "one")
            result = run_desk(
                "collect", "--offline", FIXTURES, "--topic", "electric vehicles",
                "--stamp", STAMP, "--data-dir", step_dir,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            result = run_desk(
                "analyze", "--topic", "electric vehicles", "--data-dir", step_dir,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            result = run_desk(
                "report", "--topic", "electric vehicles", "--data-dir", step_dir,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            result = run_desk(
                "briefing", "--offline", FIXTURES,
                "--topic", "electric vehicles", "--stamp", STAMP,
                "--data-dir", one_dir, "--compare", "none",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            stepped = open(os.path.join(step_dir, "electric-vehicles",
                                        STAMP, "briefing.md"),
                           encoding="utf-8").read()
            oneshot = open(os.path.join(one_dir, "electric-vehicles",
                                        STAMP, "briefing.md"),
                           encoding="utf-8").read()
            self.assertEqual(stepped, oneshot)

    def test_analyze_without_snapshots_fails_cleanly(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = run_desk("analyze", "--topic", "nothing",
                              "--data-dir", tmp)
            self.assertEqual(result.returncode, 3)
            self.assertIn("no snapshots", result.stderr)


class HistoryCommandTests(unittest.TestCase):
    def test_history_lists_and_prunes(self):
        with tempfile.TemporaryDirectory() as tmp:
            for stamp in (STAMP, "20200101T000000Z"):
                result = run_desk(
                    "briefing", "--offline", FIXTURES,
                    "--topic", "electric vehicles", "--stamp", stamp,
                    "--data-dir", tmp, "--compare", "none",
                )
                self.assertEqual(result.returncode, 0, result.stderr)
            result = run_desk("history", "--data-dir", tmp)
            self.assertEqual(result.returncode, 0)
            self.assertIn("2 snapshot(s)", result.stdout)
            result = run_desk("history", "--data-dir", tmp, "--prune-days", "30")
            self.assertIn("pruned", result.stdout)
            result = run_desk("history", "--data-dir", tmp)
            self.assertIn("1 snapshot(s)", result.stdout)


class SelfcheckCommandTests(unittest.TestCase):
    def test_selfcheck_passes(self):
        result = run_desk("selfcheck")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("invariants passed", result.stdout)


class VersionTests(unittest.TestCase):
    def test_version_flag(self):
        result = run_desk("--version")
        self.assertIn(desk_version(), result.stdout)


def desk_version():
    sys.path.insert(0, REPO_ROOT)
    import desk  # noqa: E402
    return f"signal-desk {desk.VERSION}"


if __name__ == "__main__":
    unittest.main()
