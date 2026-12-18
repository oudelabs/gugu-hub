#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Build the portable Spektranode .g4n package from baked film data.

The package includes GPL-3.0-only WGSL, two WASM prepare modules, and baked spectral data.
Use --g4-check to validate the package and --cover-notice to include cover attribution.
"""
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
sys.path.insert(0, str(HERE))
from bake import STOCKS  # noqa: E402

NODE_ID = "ai.oudelabs.node.spektranode"
VERSION = "2.0.0"
SHADERS = HERE / "shaders"


def default_g4_include() -> Path:
    for parent in HERE.parents:
        candidate = parent / "skills/gugu-creator/references/g4_node.h"
        if candidate.is_file():
            return candidate.parent
    return HERE

PREPARE_OUTPUTS = [
    "hal_on", "hal_gw", "hal_gh", "hal_s0", "hal_s1", "hal_s2", "hal_r",
    "dir_gw", "dir_gh", "dir_sigma", "dir_r", "px_um",
]
REALTIME_OUTPUTS = [name + "_rt" for name in PREPARE_OUTPUTS]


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


def rt_name(name):
    return name + "_rt" if isinstance(name, str) and name in PREPARE_OUTPUTS else name


def find_clang(explicit: Path | None) -> Path:
    if explicit is not None:
        return explicit
    candidates = [
        Path("/opt/homebrew/opt/llvm/bin/clang"),
        Path("/usr/local/opt/llvm/bin/clang"),
    ]
    for cand in candidates:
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


def make_layout_consts(layout_path: Path) -> bytes:
    layout = json.loads(layout_path.read_text(encoding="utf-8"))
    mapping = {
        "SF_F_IS_POSITIVE": layout["is_positive"],
        "SF_F_M_IN": layout["m_in_00"],
        "SF_F_LOG_E_MIN": layout["log_e_min"],
        "SF_F_LOG_E_INV_STEP": layout["log_e_inv_step"],
        "SF_F_D_MAX": layout["d_max_0"],
        "SF_F_CMY_MIN": layout["cmy_min_0"],
        "SF_F_CMY_INV_SPAN": layout["cmy_inv_span_0"],
        "SF_F_DIR_M": layout["dir_m_00"],
        "SF_F_HAL_STR": layout["hal_str_0"],
        "SF_F_GRAIN_DMIN": layout["grain_dmin_0"],
        "SF_F_GRAIN_UNIF": layout["grain_unif_0"],
        "SF_F_GRAIN_SCALE": layout["grain_scale_0"],
        "SF_F_GRAIN_AREA": layout["grain_area_um2"],
        "SF_F_TC_OFFSET": layout["tc_offset"],
        "SF_F_CURVE_OFFSET": layout["curve_offset"],
        "SF_F_CURVE0_OFFSET": layout["curve0_offset"],
        "SF_F_LUT3D_OFFSET": layout["lut3d_offset"],
    }
    return ("\n".join(f"const {k}: u32 = {v}u;" for k, v in mapping.items()) + "\n").encode("utf-8")


def build_plan(realtime: bool):
    p = rt_name if realtime else (lambda x: x)
    suffix = "_rt" if realtime else ""
    temp = {
        "raw": {"format": "rgba16float"},
        "hal_d": {"format": "rgba16float", "size": [p("hal_gw"), p("hal_gh")]},
        "hal_p": {"format": "rgba16float", "size": [p("hal_gw"), p("hal_gh")]},
        "hal_b": {"format": "rgba16float", "size": [p("hal_gw"), p("hal_gh")]},
        "log_raw": {"format": "rgba16float"},
        "dir_d": {"format": "rgba16float", "size": [p("dir_gw"), p("dir_gh")]},
        "dir_p": {"format": "rgba16float", "size": [p("dir_gw"), p("dir_gh")]},
        "dir_b": {"format": "rgba16float", "size": [p("dir_gw"), p("dir_gh")]},
    }
    steps = [
        {"program": "expose", "inputs": ["input"], "output": "temp.raw", "reads": "pixel"},
        {"program": "hal_down" + suffix, "inputs": ["temp.raw"], "output": "temp.hal_d", "reads": "whole"},
        {"program": "hal_blur_h" + suffix, "inputs": ["temp.hal_d"], "output": "temp.hal_p", "reads": "whole"},
        {"program": "hal_blur_v" + suffix, "inputs": ["temp.hal_p"], "output": "temp.hal_b", "reads": "whole"},
        {"program": "develop_log" + suffix, "inputs": ["temp.raw", "temp.hal_b"], "output": "temp.log_raw", "reads": "pixel"},
        {"program": "dir_down", "inputs": ["temp.log_raw"], "output": "temp.dir_d", "reads": "whole"},
        {"program": "dir_blur_h" + suffix, "inputs": ["temp.dir_d"], "output": "temp.dir_p", "reads": "whole"},
        {"program": "dir_blur_v" + suffix, "inputs": ["temp.dir_p"], "output": "temp.dir_b", "reads": "whole"},
        {
            "program": "finish" + suffix,
            "inputs": ["temp.log_raw", "temp.dir_b"],
            "output": "output",
            "reads": "pixel",
        },
    ]
    return {"prepare": {"program": "prepare_rt" if realtime else "prepare"}, "temp": temp, "steps": steps}


def build_definition_and_sources(layout_path: Path):
    consts = make_layout_consts(layout_path)
    common = consts + (SHADERS / "common.wgsl").read_bytes()

    def load_wgsl(name, with_common=False, replacements=None, out_format="rgba16float"):
        header = (
            "@group(0) @binding(0) var<uniform> frame: G4Frame;\n"
            "@group(0) @binding(1) var<storage, read> params: array<f32>;\n"
            f"@group(0) @binding(2) var outputTexture: texture_storage_2d<{out_format}, write>;\n"
            "@group(1) @binding(0) var<storage, read> regions: array<G4Region>;\n"
        ).encode("utf-8")
        text = (SHADERS / (name + ".wgsl")).read_text(encoding="utf-8")
        if replacements:
            for k, v in replacements.items():
                text = text.replace(k, v)
        return header + (common if with_common else b"") + text.encode("utf-8")

    programs = {
        "prepare": {
            "type": "wasm", "file": "programs/prepare.wasm",
            "parameters": ["film", "halation"],
            "outputs": PREPARE_OUTPUTS,
        },
        "prepare_rt": {
            "type": "wasm", "file": "programs/prepare_rt.wasm",
            "parameters": ["film", "halation"],
            "outputs": REALTIME_OUTPUTS,
        },
        "expose": {"type": "wgsl", "entry": "expose", "parameters": ["film", "exposure", "stocks"]},
        "dir_down": {"type": "wgsl", "entry": "dir_down", "parameters": ["film", "stocks"]},
    }
    sources = {
        "expose": load_wgsl("expose", with_common=True),
        "dir_down": load_wgsl("dir_down", with_common=True),
    }

    for realtime in (False, True):
        suf = "_rt" if realtime else ""
        p = rt_name if realtime else (lambda x: x)

        programs["hal_down" + suf] = {"type": "wgsl", "entry": "hal_down" + suf, "parameters": [p("hal_on")]}
        sources["hal_down" + suf] = load_wgsl("hal_down", replacements={"__ENTRY__": "hal_down" + suf})

        for axis, vec in (("h", "vec2<i32>(1, 0)"), ("v", "vec2<i32>(0, 1)")):
            entry = f"hal_blur_{axis}{suf}"
            programs[entry] = {
                "type": "wgsl", "entry": entry,
                "parameters": [p("hal_on"), p("hal_s0"), p("hal_s1"), p("hal_s2"), p("hal_r")],
            }
            sources[entry] = load_wgsl("hal_blur", replacements={"__ENTRY__": entry, "__AXIS__": vec})

            d_entry = f"dir_blur_{axis}{suf}"
            programs[d_entry] = {
                "type": "wgsl", "entry": d_entry,
                "parameters": [p("dir_sigma"), p("dir_r")],
            }
            sources[d_entry] = load_wgsl("dir_blur", replacements={"__ENTRY__": d_entry, "__AXIS__": vec})

        programs["develop_log" + suf] = {
            "type": "wgsl", "entry": "develop_log" + suf,
            "parameters": ["film", "halation", p("hal_on"), "stocks"],
        }
        sources["develop_log" + suf] = load_wgsl(
            "develop_log", with_common=True, replacements={"__ENTRY__": "develop_log" + suf}
        )

        programs["finish" + suf] = {
            "type": "wgsl", "entry": "finish" + suf,
            "parameters": ["film", "grain", p("px_um"), "stocks"],
        }
        sources["finish" + suf] = load_wgsl(
            "finish", with_common=True, replacements={"__ENTRY__": "finish" + suf}
        )

    for name, src in sorted(sources.items()):
        programs[name]["source"] = {"bytes": len(src), "sha256": sha(src)}

    definition = {
        "type": "ai.oude.node",
        "g4Level": 2,
        "id": NODE_ID,
        "version": VERSION,
        "category": "film",
        "colorDomain": {"input": "any", "output": "display"},
        "author": {"name": "Spektranode G4 Port Contributors"},
        "defaultLanguage": "en",
        "title": "node.title",
        "description": "node.description",
        "localizations": {"en": "localizations/en.json", "zh-Hans": "localizations/zh-hans.json"},
        "parameters": [
            {
                "id": "film", "type": "choice", "default": "portra-400",
                "options": [
                    {"value": key, "code": idx, "title": f"film.{key}"}
                    for idx, (key, _zh, _en, _, _, _) in enumerate(STOCKS)
                ],
                "control": {"type": "picker", "title": "film.title"},
            },
            {
                "id": "exposure", "type": "number", "default": 0.0, "min": -2.0, "max": 2.0, "step": 0.1,
                "unit": "EV", "control": {"type": "slider", "title": "exposure.title"},
            },
            {
                "id": "halation", "type": "number", "default": 1.0, "min": 0.0, "max": 2.0, "step": 0.05,
                "unit": "×", "control": {"type": "slider", "title": "halation.title"},
            },
            {
                "id": "grain", "type": "number", "default": 1.0, "min": 0.0, "max": 2.0, "step": 0.05,
                "unit": "×", "control": {"type": "slider", "title": "grain.title"},
            },
            {
                "id": "stocks", "type": "material", "kind": "buffer", "accept": [".f32"],
                "default": "materials/stocks.f32",
            },
        ],
        "programs": programs,
        "execution": {
            "film_plan": build_plan(realtime=False),
            "realtime_plan": build_plan(realtime=True),
        },
        "kind": "processing",
        "definition": {
            "variants": {
                "photo": {"plan": "film_plan", "hdr": "discard"},
                "video": {"plan": "film_plan"},
                "preview": {"plan": "realtime_plan"},
            },
        },
        "cover": "media/cover.jpg",
        "license": "licenses/license.txt",
    }
    return definition, sources


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bake", type=Path, required=True, help="bake.py output directory containing stocks.f32, stock_data.h, layout.json, and bake-report.json")
    parser.add_argument("--upstream", type=Path, default=None, help="Optional spektrafilm checkout for license files (defaults to this node directory)")
    parser.add_argument("--cover", type=Path, default=HERE.parent / "cover.jpg", help="Path to the 4:3 node cover JPEG")
    parser.add_argument("--cover-notice", type=Path, default=HERE.parent / "cover-notice.txt", help="Cover provenance and license notice, copied to licenses/cover.txt")
    parser.add_argument("--g4-include", type=Path, default=default_g4_include(), help="Directory with g4_node.h (defaults to the Skill references directory)")
    parser.add_argument("--clang", type=Path, default=None, help="Path to clang with wasm32 support")
    parser.add_argument("--g4-check", type=Path, default=None, help="Optional path to g4_check.py to validate the finished package")
    parser.add_argument("--output", type=Path, required=True, help="Output directory, which must not exist yet")
    args = parser.parse_args()

    clang = find_clang(args.clang)
    g4_check = load_g4_check(args.g4_check)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    bake_dir = args.bake.resolve()
    license_root = args.upstream.resolve() if args.upstream is not None else HERE.parent

    wasm_work = output / "wasm-build"
    wasm_work.mkdir()

    def build_wasm(name, extra_defines=()):
        out_wasm = wasm_work / (name + ".wasm")
        subprocess.run([
            str(clang), "--target=wasm32", "-O2", "-ffreestanding", "-nostdlib", "-ffp-contract=off",
            "-I", str(args.g4_include.resolve()), "-I", str(bake_dir),
            *("-D" + d for d in extra_defines),
            "-Wl,--no-entry", "-Wl,--export-memory", "-Wl,-z,stack-size=16384",
            "-Wl,--initial-memory=65536", "-Wl,--max-memory=65536", "-Wl,--strip-all",
            str(HERE / "prepare.c"), "-o", str(out_wasm),
        ], check=True)
        return out_wasm.read_bytes()

    prepare_wasm = build_wasm("prepare")
    prepare_rt_wasm = build_wasm("prepare_rt", extra_defines=("SF_REALTIME",))
    shutil.rmtree(wasm_work, ignore_errors=True)

    definition, sources = build_definition_and_sources(bake_dir / "layout.json")
    bake_report = json.loads((bake_dir / "bake-report.json").read_text(encoding="utf-8"))

    license_notice = (
        "Spektranode G4 Node\n"
        f"Upstream: https://github.com/andreavolpato/spektrafilm (commit {bake_report['upstreamCommit']})\n"
        "Original Author: Andrea Volpato\n"
        "Modified by: OUDE, 2026-12-02 (changes to profiles and derived data: see licenses/changelog.txt)\n"
        f"Corresponding Source: https://github.com/oudelabs/gugu-hub/tree/node/spektranode/v{VERSION}/nodes/spektranode\n"
        "  (rebuild with sources/bake.py and sources/build.py as described in its README)\n"
        "Node Software License: GNU General Public License v3.0 only (GPL-3.0-only, full text below)\n"
        "Spectral Profiles License: CC BY-SA 4.0 (see licenses/spektrafilm-license.txt)\n"
        "G4 ABI Headers (build-time only): MIT License\n"
        "Modifications under CC BY-SA 4.0: Baked 8 spectral film/paper profiles "
        "(P400, G200, EK100, 250D, 500T, 400H, V100, K64) into materials/stocks.f32 "
        "(192x192 hanatos2025 tc_lut, 256-pt density/DIR curves, and 33^3 print/scan LUTs).\n"
        "Trademarks: Film stock names referenced in upstream profiles are trademarks of their respective owners.\n"
        "This project is an independent open-source port and is not affiliated with any film manufacturer.\n\n"
    ).encode("utf-8") + (license_root / "LICENSE").read_bytes()

    translations = json.loads((HERE / "translations.json").read_text(encoding="utf-8"))
    for key, zh, en, _, _, _ in STOCKS:
        translations["en"][f"film.{key}"] = en
        translations["zh-Hans"][f"film.{key}"] = zh
    common_files = {
        "programs/prepare.wasm": prepare_wasm,
        "programs/prepare_rt.wasm": prepare_rt_wasm,
        "materials/stocks.f32": (bake_dir / "stocks.f32").read_bytes(),
        "media/cover.jpg": args.cover.read_bytes(),
        "localizations/en.json": json_bytes(translations["en"]),
        "localizations/zh-hans.json": json_bytes(translations["zh-Hans"]),
        "licenses/license.txt": license_notice,
        "licenses/spektrafilm-license.txt": (license_root / "SPEKTRAFILM_LICENSE.txt").read_bytes(),
        "licenses/changelog.txt": (HERE.parent / "CHANGELOG.txt").read_bytes(),
        **{f"shaders/{name}.wgsl": src for name, src in sorted(sources.items())},
    }
    if args.cover_notice is not None and args.cover_notice.is_file():
        common_files["licenses/cover.txt"] = args.cover_notice.read_bytes()

    manifest_obj = {**definition, "files": file_table(common_files)}
    manifest_bytes = json_bytes(manifest_obj)
    manifest_digest = sha(manifest_bytes)

    portable_entries = {"manifest.json": manifest_bytes, **common_files}
    portable_path = output / "spektranode.g4n"
    portable_data = write_zip(portable_path, portable_entries)
    if g4_check is not None:
        g4_check.check_package(portable_path, release=True)

    results = {"portable": {"file": str(portable_path), "digest": manifest_digest, "sha256": sha(portable_data)}}
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
