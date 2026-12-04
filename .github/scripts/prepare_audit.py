#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""在可信检出目录中核对 PR 身份，导出候选合并提交的普通文件供审计。"""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
from urllib.parse import quote

# 直接执行脚本时，导入审计模块也不在检出目录生成字节码。
sys.dont_write_bytecode = True
from audit_repo import MAX_REPO_FILE_BYTES, is_python_cache  # noqa: E402


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args])


def merge_candidate(number: int, base: str, head: str) -> str:
    # GitHub 异步生成测试合并提交。较新事件的合并结果不能用于本次检查。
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
    raise SystemExit("没有与本次事件 base/head 一致的合并提交。请检查冲突或使用最新提交重新审计。")


def check_maintenance_source(event: dict, base: str, merge: str) -> None:
    # 这些路径进入下次默认分支审计的执行环境。
    if not git("diff", "--name-only", "--no-renames", "-z", base, merge, "--",
               ".github", "skills/gugu-creator/scripts/g4_check.py"):
        return
    repository = event["repository"]
    head = event["pull_request"]["head"]
    head_repo = head.get("repo")
    if not head_repo or head_repo.get("id") != repository["id"] or not head["ref"].startswith("maintenance/"):
        raise SystemExit("修改审计工具或底座清单须由本仓库受保护的 maintenance/* 维护分支提交。")
    endpoint = f"repos/{repository['full_name']}/branches/{quote(head['ref'], safe='')}"
    branch = json.loads(subprocess.check_output(["gh", "api", endpoint]))
    if not branch["protected"] or branch["commit"]["sha"] != head["sha"]:
        raise SystemExit("维护分支缺少保护或已更新，无法确认本次提交。")


def check_signoffs(base: str, head: str) -> None:
    commits = git("rev-list", f"{base}..{head}").decode().split()
    missing = []
    for commit in commits:
        trailers = git("show", "-s", "--format=%(trailers:key=Signed-off-by,valueonly)", commit)
        if not any(re.fullmatch(rb"[^<>\s][^<>]*\s+<[^<>\s@]+@[^<>\s@]+>", value.strip())
                   for value in trailers.splitlines()):
            missing.append(commit[:12])
    if missing:
        raise SystemExit("以下贡献提交缺少有效的 Signed-off-by 尾注：" + ", ".join(missing))
    print(f"已核对 {len(commits)} 个贡献提交的 DCO 签署")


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
            raise SystemExit(f"提交包含禁止的路径 {str(path)!r}")
        if kind != b"blob" or mode not in (b"100644", b"100755"):
            raise SystemExit(f"提交包含非常规文件 {str(path)!r}")
        if int(size) > MAX_REPO_FILE_BYTES:
            raise SystemExit(f"文件超过大小上限 {str(path)!r}")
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
    # 直接读 Git blob，得到提交中的原始字节。候选内容始终在可信工具目录之外。
    target = Path(os.environ["RUNNER_TEMP"]) / "pr-audit"
    export_blobs(merge, target)
    with Path(os.environ["GITHUB_ENV"]).open("a", encoding="utf-8") as env:
        env.write(f"AUDIT_TARGET={target}\n")


if __name__ == "__main__":
    main()
