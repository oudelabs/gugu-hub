#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Verify pull request identity in the trusted checkout and stage regular files from its candidate merge tree."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from urllib.parse import quote

# Keep the trusted checkout free of bytecode when importing the audit tool.
sys.dont_write_bytecode = True
from audit_repo import MAX_REPO_FILE_BYTES, is_python_cache  # noqa: E402


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args])


def merge_candidate(number: int, base: str, head: str) -> str:
    # GitHub computes the test merge asynchronously. Use only a merge matching this event.
    for attempt in range(3):
        if attempt:
            time.sleep(2)
        fetched = subprocess.run([
            "git", "-c", "credential.helper=", "-c", "credential.helper=!gh auth git-credential",
            "fetch", "--no-tags", "origin", f"refs/pull/{number}/merge",
        ])
        if fetched.returncode == 0:
            commit, *parents = git("rev-list", "-1", "--parents", "FETCH_HEAD").decode().split()
            if parents == [base, head]:
                return commit
    raise SystemExit("No merge commit matches this event's base and head. Resolve conflicts or rerun the audit with the latest commit.")


def check_maintenance_source(event: dict, base: str, merge: str) -> None:
    # These paths will execute in the default branch's audit environment after merge.
    if not git("diff", "--name-only", "--no-renames", "-z", base, merge, "--",
               ".github", "skills/gugu-creator/scripts/g4_check.py"):
        return
    repository = event["repository"]
    head = event["pull_request"]["head"]
    head_repo = head.get("repo")
    if not head_repo or head_repo.get("id") != repository["id"] or not head["ref"].startswith("maintenance/"):
        raise SystemExit("Changes to audit tools or the generated inventory require a protected maintenance/* branch in this repository.")
    endpoint = f"repos/{repository['full_name']}/branches/{quote(head['ref'], safe='')}"
    branch = json.loads(subprocess.check_output(["gh", "api", endpoint]))
    if not branch["protected"] or branch["commit"]["sha"] != head["sha"]:
        raise SystemExit("Could not verify this commit because the maintenance branch is unprotected or has moved.")


def check_signoffs(base: str, head: str) -> None:
    commits = git("rev-list", f"{base}..{head}").decode().split()
    missing = []
    for commit in commits:
        trailers = git("show", "-s", "--format=%(trailers:key=Signed-off-by,valueonly)", commit)
        if not any(re.fullmatch(rb"[^<>\s][^<>]*\s+<[^<>\s@]+@[^<>\s@]+>", value.strip())
                   for value in trailers.splitlines()):
            missing.append(commit[:12])
    if missing:
        raise SystemExit("Missing valid Signed-off-by trailers in these commits: " + ", ".join(missing))
    print(f"Verified DCO sign-offs for {len(commits)} commits")


def export_blobs(commit: str, target: Path) -> None:
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True, exist_ok=True)
    for entry in git("ls-tree", "-rlz", "--full-tree", commit).split(b"\0"):
        if not entry:
            continue
        metadata, name = entry.split(b"\t", 1)
        mode, kind, oid, size = metadata.split()
        path = Path(os.fsdecode(name))
        if path.is_absolute() or any(part in (".git", "..") for part in path.parts) or is_python_cache(path):
            raise SystemExit(f"The commit includes a disallowed path: {str(path)!r}")
        if kind != b"blob" or mode not in (b"100644", b"100755"):
            raise SystemExit(f"The commit includes a non-regular file: {str(path)!r}")
        if int(size) > MAX_REPO_FILE_BYTES:
            raise SystemExit(f"File exceeds the size limit: {str(path)!r}")
        destination = target / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(git("cat-file", "blob", oid.decode("ascii")))


def main() -> None:
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())
    pr = event["pull_request"]
    base, head = pr["base"]["sha"], pr["head"]["sha"]
    merge = merge_candidate(event["number"], base, head)
    print(f"PR #{event['number']} base={base} head={head} merge={merge}", flush=True)
    check_maintenance_source(event, base, merge)
    check_signoffs(base, head)
    # Read exact Git blob bytes and keep candidate content outside the trusted tool directory.
    target = Path(os.environ["RUNNER_TEMP"]) / "pr-audit"
    export_blobs(merge, target)
    with Path(os.environ["GITHUB_ENV"]).open("a", encoding="utf-8") as env:
        env.write(f"AUDIT_TARGET={target}\n")


if __name__ == "__main__":
    main()
