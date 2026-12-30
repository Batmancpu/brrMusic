#!/usr/bin/env python3
"""Tests use real disposable Git histories; no network or Android build required."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from upstream_batch_plan import plan, count, BATCH_COMMIT_LIMIT


class Batches(unittest.TestCase):
    def setUp(self):
        self.original = Path.cwd()
        self.tmp = tempfile.TemporaryDirectory()
        os.chdir(self.tmp.name)
        self.git("init", "-b", "main")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "user.name", "test")
        self.git("commit", "--allow-empty", "-m", "base")
        self.base = self.git("rev-parse", "HEAD")
        self.commits = [self.base]

    def tearDown(self):
        os.chdir(self.original)
        self.tmp.cleanup()

    def git(self, *args):
        return subprocess.check_output(
            ["git", *args], text=True, stderr=subprocess.DEVNULL
        ).strip()

    def add(self, n):
        for i in range(n):
            self.git("commit", "--allow-empty", "-m", str(len(self.commits)))
            self.commits.append(self.git("rev-parse", "HEAD"))
        return self.commits[-1]

    def test_batch_policy_is_one_commit(self):
        self.assertEqual(BATCH_COMMIT_LIMIT, 1)

    def test_each_first_parent_commit_is_its_own_batch(self):
        tip = self.add(11)
        self.assertEqual(
            [size for _, size in plan(self.base, tip, self.base, "auto")],
            [1] * 11,
        )
        self.assertEqual(
            [size for _, size in plan(self.base, tip, self.base, "sync")],
            [1] * 11,
        )

    def test_release_boundary_stops_exactly_on_commit_50(self):
        tip = self.add(80)
        first = plan(self.base, tip, self.base, "auto")
        self.assertEqual([size for _, size in first], [1] * 50)
        self.assertEqual(first[-1][0], self.commits[50])

        second = plan(self.commits[48], tip, self.base, "auto")
        self.assertEqual(
            second,
            [(self.commits[49], 1), (self.commits[50], 1)],
        )

    def test_release_after_manual_sync(self):
        tip = self.add(60)
        self.assertEqual(plan(self.commits[55], tip, self.base, "auto"), [])

    def test_corrective_release_does_not_import_unrelated_upstream(self):
        tip = self.add(8)
        self.assertEqual(plan(self.base, tip, self.base, "corrective"), [])

    def test_manual_release_includes_every_commit_separately(self):
        tip = self.add(8)
        self.assertEqual(
            [size for _, size in plan(self.base, tip, self.base, "release")],
            [1] * 8,
        )

    def test_no_work(self):
        self.assertEqual(plan(self.base, self.base, self.base, "auto"), [])

    def test_49_and_50_commit_boundary(self):
        tip = self.add(50)
        before = plan(self.commits[48], self.commits[49], self.base, "auto")
        self.assertEqual(before, [(self.commits[49], 1)])
        at_boundary = plan(self.commits[48], tip, self.base, "auto")
        self.assertEqual(
            at_boundary,
            [(self.commits[49], 1), (self.commits[50], 1)],
        )

    def test_80_next_cycle_does_not_double_count(self):
        tip = self.add(80)
        first = plan(self.base, tip, self.base, "auto")[-1][0]
        self.assertEqual(first, self.commits[50])
        second = plan(first, tip, first, "auto")
        self.assertEqual([size for _, size in second], [1] * 30)
        self.assertEqual(second[-1][0], tip)

    def test_300_commit_backlog_drains_across_immediate_auto_runs(self):
        tip = self.add(300)
        current = self.base
        released = self.base
        consumed = 0
        for _ in range(6):
            batches = plan(current, tip, released, "auto")
            self.assertEqual(len(batches), 50)
            self.assertEqual([size for _, size in batches], [1] * 50)
            boundary = batches[-1][0]
            self.assertEqual(count(current, boundary), 50)
            consumed += count(current, boundary)
            current = boundary
            released = current
        self.assertEqual(consumed, 300)
        self.assertEqual(current, tip)
        self.assertEqual(plan(current, tip, released, "auto"), [])

    def test_rewrite_fails_closed(self):
        old = self.add(5)
        self.git("reset", "--hard", self.base)
        self.git("commit", "--allow-empty", "-m", "rewritten")
        with self.assertRaises(subprocess.CalledProcessError):
            plan(old, self.git("rev-parse", "HEAD"), self.base, "auto")

    def test_runner_never_groups_a_failed_commit_with_its_successor(self):
        runner_path = Path(__file__).resolve().parent / "run-upstream-batches.sh"
        runner = runner_path.read_text()
        self.assertNotIn("cumulative repair", runner)
        self.assertNotIn("i=$((i+1))", runner)
        subprocess.run(["bash", "-n", str(runner_path)], check=True)

    def test_merge_commit_and_side_history_remain_indivisible(self):
        self.git("checkout", "-b", "side")
        for n in range(6):
            self.git("commit", "--allow-empty", "-m", str(n))
        self.git("checkout", "main")
        self.git("merge", "--no-ff", "side", "-m", "merge")
        tip = self.git("rev-parse", "HEAD")
        self.assertEqual(plan(self.base, tip, self.base, "auto"), [(tip, 7)])


if __name__ == "__main__":
    unittest.main()
