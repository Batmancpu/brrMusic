#!/usr/bin/env python3
"""Calculate a candidate from the installed release and the reviewed source, not moving upstream."""
import json
import os
import re
import sys
from pathlib import Path

def version(v):
    if not re.fullmatch(r"\d+(?:\.\d+)+", v):
        raise ValueError(f"Invalid version: {v}")
    return tuple(map(int, v.split(".")))

def candidate(props, published_tag, reviewed):
    if published_tag != "v" + props["versionName"]:
        raise ValueError("Published tag and FC version metadata differ; review before building")
    parent = props["upstreamVersion"]
    if version(reviewed) < version(parent):
        raise ValueError("Reviewed source version is older than the published parent")
    rev = int(props["revision"]) + 1 if version(reviewed) == version(parent) else 1
    code = int(props["versionCode"]) + 1
    name = f"{reviewed}.{rev}"
    if version(name) <= version(props["versionName"]) or code > 2100000000:
        raise ValueError("Candidate version is not a valid Android upgrade")
    return code, name, rev

if __name__ == "__main__":
    props = dict(line.split("=", 1) for line in Path("fc/version.properties").read_text().splitlines()
                 if line.strip() and not line.startswith("#"))
    release = json.loads(Path(sys.argv[1]).read_text())
    reviewed = re.findall(r'(?m)^extra\["zenithVersionName"\]\s*=\s*"([0-9.]+)"\s*$', Path("build.gradle.kts").read_text())
    if len(reviewed) != 1:
        raise SystemExit("Cannot identify reviewed source version")
    code, name, rev = candidate(props, release["tag_name"], reviewed[0])
    apk_name = "brrMusic-v" + props["versionName"] + ".apk"
    assets = [a for a in release["assets"] if a["name"] == apk_name and a["state"] == "uploaded"]
    if len(assets) != 1 or not re.fullmatch(r"sha256:[0-9a-f]{64}", assets[0].get("digest") or ""):
        raise SystemExit("Existing release APK or digest is missing")
    result = {"previousTag": release["tag_name"], "previousCode": int(props["versionCode"]),
              "previousAsset": apk_name, "previousAssetDigest": assets[0]["digest"],
              "reviewedVersion": reviewed[0], "candidateCode": code, "candidateName": name,
              "candidateRevision": rev}
    Path(sys.argv[2]).write_text(json.dumps(result, indent=2) + "\n")
    with open(os.environ["GITHUB_ENV"], "a") as env:
        env.write(f"FC_VERSION_CODE={code}\nFC_VERSION_NAME={name}\n")
    print(f"Candidate: {name} / {code}; published metadata remains unchanged.")
