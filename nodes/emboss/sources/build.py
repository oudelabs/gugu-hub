#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build the portable Emboss .g4n node package."""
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

NODE_ID = "ai.oudelabs.node.emboss"
VERSION = "2.0.0"
GRID = ["grid_width", "grid_height"]
PROGRAMS = {
    "em_height": [],
    "em_blur_x": [],
    "em_blur_y": [],
    "em_slope": [],
    "em_shade": ["relief", "light_angle", "light_height", "color"],
}
# Default warm gray plaster: convert sRGB (220, 215, 202) to linear Rec.2020.
MATERIAL = [0.6984, 0.681, 0.6005, 1]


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
    raise SystemExit("Install LLVM with wasm32 support or specify its clang binary with --clang.")


def load_g4_check(path: Path | None):
    if path is None:
        return None
    spec = importlib.util.spec_from_file_location("g4_check", str(path))
    if spec is None or spec.loader is None:
        raise SystemExit(f"Could not load the validator: {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(path.resolve().parent))
    spec.loader.exec_module(mod)
    return mod


def build_localizations() -> tuple[dict[str, str], dict[str, bytes]]:
    translations = json.loads((HERE / "translations.json").read_text(encoding="utf-8"))
    mapping = {tag: f"localizations/{tag.lower()}.json" for tag in translations}
    files = {path: json_bytes(translations[tag]) for tag, path in mapping.items()}
    return mapping, files


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cover", type=Path, default=NODE_ROOT / "cover.jpg", help="Path to the 640×480 JPEG cover")
    parser.add_argument("--cover-notice", type=Path, default=NODE_ROOT / "cover-notice.txt", help="Cover provenance and license notice")
    parser.add_argument("--g4-include", type=Path, default=default_g4_include(), help="Directory with g4_node.h (defaults to the Skill references directory)")
    parser.add_argument("--clang", type=Path, default=None, help="Path to clang with wasm32 support")
    parser.add_argument("--g4-check", type=Path, default=None, help="Optional path to g4_check.py")
    parser.add_argument("--output", type=Path, required=True, help="Output directory, which must not exist yet")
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
        "prepare_grid": {"type": "wasm", "file": "programs/prepare.wasm", "parameters": [],
                         "outputs": ["grid_width", "grid_height"]},
        **{name: {"type": "wgsl", "entry": name, "source": {"bytes": len(sources[name]), "sha256": sha(sources[name])},
                  "parameters": names}
           for name, names in PROGRAMS.items()},
    }
    definition = {
        "type": "ai.oude.node", "g4Level": 2, "id": NODE_ID, "version": VERSION,
        "category": "creative", "author": {"name": "OUDE"}, "defaultLanguage": "en",
        "title": "node.title", "description": "node.description",
        "localizations": loc_map,
        "parameters": [
            {"id": "relief", "type": "number", "default": 0.45, "min": 0, "max": 1, "step": 0.01,
             "control": {"type": "slider", "title": "relief.title"}},
            {"id": "light_angle", "type": "number", "default": 225, "min": 0, "max": 360, "step": 1, "unit": "°",
             "control": {"type": "slider", "title": "light_angle.title", "description": "light_angle.description"}},
            {"id": "light_height", "type": "number", "default": 40, "min": 10, "max": 80, "step": 1, "unit": "°",
             "control": {"type": "slider", "title": "light_height.title", "description": "light_height.description"}},
            {"id": "color", "type": "color", "default": MATERIAL,
             "control": {"type": "color", "title": "color.title", "presets": ["#dcd7ca", "#aab7bd", "#c49a86"]}},
        ],
        "programs": programs,
        "execution": {"emboss": {
            "prepare": {"program": "prepare_grid"},
            "temp": {"luma": {"size": GRID, "format": "r32float"}, "blur_x": {"size": GRID},
                     "height": {"size": GRID}, "slope": {"size": GRID, "format": "rgba16float"}},
            "steps": [
                {"program": "em_height", "inputs": ["input"], "output": "temp.luma", "reads": "whole"},
                {"program": "em_blur_x", "inputs": ["temp.luma"], "output": "temp.blur_x", "reads": "whole"},
                {"program": "em_blur_y", "inputs": ["temp.blur_x"], "output": "temp.height", "reads": "whole"},
                {"program": "em_slope", "inputs": ["temp.height"], "output": "temp.slope", "reads": "whole"},
                {"program": "em_shade", "inputs": ["input", "temp.slope"], "output": "output", "reads": "pixel"},
            ],
        }},
        "kind": "processing",
        "definition": {
            "variants": {
                "photo": {"plan": "emboss", "hdr": "discard"},
                "preview": {"plan": "emboss"},
                "video": {"plan": "emboss"},
            },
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
    pkg_path = output / "emboss.g4n"
    pkg_data = write_zip(pkg_path, {"manifest.json": manifest_bytes, **files})
    if g4_check is not None:
        g4_check.check_package(pkg_path)
    print(json.dumps({"file": str(pkg_path), "digest": sha(manifest_bytes), "sha256": sha(pkg_data), "bytes": len(pkg_data)}, indent=2))


if __name__ == "__main__":
    main()
