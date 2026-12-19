#!/usr/bin/env python3
# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Required Notice: Copyright (c) 2026 杭州偶得网络科技有限公司
"""Create, package and inspect a G4C Level 1 camera. Run on macOS with Swift and Python 3.11+."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import uuid
from zipfile import BadZipFile
import zlib

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import camera_check as camera
import g4_check as g4
from g4_check import require

EXAMPLES = HERE.parent / "assets/cameras"
LIMIT = 512 << 20


def source_files(root):
    require(root.is_dir() and not root.is_symlink(), "Select a regular source directory")
    files = {}
    remaining = LIMIT
    for path in root.rglob("*"):
        info = path.lstat()
        if stat.S_ISDIR(info.st_mode):
            continue
        name = path.relative_to(root).as_posix()
        g4.check_path(name, 640)
        require(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= remaining, f"Invalid file or budget: {name}")
        require(len(files) < g4.MAX_ENTRIES, "Too many files")
        remaining -= info.st_size
        files[name] = path.read_bytes()
        require(len(files[name]) == info.st_size, f"Source changed: {name}")
    require("manifest.json" in files and len(files["manifest.json"]) <= 2 << 20, "Expected manifest.json up to 2 MiB")
    return files


def create(destination, example, title):
    creator = g4.creator_identity()
    files = source_files(EXAMPLES / example)
    manifest = g4.read_json(files["manifest.json"], "manifest.json")
    manifest["id"] = str(uuid.uuid4())
    while camera.is_trial(manifest["id"]):
        manifest["id"] = str(uuid.uuid4())
    manifest["version"] = 1
    if title:
        require(title.strip() and title.isprintable(), "Invalid camera title")
        for key, path in manifest["localizations"].items():
            text = g4.read_json(files[path], path)
            text[manifest["title"]] = title
            files[path] = camera.encode(text)
    files["manifest.json"] = camera.encode(manifest)
    destination.mkdir()
    for name, data in files.items():
        out = destination / name
        out.parent.mkdir(exist_ok=True, parents=True)
        with out.open("xb") as stream:
            stream.write(data)
    return {"source": str(destination), "id": manifest["id"], "version": manifest["version"], "creator": creator}


def draft(source, index, recipes, *, official_nodes=None):
    files = source_files(source)
    if not index:
        require(not recipes, "--recipe requires --index-files")
        return files
    manifest = g4.read_json(files["manifest.json"], "manifest.json")
    require(isinstance(manifest, dict) and "files" not in manifest, "Use --index-files only with an unindexed draft")
    catalog = g4.official_node_catalog(official_nodes) if recipes else None
    remaining = LIMIT - sum(map(len, files.values()))
    for path in recipes:
        require(path.suffix.lower() == ".g4r" and path.stat().st_size <= 320 << 20, "Expected a .g4r file")
        content = g4.read_entries(path.read_bytes(), "recipe")
        remaining -= sum(map(len, content.values()))
        require(remaining >= 0 and len(files) + len(content) <= g4.MAX_ENTRIES, "Camera exceeds file budget")
        report = g4.check_recipe(content, catalog=catalog)
        prefix = "recipes/" + report["id"] + "/"
        require(not any(name.startswith(prefix) for name in files), "Recipe already present")
        files.update({prefix + name: value for name, value in content.items()})
        manifest["recipes"].append({key: report[key] for key in ("id", "version", "digest")})
    files["manifest.json"] = camera.encode_manifest(manifest, files)
    return files


def verify(path, work, *, release=False, official_nodes=None, language=None):
    files = camera.read(path)
    executable = work / "check-page"
    env = {k: v for k, v in os.environ.items() if k not in (
        "SDKROOT", "SWIFT_EXEC", "SWIFT_MODULE_CACHE_PATH", "IPHONEOS_DEPLOYMENT_TARGET", "MACOSX_DEPLOYMENT_TARGET")}
    subprocess.run(["xcrun", "--sdk", "macosx", "swiftc", "-parse-as-library", HERE / "camera_page.swift",
                    "-o", executable], check=True, env=env)
    recipes, warnings = [], []
    manifest, body = camera.check(files, executable, official_nodes=official_nodes, recipe_reports=recipes,
                                  language=language, warnings=warnings)
    warnings.extend(f"{r['id']}: {message}" for r in recipes for message in r["warnings"])
    g4.check_cover(files, "Camera", (1280, 960), warnings)
    for name, data in files.items():
        if name.endswith((".jpg", ".jpeg")):
            _, issues = g4.inspect_jpeg_cover(data, repository=True)
            warnings.extend(f"{name}: {i}" for i in issues)
        cover = re.fullmatch(r"(?:recipes/[^/]+/(?:nodes/[^/]+/[^/]+/)?)?media/cover\.jpg", name)
        if cover or name.startswith("body/") and name.endswith((".jpg", ".jpeg", ".png")):
            image_type = "public.png" if name.endswith(".png") else "public.jpeg"
            width = (640 if "/nodes/" in name else 1280) if cover else 0
            result = subprocess.run([executable, "--image", image_type, str(width)], input=data, capture_output=True)
            require(result.returncode == 0, name + ": expected one complete, decodable " + image_type + " image")
        if name.startswith("body/") and name.endswith(".png"):
            g4.check_static_png_chunks(data, name)
            pos = 8
            while pos < len(data):
                size, kind = struct.unpack_from(">I4s", data, pos)
                if kind in (b"tEXt", b"iTXt", b"zTXt", b"eXIf", b"tIME", b"caBX"):
                    warnings.append(f"{name}: PNG metadata {kind!r}")
                pos += 12 + size
    if release:
        require(not camera.is_trial(manifest["id"]), "A trial camera cannot be released")
        require(not warnings, "; ".join(warnings))
        g4.check_release_notices(files)
        for recipe in recipes:
            g4.check_release_notices(files, f"recipes/{recipe['id']}/", nodes=recipe["nodes"])
    report = {key: manifest[key] for key in ("cameraLevel", "id", "version", "captureModes", "recipes")}
    with path.open("rb") as stream:
        report["sha256"] = hashlib.file_digest(stream, "sha256").hexdigest()
    report.update(kind="camera", creator=g4.creator_identity(official_nodes), trial=camera.is_trial(manifest["id"]),
                  digest=g4.sha(files["manifest.json"]), warnings=warnings,
                  notChecked=["App and device support, installed node versions, gestures, rendering, saving",
                              "Rights, personal data, audio, fonts and metadata outside basic image checks"])
    report["recipeChecks"] = []
    report["materialIssues"] = [f"{r['id']}: {issue}" for r in recipes for issue in r["materialIssues"]]
    for recipe in recipes:
        unchecked = g4.recipe_not_checked(recipe)
        report["recipeChecks"].append({"id": recipe["id"], "compatibleCaptureModes": recipe["compatibleCaptureModes"],
                                       "officialNodes": recipe["officialNodes"],
                                       "notChecked": unchecked})
        report["notChecked"].extend(f"{recipe['id']}: {item}" for item in unchecked)
    return report, body, files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    new = commands.add_parser("init", help="Create a new editable camera with a fresh UUID")
    new.add_argument("source", type=Path)
    new.add_argument("--from", dest="example", choices=("starter", "field-m", "mms-03", "after-school"), default="starter")
    new.add_argument("--title")
    for command in ("build", "check", "preview"):
        p = commands.add_parser(command)
        p.add_argument("source", type=Path)
        if command != "check":
            p.add_argument("output", type=Path)
        if command == "preview":
            p.add_argument("--language", help="Preview a declared localization, e.g. en or zh-Hans (default: camera language)")
        if command == "build":
            p.add_argument("--trial", type=int, metavar="N", help="Build a separate local identity at trial revision N")
            p.add_argument("--index-files", action="store_true", help="Index a draft without a files table")
            p.add_argument("--recipe", action="append", type=Path, default=[], help="Embed a .g4r in this build")
        p.add_argument("--release", action="store_true", help="Require license notices and zero warnings")
        p.add_argument("--official-nodes", type=Path, help="Optional matching catalog for built-in node checks")
    args = parser.parse_args()
    try:
        if args.command == "init":
            report = create(args.source, args.example, args.title)
        else:
            output = getattr(args, "output", None)
            if output:
                suffix = ".g4c" if args.command == "build" else ".html"
                require(output.suffix == suffix and not os.path.lexists(output), "Choose a new " + suffix + " file")
                require(not output.resolve().is_relative_to(args.source.resolve()), "Output must be outside the source")
            with TemporaryDirectory(dir=output.parent if output else None) as folder:
                work = Path(folder).resolve()
                candidate = args.source
                if args.command == "build":
                    candidate = work / "camera.g4c"
                    require(args.trial is None or not args.release, "--trial and --release are mutually exclusive")
                    files = draft(args.source, args.index_files, args.recipe, official_nodes=args.official_nodes)
                    if args.trial is not None:
                        camera.apply_trial(files, args.trial)
                    camera.archive(files, candidate)
                require(candidate.is_file() and candidate.suffix.lower() == ".g4c", "Expected a .g4c file")
                report, body, files = verify(candidate, work, release=args.release, official_nodes=args.official_nodes,
                                             language=getattr(args, "language", None))
                if args.command == "preview":
                    from camera_preview import render
                    candidate = work / "preview.html"
                    candidate.write_text(render(body, files), encoding="utf-8")
                if output:
                    g4.require_shareable_materials(report)
                    os.link(candidate, output)
    except (ValueError, OSError, BadZipFile, RuntimeError, OverflowError, EOFError, zlib.error, TypeError,
            AttributeError, KeyError, IndexError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"G4C: {error}\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
