#!/usr/bin/env python3
"""Plan one upstream first-parent commit per validation batch.
A merge commit and its side history are indivisible; never split or skip dependencies."""
import subprocess
import sys

BATCH_COMMIT_LIMIT = 1

def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()

def count(base, tip):
    return int(git("rev-list", "--count", f"{base}..{tip}"))

def plan(synced, tip, published, mode):
    for base in (synced, published):
        subprocess.run(["git", "merge-base", "--is-ancestor", base, tip], check=True)
    subprocess.run(["git", "merge-base", "--is-ancestor", published, synced], check=True)
    if mode == "corrective":
        return []  # Publish the validated fork fix without merging unrelated upstream work.
    chain = git("rev-list", "--first-parent", "--reverse", f"{synced}..{tip}").splitlines()
    if chain and git("rev-parse", chain[0]+"^1") != synced:
        raise ValueError("Upstream first-parent history changed; review before syncing")
    result = []
    current = synced
    pending = count(published, current)
    if mode == "auto" and pending >= 50:
        return result
    for target in chain:
        added = count(current, target)
        if added >= BATCH_COMMIT_LIMIT or (pending < 50 <= pending + added):
            result.append((target, added))
            current = target
            pending = count(published, current)
            if mode == "auto" and pending >= 50:
                return result
    if current != tip and mode in ("sync", "release", "validate"):
        result.append((tip, count(current, tip)))
    return result

if __name__ == "__main__":
    for target, size in plan(*sys.argv[1:]):
        print(target, size, sep="\t")
