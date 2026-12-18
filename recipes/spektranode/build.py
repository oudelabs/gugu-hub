#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 OUDE (Hangzhou Oude Network Technology Co., Ltd.)
"""Build and validate the Spektranode recipe from its source directory and a portable node package."""
from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "skills/gugu-creator/scripts"))
import g4_check  # noqa: E402


EXPECTED_NODE_ID = "ai.oudelabs.node.spektranode"
EXPECTED_NODE_VERSION = "2.0.0"


def extract_portable_node(node_pkg: Path, stage_root: Path) -> tuple[str, str]:
    if node_pkg.is_symlink() or not node_pkg.is_file():
        raise SystemExit("Select a regular node package")
    limit = g4_check.LIMITS["node"] + (64 << 20)
    with node_pkg.open("rb") as source:
        raw = source.read(limit + 1)
    if len(raw) > limit:
        raise SystemExit("Node package exceeds the size limit")
    files = g4_check.read_entries(raw, "node")
    report, _, _ = g4_check.check_node(files, third_party=True)
    node_id, version = report["id"], report["version"]
    if (node_id, version) != (EXPECTED_NODE_ID, EXPECTED_NODE_VERSION):
        raise SystemExit(f"Expected {EXPECTED_NODE_ID} {EXPECTED_NODE_VERSION}, found {node_id} {version}")
    if report["builds"] or report["warnings"]:
        raise SystemExit("Use a portable node without platform builds or validation warnings")
    target = stage_root / "nodes" / node_id / version
    for name, data in files.items():
        dest = target / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as stream:
            stream.write(data)
    return node_id, version


def default_pack_tool() -> Path:
    return REPO / "skills/gugu-creator/scripts/pack_g4.py"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--node", type=Path, required=True, help="Path to portable spektranode.g4n node package")
    parser.add_argument("--output", type=Path, required=True, help="Output .g4r recipe path")
    parser.add_argument("--pack-tool", type=Path, default=default_pack_tool(), help="pack_g4.py path")
    args = parser.parse_args()

    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)

    with TemporaryDirectory() as tmp:
        stage = Path(tmp) / "recipe"
        stage.mkdir()
        shutil.copy2(HERE / "manifest.json", stage / "manifest.json")
        for subdir in ("localizations", "media", "licenses"):
            shutil.copytree(HERE / subdir, stage / subdir)
        extract_portable_node(args.node, stage)

        cmd = [
            sys.executable,
            str(args.pack_tool.resolve()),
            "--prepare",
            str(stage),
            str(output),
        ]
        subprocess.run(cmd, check=True)


if __name__ == "__main__":
    main()
