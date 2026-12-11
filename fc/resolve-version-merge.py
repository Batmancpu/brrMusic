#!/usr/bin/env python3
"""Retain FC version contract while merging all other root Gradle changes."""
import re
import subprocess
import tempfile
from pathlib import Path
path = "build.gradle.kts"
def stage(n):
    return subprocess.check_output(["git", "show", f":{n}:{path}"], text=True)
def normalize(s):
    for key, replacement, pattern in [
        ("zenithVersionCode", 'extra["zenithVersionCode"] = System.getenv("FC_VERSION_CODE")?.toIntOrNull()\n    ?: error("FC_VERSION_CODE must be set for FC production builds")', r'(?m)^extra\["zenithVersionCode"\][ \t]*=[ \t]*\d+[ \t]*$'),
        ("zenithVersionName", 'extra["zenithVersionName"] = System.getenv("FC_VERSION_NAME")\n    ?: error("FC_VERSION_NAME must be set for FC production builds")', r'(?m)^extra\["zenithVersionName"\][ \t]*=[ \t]*"\d+(?:\.\d+)+"[ \t]*$'),
    ]:
        s, count = re.subn(pattern, lambda m: replacement, s)
        assert count == 1, f"Unexpected upstream version declaration: {key}"
    return s
with tempfile.TemporaryDirectory() as tmp:
    paths = [Path(tmp)/name for name in ("ours", "base", "theirs")]
    for p,s in zip(paths,(stage(2),normalize(stage(1)),normalize(stage(3)))):
        p.write_text(s)
    merge = subprocess.run(["git","merge-file","-p", *map(str,paths)], capture_output=True, text=True)
    if merge.returncode:
        raise SystemExit("Root Gradle has an additional conflict; manual review required")
    Path(path).write_text(merge.stdout)
