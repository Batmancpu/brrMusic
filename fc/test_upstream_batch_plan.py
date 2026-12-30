#!/usr/bin/env python3
"""Tests use real disposable Git histories; no network or Android build required."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from upstream_batch_plan import plan, count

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
        return subprocess.check_output(["git", *args], text=True, stderr=subprocess.DEVNULL).strip()
    def add(self, n):
        for i in range(n):
            self.git("commit", "--allow-empty", "-m", str(len(self.commits)))
            self.commits.append(self.git("rev-parse", "HEAD"))
        return self.commits[-1]
    def test_9_then_remainder(self):
        tip = self.add(11)
        self.assertEqual(plan(self.base, tip, self.base, "auto"), [(self.commits[i],3) for i in (3,6,9)])
        self.assertEqual([size for _,size in plan(self.base, tip, self.base, "sync")], [3,3,3,2])
    def test_release_boundary(self):
        tip = self.add(80)
        self.assertEqual([size for _,size in plan(self.base, tip, self.base, "auto")], [3]*16+[2])
        self.assertEqual(plan(self.commits[48], tip, self.base, "auto"), [(self.commits[50],2)])
    def test_release_after_manual_sync(self):
        tip = self.add(60)
        self.assertEqual(plan(self.commits[55],tip,self.base,"auto"), [])
    def test_corrective_release_does_not_import_unrelated_upstream(self):
        tip = self.add(8)
        self.assertEqual(plan(self.base, tip, self.base, "corrective"), [])

    def test_manual_release_includes_all(self):
        tip = self.add(8)
        self.assertEqual([size for _,size in plan(self.base, tip, self.base, "release")], [3,3,2])
    def test_no_work(self):
        self.assertEqual(plan(self.base,self.add(2),self.base,"auto"), [])
    def test_49_and_50(self):
        tip=self.add(50)
        self.assertEqual(plan(self.commits[48],self.commits[49],self.base,"auto"),[])
        self.assertEqual(plan(self.commits[48],tip,self.base,"auto"),[(tip,2)])
    def test_80_next_cycle_no_double_count(self):
        tip=self.add(80)
        first=plan(self.base,tip,self.base,"auto")[-1][0]
        self.assertEqual(first,self.commits[50])
        self.assertEqual([n for _,n in plan(first,tip,first,"auto")],[3]*10)

    def test_300_commit_backlog_drains_across_immediate_auto_runs(self):
        tip=self.add(300)
        current=self.base
        released=self.base
        consumed=0
        for _ in range(6):
            batches=plan(current,tip,released,"auto")
            self.assertTrue(batches)
            boundary=batches[-1][0]
            self.assertEqual(count(current,boundary),50)
            consumed += count(current,boundary)
            current=boundary
            released=current
        self.assertEqual(consumed,300)
        self.assertEqual(current,tip)
        self.assertEqual(plan(current,tip,released,"auto"),[])
    def test_rewrite_fails_closed(self):
        old=self.add(5)
        self.git("reset","--hard",self.base)
        self.git("commit","--allow-empty","-m","rewritten")
        with self.assertRaises(subprocess.CalledProcessError):
            plan(old,self.git("rev-parse","HEAD"),self.base,"auto")
    def test_merge_is_indivisible(self):
        self.git("checkout","-b","side")
        for n in range(6):
            self.git("commit","--allow-empty","-m",str(n))
        self.git("checkout","main")
        self.git("merge","--no-ff","side","-m","merge")
        tip=self.git("rev-parse","HEAD")
        self.assertEqual(plan(self.base,tip,self.base,"auto"),[(tip,7)])

if __name__ == "__main__":
    unittest.main()
