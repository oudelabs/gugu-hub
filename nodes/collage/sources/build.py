#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build the portable Smart Collage .g4n node package."""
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

NODE_ID = "ai.oudelabs.node.collage"
VERSION = "1.0.0"

LAYOUT_OPTIONS = [
    ("smart-grid", 0, "layout.smart_grid"),
    ("hero-left", 1, "layout.hero_left"),
    ("hero-top", 2, "layout.hero_top"),
    ("strip-h", 3, "layout.strip_h"),
    ("strip-v", 4, "layout.strip_v"),
    ("mosaic", 5, "layout.mosaic"),
]

ASPECT_OPTIONS = [
    ("auto", 0, "aspect.auto"),
    ("1-1", 1, "aspect.1_1"),
    ("4-5", 2, "aspect.4_5"),
    ("3-4", 3, "aspect.3_4"),
    ("4-3", 4, "aspect.4_3"),
    ("9-16", 5, "aspect.9_16"),
    ("16-9", 6, "aspect.16_9"),
]

SLOT_OPTIONS = [
    (f"photo-{k}", k - 1, f"slot.photo_{k}") for k in range(1, 10)
]

FIT_OPTIONS = [
    ("cover", 0, "fit_mode.cover"),
    ("contain", 1, "fit_mode.contain"),
]

BACKGROUND_PRESETS = [
    "#ffffff",
    "#f6f3ee",
    "#e8e6e1",
    "#d9d4cb",
    "#1c1c1e",
    "#000000",
]


def default_g4_include() -> Path:
    for parent in HERE.parents:
        candidate = parent / "skills/gugu-creator/references/g4_node.h"
        if candidate.is_file():
            return candidate.parent
    return HERE


def default_g4_check() -> Path | None:
    for parent in HERE.parents:
        candidate = parent / "skills/gugu-creator/scripts/g4_check.py"
        if candidate.is_file():
            return candidate
    return None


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
            info.compress_type = zipfile.ZIP_STORED if name.endswith((".jpg", ".jpeg")) else zipfile.ZIP_DEFLATED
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


def build_parameters() -> list[dict]:
    params: list[dict] = []

    # 1. Photos 2..4 directly visible; photos 5..9 in collapsible group.
    for k in range(2, 10):
        control: dict = {
            "type": "file",
            "title": f"photo_{k}.title",
            "unselectedPhoto": {"summary": "photo.add", "clearTitle": "photo.remove"},
        }
        if k >= 5:
            control["group"] = "group.more_photos"
        params.append({
            "id": f"photo_{k}",
            "type": "material",
            "kind": "image",
            "accept": [".jpg", ".jpeg", ".png", ".webp"],
            "default": "unselected",
            "runWhenUnselected": True,
            "control": control,
        })

    # 2. Layout & canvas arrangement.
    params.extend([
        {
            "id": "layout",
            "type": "choice",
            "default": "smart-grid",
            "options": [{"value": v, "code": c, "title": t} for v, c, t in LAYOUT_OPTIONS],
            "control": {"type": "picker", "title": "layout.title"},
        },
        {
            "id": "aspect",
            "type": "choice",
            "default": "auto",
            "options": [{"value": v, "code": c, "title": t} for v, c, t in ASPECT_OPTIONS],
            "control": {"type": "picker", "title": "aspect.title"},
        },
        {
            "id": "hero_ratio",
            "type": "number",
            "default": 58,
            "min": 40,
            "max": 75,
            "step": 1,
            "unit": "%",
            "control": {
                "type": "slider",
                "title": "hero_ratio.title",
                "visibleWhen": {"parameter": "layout", "values": ["hero-left", "hero-top", "mosaic"]},
            },
        },
        {
            "id": "flip_layout",
            "type": "boolean",
            "default": False,
            "control": {"type": "toggle", "title": "flip_layout.title"},
        },
        {
            "id": "first_photo",
            "type": "choice",
            "default": "photo-1",
            "options": [{"value": v, "code": c, "title": t} for v, c, t in SLOT_OPTIONS],
            "control": {"type": "picker", "title": "first_photo.title"},
        },
    ])

    # 3. Style & canvas group.
    params.extend([
        {
            "id": "fit_mode",
            "type": "choice",
            "default": "cover",
            "options": [{"value": v, "code": c, "title": t} for v, c, t in FIT_OPTIONS],
            "control": {"type": "picker", "title": "fit_mode.title", "group": "group.style"},
        },
        {
            "id": "gap",
            "type": "number",
            "default": 1.5,
            "min": 0,
            "max": 8,
            "step": 0.1,
            "unit": "%",
            "control": {"type": "slider", "title": "gap.title", "group": "group.style"},
        },
        {
            "id": "margin",
            "type": "number",
            "default": 2.5,
            "min": 0,
            "max": 12,
            "step": 0.1,
            "unit": "%",
            "control": {"type": "slider", "title": "margin.title", "group": "group.style"},
        },
        {
            "id": "corner_radius",
            "type": "number",
            "default": 2.0,
            "min": 0,
            "max": 25,
            "step": 0.5,
            "unit": "%",
            "control": {"type": "slider", "title": "corner_radius.title", "group": "group.style"},
        },
        {
            "id": "background",
            "type": "color",
            "default": [1.0, 1.0, 1.0, 1.0],
            "control": {
                "type": "color",
                "title": "background.title",
                "group": "group.style",
                "presets": BACKGROUND_PRESETS,
            },
        },
    ])

    # 4. Per-photo framing group with selector + visibleWhen.
    params.append({
        "id": "edit_photo",
        "type": "choice",
        "default": "photo-1",
        "options": [{"value": v, "code": c, "title": t} for v, c, t in SLOT_OPTIONS],
        "control": {"type": "picker", "title": "edit_photo.title", "group": "group.framing"},
    })
    params.append({
        "id": "p1_focus",
        "type": "point",
        "default": [0.5, 0.5],
        "control": {
            "type": "layout",
            "layout": {"kind": "point"},
            "title": "p1_focus.title",
            "group": "group.framing",
            "visibleWhen": {"parameter": "edit_photo", "values": ["photo-1"]},
        },
    })
    params.append({
        "id": "p1_zoom",
        "type": "number",
        "default": 1.0,
        "min": 1.0,
        "max": 2.5,
        "step": 0.01,
        "unit": "×",
        "control": {
            "type": "slider",
            "title": "zoom.title",
            "group": "group.framing",
            "visibleWhen": {"parameter": "edit_photo", "values": ["photo-1"]},
        },
    })
    for k in range(2, 10):
        cond = {"parameter": "edit_photo", "values": [f"photo-{k}"]}
        params.extend([
            {
                "id": f"p{k}_pan_x",
                "type": "number",
                "default": 0,
                "min": -100,
                "max": 100,
                "step": 1,
                "unit": "%",
                "control": {"type": "slider", "title": "pan_x.title", "group": "group.framing", "visibleWhen": cond},
            },
            {
                "id": f"p{k}_pan_y",
                "type": "number",
                "default": 0,
                "min": -100,
                "max": 100,
                "step": 1,
                "unit": "%",
                "control": {"type": "slider", "title": "pan_y.title", "group": "group.framing", "visibleWhen": cond},
            },
            {
                "id": f"p{k}_zoom",
                "type": "number",
                "default": 1.0,
                "min": 1.0,
                "max": 2.5,
                "step": 0.01,
                "unit": "×",
                "control": {"type": "slider", "title": "zoom.title", "group": "group.framing", "visibleWhen": cond},
            },
        ])

    return params


def build_prepare_outputs() -> list[str]:
    return [
        "canvas_w", "canvas_h",
        "content_x", "content_y", "content_w", "content_h",
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cover", type=Path, default=NODE_ROOT / "cover.jpg", help="Path to the 640×480 JPEG cover")
    parser.add_argument("--cover-notice", type=Path, default=NODE_ROOT / "cover-notice.txt", help="Cover provenance and license notice")
    parser.add_argument("--g4-include", type=Path, default=default_g4_include(), help="Directory with g4_node.h")
    parser.add_argument("--clang", type=Path, default=None, help="Path to clang with wasm32 support")
    parser.add_argument("--g4-check", type=Path, default=default_g4_check(), help="Optional path to g4_check.py")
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

    compose_wgsl = (SHADERS / "compose.wgsl").read_bytes()
    loc_map, loc_files = build_localizations()
    prepare_outputs = build_prepare_outputs()

    prepare_params = [
        *(f"photo_{k}" for k in range(2, 10)),
        "layout", "aspect", "hero_ratio", "flip_layout", "first_photo",
        "fit_mode", "gap", "margin", "p1_focus", "p1_zoom",
    ]
    compose_params = [
        "layout", "hero_ratio", "flip_layout", "first_photo",
        "fit_mode", "gap", "margin", "corner_radius", "background",
        *(item for k in range(2, 10) for item in (f"p{k}_pan_x", f"p{k}_pan_y", f"p{k}_zoom")),
        *(f"photo_{k}" for k in range(2, 10)),
        "content_x", "content_y", "content_w", "content_h",
    ]

    programs = {
        "prepare_collage": {
            "type": "wasm",
            "file": "programs/prepare.wasm",
            "parameters": prepare_params,
            "outputs": prepare_outputs,
        },
        "compose": {
            "type": "wgsl",
            "entry": "compose",
            "source": {"bytes": len(compose_wgsl), "sha256": sha(compose_wgsl)},
            "parameters": compose_params,
        },
    }

    definition = {
        "type": "ai.oude.node",
        "g4Level": 2,
        "id": NODE_ID,
        "version": VERSION,
        "category": "info",
        "author": {"name": "OUDE"},
        "defaultLanguage": "en",
        "title": "node.title",
        "description": "node.description",
        "localizations": loc_map,
        "parameters": build_parameters(),
        "programs": programs,
        "execution": {
            "collage": {
                "geometry": "affine",
                "outputSize": ["canvas_w", "canvas_h"],
                "content": ["content_x", "content_y", "content_w", "content_h"],
                "prepare": {"program": "prepare_collage"},
                "steps": [
                    {
                        "program": "compose",
                        "inputs": ["input"],
                        "output": "output",
                        "reads": {"radius": 2},
                    },
                ],
            },
        },
        "kind": "processing",
        "definition": {
            "variants": {
                "photo": {"plan": "collage", "hdr": "discard"},
                "preview": {"plan": "collage"},
                "video": {"plan": "collage"},
            },
        },
        "colorDomain": {"input": "display", "output": "display"},
        "cover": "media/cover.jpg",
        "license": "licenses/license.txt",
    }

    common_files = {
        **loc_files,
        "shaders/compose.wgsl": compose_wgsl,
        "programs/prepare.wasm": prepare_wasm,
        "media/cover.jpg": args.cover.read_bytes(),
        "licenses/cover.txt": args.cover_notice.read_bytes(),
        "licenses/license.txt": (NODE_ROOT / "LICENSE").read_bytes(),
    }
    manifest_bytes = json_bytes({**definition, "files": file_table(common_files)})
    archive_path = output / "collage.g4n"
    archive_bytes = write_zip(archive_path, {"manifest.json": manifest_bytes, **common_files})

    if g4_check is not None:
        g4_check.check_package(archive_path)

    summary = {
        "id": NODE_ID,
        "version": VERSION,
        "digest": sha(manifest_bytes),
        "file": archive_path.name,
        "bytes": len(archive_bytes),
        "sha256": sha(archive_bytes),
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
