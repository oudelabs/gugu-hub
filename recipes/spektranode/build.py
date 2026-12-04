#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 OUDE (Hangzhou Oude Network Technology Co., Ltd.)
"""Build and validate the Spektranode recipe from its source directory and a portable node package."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]


EXPECTED_NODE_ID = "ai.oudelabs.node.spektranode"
EXPECTED_NODE_VERSION = "1.0.1"


def extract_portable_node(node_pkg: Path, stage_root: Path) -> tuple[str, str]:
    with ZipFile(node_pkg) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        node_id = manifest["id"]
        version = manifest["version"]
        if node_id != EXPECTED_NODE_ID or version != EXPECTED_NODE_VERSION:
            raise SystemExit(
                f"Expected {EXPECTED_NODE_ID} {EXPECTED_NODE_VERSION}, found {node_id} {version}"
            )
        target = (stage_root / "nodes" / node_id / version).resolve()
        target.mkdir(parents=True, exist_ok=True)
        for name in archive.namelist():
            if name.endswith("/") or name.startswith("builds/"):
                continue
            rel = Path(name)
            if rel.is_absolute() or ".." in rel.parts:
                raise SystemExit(f"Invalid path in node package: {name}")
            dest = (target / rel).resolve()
            if not dest.is_relative_to(target):
                raise SystemExit(f"Path escapes the embedded node directory: {name}")
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(archive.read(name))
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
        extract_portable_node(args.node.resolve(), stage)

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
