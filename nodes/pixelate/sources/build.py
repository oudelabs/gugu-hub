#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""编译并封装开源像素化节点 ai.oudelabs.node.pixelate 1.0.0（纯跨平台便携 .g4n 包）。"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

HERE = Path(__file__).resolve().parent
NODE_ROOT = HERE.parent
SHADERS = HERE / "shaders"


def default_g4_include() -> Path:
    for parent in HERE.parents:
        candidate = parent / "skills/gugu-creator/references/g4_node.h"
        if candidate.is_file():
            return candidate.parent
    return HERE

NODE_ID = "ai.oudelabs.node.pixelate"
VERSION = "1.0.0"
PROGRAMS = {
    "px_rows": ["block", "origin_x", "cols"],
    "px_cells": ["block", "origin_y", "rows"],
    "px_paint": ["block", "origin_x", "origin_y", "cols", "rows"],
}
TEXT = {
    "node.title": ("像素化", "Pixelate"),
    "node.description": ("把画面变成大小可调的方形像素块。", "Turn the image into square blocks of adjustable size."),
    "size.title": ("像素大小", "Pixel Size"),
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def json_bytes(value) -> bytes:
    return (json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def file_table(files: dict[str, bytes]) -> dict[str, dict]:
    return {name: {"bytes": len(data), "sha256": sha(data)} for name, data in sorted(files.items())}


def write_zip(path: Path, entries: dict[str, bytes]) -> bytes:
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for name, data in sorted(entries.items()):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, data)
    return path.read_bytes()


def find_clang(explicit: Path | None) -> Path:
    if explicit is not None:
        return explicit
    for cand in (Path("/opt/homebrew/opt/llvm/bin/clang"), Path("/usr/local/opt/llvm/bin/clang")):
        if cand.exists():
            return cand
    found = shutil.which("clang")
    if found:
        return Path(found)
    raise SystemExit("未找到支持 wasm32 的 clang；请安装 LLVM 并通过 --clang 指定路径。")


def load_g4_check(path: Path | None):
    if path is None:
        return None
    spec = importlib.util.spec_from_file_location("g4_check", str(path))
    if spec is None or spec.loader is None:
        raise SystemExit(f"无法加载校验脚本：{path}")
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(path.resolve().parent))
    spec.loader.exec_module(mod)
    return mod


def build_localizations() -> tuple[dict[str, str], dict[str, bytes]]:
    mapping = {"en": "localizations/en.json", "zh-Hans": "localizations/zh-hans.json"}
    files = {
        "localizations/en.json": json_bytes({k: en for k, (_zh, en) in TEXT.items()}),
        "localizations/zh-hans.json": json_bytes({k: zh for k, (zh, _en) in TEXT.items()}),
    }
    tr_path = HERE / "translations.json"
    if tr_path.is_file():
        for tag, strings in sorted(json.loads(tr_path.read_text(encoding="utf-8")).items()):
            rel = f"localizations/{tag.lower()}.json"
            mapping[tag] = rel
            files[rel] = json_bytes(strings)
    return mapping, files


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cover", type=Path, default=NODE_ROOT / "cover.jpg", help="640×480 JPEG 封面")
    parser.add_argument("--cover-notice", type=Path, default=NODE_ROOT / "cover-notice.txt", help="封面来源与许可说明")
    parser.add_argument("--g4-include", type=Path, default=default_g4_include(), help="g4_node.h 目录（默认自动查找 skills/gugu-creator/references/）")
    parser.add_argument("--clang", type=Path, default=None, help="支持 wasm32 的 clang 路径")
    parser.add_argument("--g4-check", type=Path, default=None, help="可选 g4_check.py 路径")
    parser.add_argument("--output", type=Path, required=True, help="新输出目录（必须尚不存在）")
    args = parser.parse_args()

    clang = find_clang(args.clang)
    g4_check = load_g4_check(args.g4_check)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)

    wasm_out = output / "prepare.wasm"
    subprocess.run([
        str(clang), "--target=wasm32", "-O2", "-ffreestanding", "-nostdlib", "-ffp-contract=off",
        "-I", str(args.g4_include.resolve()),
        "-Wl,--no-entry", "-Wl,--export-memory", "-Wl,-z,stack-size=16384",
        "-Wl,--initial-memory=65536", "-Wl,--max-memory=65536", "-Wl,--strip-all",
        str(HERE / "prepare.c"), "-o", str(wasm_out),
    ], check=True)
    prepare_wasm = wasm_out.read_bytes()
    wasm_out.unlink()

    common = (SHADERS / "common.wgsl").read_bytes()
    sources = {name: common + (SHADERS / f"{name}.wgsl").read_bytes() for name in PROGRAMS}
    loc_map, loc_files = build_localizations()

    programs = {
        "prepare_grid": {"type": "wasm", "file": "programs/prepare.wasm", "parameters": ["size"],
                         "outputs": ["block", "origin_x", "origin_y", "cols", "rows", "input_height"]},
        **{name: {"type": "wgsl", "entry": name, "source": {"bytes": len(sources[name]), "sha256": sha(sources[name])},
                  "parameters": names}
           for name, names in PROGRAMS.items()},
    }
    definition = {
        "type": "ai.oude.node", "abi": 1, "id": NODE_ID, "version": VERSION,
        "category": "creative", "author": {"name": "OUDE"}, "defaultLanguage": "en",
        "title": "node.title", "description": "node.description",
        "localizations": loc_map,
        "parameters": [{"id": "size", "type": "number", "default": 2, "min": 0.2, "max": 15, "step": 0.1, "unit": "%",
                        "control": {"type": "slider", "title": "size.title"}}],
        "programs": programs,
        "execution": {"main": {
            "prepare": {"program": "prepare_grid"},
            "temp": {"row_means": {"size": ["cols", "input_height"]},
                     "cell_means": {"size": ["cols", "rows"]}},
            "steps": [
                {"program": "px_rows", "inputs": ["input"], "output": "temp.row_means", "reads": "whole"},
                {"program": "px_cells", "inputs": ["temp.row_means"], "output": "temp.cell_means", "reads": "whole"},
                {"program": "px_paint", "inputs": ["temp.cell_means"], "output": "output", "reads": "pixel"},
            ],
        }},
        "variants": {
            "photo": {"plan": "main", "capabilities": [], "hdr": "preserve"},
            "preview": {"plan": "main", "capabilities": []},
            "video": {"plan": "main", "capabilities": []},
        },
        "colorDomain": {"input": "display", "output": "display"},
        "cover": "media/cover.jpg", "license": "licenses/license.txt",
    }

    files = {
        "programs/prepare.wasm": prepare_wasm,
        "media/cover.jpg": args.cover.resolve().read_bytes(),
        "licenses/license.txt": (NODE_ROOT / "LICENSE").read_bytes(),
        "licenses/cover.txt": args.cover_notice.resolve().read_bytes(),
        **loc_files,
        **{f"shaders/{name}.wgsl": src for name, src in sorted(sources.items())},
    }
    manifest_bytes = json_bytes({**definition, "files": file_table(files)})
    pkg_path = output / "pixelate.g4n"
    pkg_data = write_zip(pkg_path, {"manifest.json": manifest_bytes, **files})
    if g4_check is not None:
        g4_check.check_package(pkg_path)
    print(json.dumps({"file": str(pkg_path), "digest": sha(manifest_bytes), "sha256": sha(pkg_data), "bytes": len(pkg_data)}, indent=2))


if __name__ == "__main__":
    main()
