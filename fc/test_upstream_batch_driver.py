#!/usr/bin/env python3
"""Exercise the production batch driver against disposable histories."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import json
import shutil
DRIVER=Path(__file__).resolve().with_name("run-upstream-batches.sh")
class Driver(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.p=Path(self.tmp.name)
        self.git("init","-b","main")
        self.git("config","user.name","test")
        self.git("config","user.email","test@example.invalid")
        (self.p/"fc").mkdir()
        shutil.copy(DRIVER,self.p/"fc/run-upstream-batches.sh")
        (self.p/"fc/validate-upstream-batch.sh").write_text("""#!/bin/bash
set -euo pipefail
git merge --no-ff --no-commit "$1"
if [[ "$1" == "${FAIL_TARGET:-}" ]]; then exit "${FAIL_CODE:-42}"; fi
git commit -m validated
""")
        self.git("add","fc")
        self.git("commit","-m","base")
        self.base=self.git("rev-parse","HEAD")
        self.git("checkout","-b","upstream")
        self.targets=[]
        for i in range(15):
            (self.p/"source").write_text(str(i))
            self.git("add","source")
            self.git("commit","-m",str(i))
            self.targets.append(self.git("rev-parse","HEAD"))
        self.git("checkout","main")
        (self.p/"plan").write_text("".join(f"{t}\\t1\\n" for t in self.targets))
    def tearDown(self):
        self.tmp.cleanup()
    def git(self,*args):
        return subprocess.check_output(["git",*args],cwd=self.p,text=True,stderr=subprocess.DEVNULL).strip()
    def run_driver(self,fail="",code=42):
        env=dict(os.environ,FAIL_TARGET=fail,FAIL_CODE=str(code))
        subprocess.run(["bash","fc/run-upstream-batches.sh","plan","result",self.base],cwd=self.p,env=env,check=True,capture_output=True,text=True)
        return json.loads((self.p/"result").read_text())
    def test_late_conflict_keeps_prefix(self):
        result=self.run_driver(self.targets[1],41)
        self.assertEqual(result,{"synced":self.targets[0],"batches":1,"blocked":True})
        self.assertEqual(self.git("merge-base","HEAD","upstream"),self.targets[0])
    def test_build_failure_blocks_without_cumulative_lookahead(self):
        result=self.run_driver(self.targets[1],42)
        self.assertEqual(result,{"synced":self.targets[0],"batches":1,"blocked":True})
        self.assertEqual(self.git("merge-base","HEAD","upstream"),self.targets[0])
    def test_first_conflict_no_promotion(self):
        result=self.run_driver(self.targets[0],41)
        self.assertEqual(result,{"synced":self.base,"batches":0,"blocked":True})
        self.assertEqual(self.git("rev-parse","HEAD"),self.base)
    def test_all_commits_are_validated_individually(self):
        self.assertEqual(self.run_driver(),{"synced":self.targets[-1],"batches":15,"blocked":False})
if __name__=="__main__":
    unittest.main()
