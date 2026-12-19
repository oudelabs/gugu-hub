#!/usr/bin/env python3
# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Required Notice: Copyright (c) 2026 杭州偶得网络科技有限公司
"""Package a G4 resource, fill draft digests, or wrap a node in a recipe for a phone trial.

Use g4_check.py in this directory to validate the result. For each GPU program a third-party node supplies WGSL
in shaders/<program>.wgsl for compilation at import. Recipes reference built-in nodes by ID and version only.
"""
import argparse
import base64
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import struct
from tempfile import TemporaryDirectory
import sys
import uuid
import zlib
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import g4_check  # noqa: E402


COMPRESS = {".json", ".txt", ".wgsl", ".wasm", ".cube", ".f32"}
NODE_TO_RECIPE_CATEGORY = {
    "portrait": "beauty",
    "adjust": "color",
    "film": "vintage",
    "creative": "art",
    "info": "decor",
    "other": "art",
}
_DC_LUM_COUNTS = (0, 1, 5, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0, 0)
_DC_LUM_SYMBOLS = (0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11)
_AC_EOB_COUNTS = (0, 2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)
_AC_EOB_SYMBOLS = (0x00, 0xF0)


def _huffman_codes(counts, symbols):
    codes = {}
    code = 0
    index = 0
    for length, count in enumerate(counts, start=1):
        for _ in range(count):
            codes[symbols[index]] = (code, length)
            code += 1
            index += 1
        code <<= 1
    return codes


_DC_CODES = _huffman_codes(_DC_LUM_COUNTS, _DC_LUM_SYMBOLS)
_AC_CODES = _huffman_codes(_AC_EOB_COUNTS, _AC_EOB_SYMBOLS)


def make_placeholder_jpeg(width, height):
    """Generate a dark gradient trial cover as a baseline JPEG without dependencies or EXIF, XMP, or COM metadata."""
    if width <= 0 or height <= 0 or width % 8 != 0 or height % 8 != 0:
        raise ValueError("Trial cover dimensions must be positive multiples of 8")
    out = bytearray()
    out += b"\xff\xd8"  # SOI
    # APP0 JFIF 1.01
    out += b"\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    # DQT table 0 uses step 8. The quantized DC of a constant 8×8 block is level - 128.
    out += b"\xff\xdb\x00\x43\x00" + bytes([8] * 64)
    # SOF0: 8-bit, YCbCr 4:4:4
    out += struct.pack(">2sHBHHB", b"\xff\xc0", 17, 8, height, width, 3)
    out += bytes((1, 0x11, 0, 2, 0x11, 0, 3, 0x11, 0))
    # DHT: DC table 0 + AC table 0 (EOB)
    out += b"\xff\xc4" + struct.pack(">HB", 3 + 16 + len(_DC_LUM_SYMBOLS), 0x00)
    out += bytes(_DC_LUM_COUNTS) + bytes(_DC_LUM_SYMBOLS)
    out += b"\xff\xc4" + struct.pack(">HB", 3 + 16 + len(_AC_EOB_SYMBOLS), 0x10)
    out += bytes(_AC_EOB_COUNTS) + bytes(_AC_EOB_SYMBOLS)
    # SOS
    out += b"\xff\xda\x00\x0c\x03\x01\x00\x02\x00\x03\x00\x00\x3f\x00"

    bit_buf = 0
    bit_len = 0
    scan = bytearray()

    def write_bits(value, length):
        nonlocal bit_buf, bit_len
        bit_buf = (bit_buf << length) | value
        bit_len += length
        while bit_len >= 8:
            bit_len -= 8
            byte = (bit_buf >> bit_len) & 0xFF
            scan.append(byte)
            if byte == 0xFF:
                scan.append(0x00)
        bit_buf &= (1 << bit_len) - 1

    eob_code, eob_len = _AC_CODES[0x00]
    dc_zero_code, dc_zero_len = _DC_CODES[0]
    prev = [0, 0, 0]
    cols = width // 8
    rows = height // 8
    for row in range(rows):
        # Use a dark blue-gray gradient so a trial cover remains visible.
        t = row / max(1, rows - 1)
        y_dc = round(38 - 18 * t) - 128
        cb_dc = round(132 - 4 * t) - 128
        cr_dc = round(126 + 2 * t) - 128
        row_dcs = (y_dc, cb_dc, cr_dc)
        for col in range(cols):
            for channel in range(3):
                target = row_dcs[channel]
                diff = target - prev[channel]
                prev[channel] = target
                if diff == 0:
                    write_bits(dc_zero_code, dc_zero_len)
                else:
                    mag = abs(diff)
                    category = mag.bit_length()
                    code, length = _DC_CODES[category]
                    write_bits(code, length)
                    bits = diff if diff > 0 else ((1 << category) - 1 + diff)
                    write_bits(bits, category)
                write_bits(eob_code, eob_len)
    if bit_len > 0:
        write_bits((1 << (8 - bit_len)) - 1, 8 - bit_len)
    out += scan
    out += b"\xff\xd9"  # EOI
    return bytes(out)


def source_entries(root, output, kind):
    entries = []
    total = 0
    for path in root.rglob("*"):
        if path == output:
            continue
        status = path.lstat()
        if stat.S_ISDIR(status.st_mode):
            continue
        name = path.relative_to(root).as_posix()
        g4_check.require(stat.S_ISREG(status.st_mode), "Expected a regular file in the resource directory: " + name)
        g4_check.require(not any(part.startswith(".") for part in path.relative_to(root).parts),
                         "Remove hidden files and system metadata from the resource directory: " + name)
        g4_check.check_path(name, g4_check.PATH_LIMITS[kind])
        total += status.st_size
        g4_check.require(total <= g4_check.LIMITS[kind], "Resource directory exceeds the package size limit")
        entries.append((name, path, status.st_size))
        g4_check.require(len(entries) <= g4_check.MAX_ENTRIES, "Resource directory exceeds the entry limit")
    return sorted(entries)


def prepare_manifest(manifest, entries, kind, catalog):
    g4_check.require(kind in ("node", "recipe"), "--prepare supports node and recipe drafts only")
    files = {}
    for name, path, size in entries:
        # Exclude platform builds from the inventory. The app ignores third-party builds and the validator warns about them.
        if name == g4_check.MANIFEST or re.fullmatch(r"(?:nodes/[^/]+/[^/]+/)?builds/.*", name):
            continue
        with path.open("rb") as source:
            files[name] = {"bytes": size, "sha256": hashlib.file_digest(source, "sha256").hexdigest()}
    changed = manifest.get("files") != files
    manifest["files"] = files
    if kind == "node":
        programs = manifest.get("programs", {})
        g4_check.require(isinstance(programs, dict), "programs must be an object")
        for name, program in programs.items():
            if isinstance(program, dict) and program.get("type") == "wgsl":
                shader = f"shaders/{name}.wgsl"
                g4_check.require(shader in files, "Missing full WGSL source: " + shader)
                changed |= program.get("source") != files[shader]
                program["source"] = files[shader]
    else:
        instances = manifest.get("nodes")
        g4_check.require(isinstance(instances, list), "nodes must be an array")
        for instance in instances:
            reference = instance.get("node") if isinstance(instance, dict) else None
            g4_check.require(isinstance(reference, dict), "Each recipe instance needs a node reference")
            path = f"nodes/{reference.get('id')}/{reference.get('version')}/{g4_check.MANIFEST}"
            if str(reference.get("id")).startswith(g4_check.OFFICIAL_PREFIX) and path not in files:
                # Built-in nodes are referenced by ID and version only.
                if "digest" in reference:
                    del reference["digest"]
                    changed = True
                continue
            g4_check.require(path in files, "Missing embedded node manifest: " + path)
            if reference.get("digest") != files[path]["sha256"]:
                reference["digest"] = files[path]["sha256"]
                changed = True
    if changed:
        return json.dumps(manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return None  # Preserve the complete manifest's bytes and package identity.


def pack(root, output, *, prepare=False, official_nodes=None, entries=None):
    root = root.resolve(strict=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    output = output.parent.resolve(strict=True) / output.name
    kind = g4_check.KINDS.get(output.suffix.lower())
    g4_check.require(kind, "Output must end in .g4n, .g4r, or .g4o")
    g4_check.require(root.is_dir() and (root / g4_check.MANIFEST).is_file(),
                     "Input must be a resource directory with manifest.json at its root")
    if entries is None:
        entries = source_entries(root, output, kind)
    manifest = g4_check.read_json((root / g4_check.MANIFEST).read_bytes(), g4_check.MANIFEST)
    g4_check.require(isinstance(manifest, dict), "manifest.json must be an object")
    catalog = g4_check.official_node_catalog(official_nodes) or {}
    prepared = prepare_manifest(manifest, entries, kind, catalog) if prepare else None
    with TemporaryDirectory(dir=output.parent) as directory:
        temporary = Path(directory) / output.name
        with ZipFile(temporary, "w") as archive:
            for name, path, size in entries:
                info = ZipInfo(name)
                info.create_system = 3
                info.external_attr = (stat.S_IFREG | 0o644) << 16
                info.compress_type = ZIP_DEFLATED if path.suffix in COMPRESS else ZIP_STORED
                if name == g4_check.MANIFEST and prepared is not None:
                    archive.writestr(info, prepared)
                    continue
                info.file_size = size
                with path.open("rb") as source, archive.open(info, "w") as target:
                    shutil.copyfileobj(source, target, 1 << 20)
        report = g4_check.check_package(temporary, official_nodes=official_nodes)
        g4_check.require_shareable_materials(report)
        os.replace(temporary, output)
    return report


PHOTO_LIMIT = 64 << 20


def _photo_dimensions(width, height):
    g4_check.require(1 <= width <= 8192 and 1 <= height <= 8192 and width * height <= 50_000_000,
                     "Overlay dimensions are invalid or exceed the mobile photo limit")


def _canvas_photo(data, mime):
    """Retain only the static, upright sRGB image, excluding descriptive metadata, location, and thumbnails."""
    if mime == "image/jpeg":
        parts = []
        last = 0
        for marker, body, start, end in g4_check.jpeg_segment_ranges(data):
            if marker in g4_check.JPEG_FRAMES:
                _photo_dimensions(*g4_check.frame_size(body))
            if 0xe0 <= marker <= 0xef or marker == 0xfe:
                parts.append(data[last:start])
                last = end
        return b"".join([*parts, data[last:]])

    if mime == "image/png":
        signature = b"\x89PNG\r\n\x1a\n"
        g4_check.require(data.startswith(signature) and data[8:16] == b"\0\0\0\rIHDR", "Invalid overlay PNG header")
        pixels = bytearray(signature)
        pos = len(signature)
        has_image = False
        while pos + 12 <= len(data):
            length = int.from_bytes(data[pos:pos + 4], "big")
            kind = data[pos + 4:pos + 8]
            end = pos + length + 12
            g4_check.require(end <= len(data) and zlib.crc32(memoryview(data)[pos + 4:end - 4])
                             == int.from_bytes(data[end - 4:end], "big"), "Corrupt overlay PNG data")
            if kind == b"IHDR":
                g4_check.require(pos == len(signature) and length == 13, "Invalid overlay PNG dimensions")
                _photo_dimensions(*struct.unpack_from(">II", data, pos + 8))
            g4_check.require(kind != b"acTL", "Overlay must be a static PNG")
            if kind in {b"IHDR", b"PLTE", b"tRNS", b"IDAT", b"IEND"}:
                if kind in {b"PLTE", b"tRNS"}:
                    g4_check.require(length <= (768 if kind == b"PLTE" else 256), "Invalid overlay PNG palette")
                pixels.extend(memoryview(data)[pos:end])
            else:
                g4_check.require(kind.isalpha() and kind[:1].islower(), "Overlay PNG contains an unrecognized critical chunk")
            has_image |= kind == b"IDAT" and length > 0
            if kind == b"IEND":
                g4_check.require(length == 0 and end == len(data) and has_image, "Invalid overlay PNG ending")
                return pixels
            pos = end
        raise g4_check.Invalid("Missing overlay PNG end marker")

    g4_check.require(data[:4] == b"RIFF" and data[8:12] == b"WEBP"
                     and int.from_bytes(data[4:8], "little") == len(data) - 8, "Invalid overlay WebP header")
    chunks = bytearray(b"WEBP")
    pos = 12
    has_image = False
    while pos + 8 <= len(data):
        kind = data[pos:pos + 4]
        length = int.from_bytes(data[pos + 4:pos + 8], "little")
        end = pos + 8 + length
        g4_check.require(end + length % 2 <= len(data), "Truncated overlay WebP data")
        body = memoryview(data)[pos + 8:end]
        if kind == b"VP8X":
            g4_check.require(pos == 12 and length == 10 and not body[0] & 2, "Overlay must be a static WebP")
            _photo_dimensions(1 + int.from_bytes(body[4:7], "little"), 1 + int.from_bytes(body[7:10], "little"))
            body = bytes([body[0] & 0x10, 0, 0, 0]) + bytes(body[4:10])
        elif kind in {b"VP8 ", b"VP8L"}:
            g4_check.require(not has_image, "Overlay WebP contains multiple images")
            if kind == b"VP8 ":
                g4_check.require(length >= 10 and body[3:6] == b"\x9d\x01\x2a", "Invalid overlay WebP VP8 frame")
                w, h = struct.unpack_from("<HH", body, 6)
                _photo_dimensions(w & 0x3fff, h & 0x3fff)
            else:
                g4_check.require(length >= 5 and body[0] == 0x2f, "Invalid overlay WebP VP8L frame")
                sizes = int.from_bytes(body[1:5], "little")
                _photo_dimensions(1 + (sizes & 0x3fff), 1 + ((sizes >> 14) & 0x3fff))
            has_image = True
        elif kind in {b"ANIM", b"ANMF"}:
            raise g4_check.Invalid("Overlay must be a static WebP")
        if kind in {b"VP8X", b"VP8 ", b"VP8L", b"ALPH"}:
            chunks.extend(data[pos:pos + 8])
            chunks.extend(body)
            if length % 2:
                chunks.append(0)
        pos = end + length % 2
    g4_check.require(pos == len(data) and has_image, "Overlay WebP is missing a complete image")
    return b"RIFF" + struct.pack("<I", len(chunks)) + chunks


def _stage_photo(value, spec, stage):
    header, separator, encoded = value.partition(",")
    extensions = {"data:image/png;base64": (".png",), "data:image/jpeg;base64": (".jpg", ".jpeg"),
                  "data:image/webp;base64": (".webp",)}
    suffix = next((ext for ext in extensions.get(header, ()) if ext in spec["accept"]), None)
    g4_check.require(separator and suffix, f"Overlay format is not allowed for parameter {spec['id']}")
    g4_check.require(0 < len(encoded) <= 4 * ((PHOTO_LIMIT + 2) // 3), "One overlay must not exceed 64 MiB")
    try:
        data = base64.b64decode(encoded, validate=True)
    except ValueError:
        raise g4_check.Invalid("Invalid Base64 overlay data") from None
    g4_check.require(len(data) <= PHOTO_LIMIT, "One overlay must not exceed 64 MiB")
    data = _canvas_photo(data, header[5:-7])
    path = "materials/" + hashlib.sha256(data).hexdigest() + suffix
    (stage / "materials").mkdir(exist_ok=True)
    (stage / path).write_bytes(data)
    return {"package": "recipe", "path": path}


def _node_instance_params(node_manifest, overrides=None, *, stage):
    params = {}
    for spec in node_manifest.get("parameters", []):
        if g4_check.indexed_material(spec) is not None:
            continue
        pid = spec["id"]
        default = spec["default"]
        if spec["type"] == "material":
            if g4_check.material_list(spec) is not None:
                params[pid] = g4_check.material_list_recipe_default(default)
            elif default == "unselected":
                params[pid] = "unselected"
            elif g4_check.is_audio_none(default):
                params[pid] = "none"
            elif g4_check.is_system_font(default):
                params[pid] = {"system": default["system"]}
            elif isinstance(default, dict):
                value = {"package": "node", "path": default["path"]}
                if "layout" in default:
                    value["layout"] = default["layout"]
                params[pid] = value
            else:
                params[pid] = {"package": "node", "path": default}
        else:
            params[pid] = default
    if overrides is not None:
        g4_check.require(isinstance(overrides, dict), "--params must contain a JSON object")
        photo_specs = {spec["id"]: spec for spec in node_manifest.get("parameters", [])
                       if spec["type"] == "material" and spec["kind"] == "image" and "control" in spec}
        table = overrides["parameters"] if (
            set(overrides.keys()) <= {"parameters", "nodeId", "version"}
            and isinstance(overrides.get("parameters"), dict)
        ) else overrides
        g4_check.require(len(photo_specs.keys() & table.keys()) <= 64, "--params exceeds the host limit of 64 photo parameters")
        for key, value in table.items():
            g4_check.require(key in params, f"--params includes an unknown or non-overridable node parameter: {key}")
            if key in photo_specs and isinstance(value, str) and value.startswith("data:"):
                spec = photo_specs[key]
                g4_check.require(spec.get("media") not in ("video", "motionPhoto"),
                                 f"{key} needs a movie and poster. Leave it unselected and choose media in GUGU")
                g4_check.require("sources" not in spec or any(s != "node" for s in spec["sources"]),
                                 f"{key} only accepts bundled photos")
                value = _stage_photo(value, spec, stage)
                if g4_check.material_list(spec) is not None:
                    items = params[key]["items"]
                    g4_check.require(len(items) < spec["list"]["max"], f"{key} is full")
                    value = {"items": [*items, value], "selected": len(items)}
            params[key] = value
    return params


def wrap_node_as_recipe(
    source,
    output,
    *,
    cover=None,
    params_file=None,
    category=None,
    recipe_id=None,
    recipe_version=1,
    title=None,
    author=None,
    license_file=None,
    cover_notice=None,
    official_nodes=None,
):
    """Wrap a third-party node package or draft in a single-node recipe for a phone trial."""
    source = source.resolve(strict=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    output = output.parent.resolve(strict=True) / output.name
    g4_check.require(output.suffix.lower() == ".g4r", "--wrap-recipe output must end in .g4r")
    if category is not None:
        g4_check.require(category in g4_check.RECIPE_CATEGORIES,
                         f"--category must be one of: {', '.join(sorted(g4_check.RECIPE_CATEGORIES))}")
    if recipe_id is None:
        recipe_id = str(uuid.uuid4())
    else:
        g4_check.require(bool(g4_check.RESOURCE_ID.fullmatch(recipe_id)), "--id must be a lowercase UUIDv4")
    g4_check.require(isinstance(recipe_version, int) and recipe_version >= 1, "--version must be a positive integer")
    overrides = None
    if params_file is not None:
        with params_file.open("rb") as stream:
            # Allow a 256 MiB recipe plus Base64 overhead and parameter data.
            limit = 4 * ((g4_check.LIMITS["recipe"] + 2) // 3) + (1 << 20)
            g4_check.require(os.fstat(stream.fileno()).st_size <= limit, "--params file exceeds the recipe size limit")
            raw_params = stream.read(limit + 1)
            g4_check.require(len(raw_params) <= limit, "--params file exceeds the recipe size limit")
            overrides = g4_check.read_json(raw_params, str(params_file))
            del raw_params
    cover_bytes = None
    if cover is not None:
        cover_bytes = cover.resolve(strict=True).read_bytes()

    # Enumerate regular draft files, excluding the previous output. Temporary files are created later.
    node_entries = source_entries(source, output, "node") if source.is_dir() else None
    with TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        used_node_placeholder_cover = False
        if node_entries is not None:
            node_pkg = tmp_dir / "node.g4n"
            if not (source / g4_check.COVER).is_file():
                cover_notice_path = "licenses/cover.txt"
                node_notice = next((path for name, path, _ in node_entries if name == cover_notice_path), None)
                original_notice = node_notice.read_bytes() if node_notice is not None else b""
                cover_files = {
                    g4_check.COVER: make_placeholder_jpeg(640, 480),
                    cover_notice_path: original_notice + (b"\n\n" if original_notice else b"") + (
                        b"Auto-generated 640x480 placeholder cover for local preview/testing.\n"
                        b"Use actual output or an accurate thematic illustration without EXIF for the published node cover.\n"
                    ),
                }
                node_entries = [entry for entry in node_entries if entry[0] not in cover_files]
                for name, data in cover_files.items():
                    path = tmp_dir / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(data)
                    node_entries.append((name, path, len(data)))
                node_entries.sort()
                used_node_placeholder_cover = True
            pack(source, node_pkg, prepare=True, official_nodes=official_nodes, entries=node_entries)
        else:
            g4_check.require(source.is_file() and source.suffix.lower() == ".g4n",
                             "--wrap-recipe requires a .g4n package or a node draft directory")
            g4_check.check_package(source, official_nodes=official_nodes)
            node_pkg = source

        stage = tmp_dir / "recipe"
        stage.mkdir()
        with ZipFile(node_pkg) as archive:
            manifest_raw = archive.read(g4_check.MANIFEST)
            node_digest = hashlib.sha256(manifest_raw).hexdigest()
            node_manifest = g4_check.read_json(manifest_raw, g4_check.MANIFEST)
            g4_check.require(node_manifest.get("kind") != "conversion",
                "Conversion nodes require a recipe manifest with uses.photo.conversion, "
                "uses.video.conversion, or uses.motionPhoto.conversion. Pack that draft with --prepare.")
            node_id = node_manifest["id"]
            node_version = node_manifest["version"]
            g4_check.require(not node_id.startswith(g4_check.OFFICIAL_PREFIX),
                             "A .g4r cannot embed a node with a reserved built-in ID")
            node_target = (stage / "nodes" / node_id / node_version).resolve()
            node_target.mkdir(parents=True, exist_ok=True)
            for name in archive.namelist():
                if name.endswith("/") or name.startswith("builds/"):
                    continue
                rel = Path(name)
                g4_check.require(not rel.is_absolute() and ".." not in rel.parts, f"Invalid path inside the node package: {name}")
                dest = (node_target / rel).resolve()
                g4_check.require(dest.is_relative_to(node_target), f"Path escapes the embedded node directory: {name}")
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(archive.read(name))

            default_lang = node_manifest["defaultLanguage"]
            node_locs = node_manifest["localizations"]
            default_strings = g4_check.read_json(archive.read(node_locs[default_lang]), node_locs[default_lang])
            default_title = default_strings.get(node_manifest["title"], node_id)
            default_desc = default_strings.get(node_manifest["description"], "")
            loc_map = {}
            loc_dir = stage / "localizations"
            loc_dir.mkdir(parents=True, exist_ok=True)
            for lang, loc_path in node_locs.items():
                strings = g4_check.read_json(archive.read(loc_path), loc_path)
                rel_loc = f"localizations/{lang.lower()}.json"
                loc_map[lang] = rel_loc
                payload = {
                    "recipe.title": title if title is not None else strings.get(node_manifest["title"], default_title),
                    "recipe.description": strings.get(node_manifest["description"], default_desc),
                }
                (stage / rel_loc).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        (stage / "media").mkdir(parents=True, exist_ok=True)
        used_placeholder_cover = cover_bytes is None
        (stage / "media/cover.jpg").write_bytes(
            make_placeholder_jpeg(1280, 960) if used_placeholder_cover else cover_bytes
        )

        lic_dir = stage / "licenses"
        lic_dir.mkdir(parents=True, exist_ok=True)
        recipe_terms = (g4_check.notice_text(license_file.read_bytes(), "--license") if license_file is not None
                        else g4_check.TRIAL_RECIPE_LICENSE + "\n")
        node_author = node_manifest["author"]["name"]
        (lic_dir / "license.txt").write_text(
            f"Recipe {recipe_id} (revision {recipe_version})\n\n"
            f"Bundled node {node_id} {node_version} by {node_author}, including any title or "
            f"description copied from it, remains under its original terms. See "
            f"nodes/{node_id}/{node_version}/{node_manifest['license']}.\n\n"
            f"Terms for the recipe creator's own contributions:\n{recipe_terms}",
            encoding="utf-8",
        )
        cover_note = (
            f"Auto-generated 1280x960 placeholder cover for preview/testing recipe {recipe_id}.\n"
            f"Replace media/cover.jpg with a real EXIF-free rendered result before public release.\n"
            if used_placeholder_cover else
            f"{g4_check.TRIAL_RECIPE_COVER}{recipe_id} (node {node_id} {node_version}).\n"
        )
        if cover_notice is not None:
            g4_check.require(not used_placeholder_cover, "--cover-notice requires --cover")
            cover_note = g4_check.notice_text(cover_notice.read_bytes(), "--cover-notice")
        (lic_dir / "cover.txt").write_text(cover_note, encoding="utf-8")

        instance_params = _node_instance_params(node_manifest, overrides, stage=stage)
        recipe_category = category or NODE_TO_RECIPE_CATEGORY.get(node_manifest.get("category"), "art")
        recipe_manifest = {
            "type": "ai.oude.recipe",
            "g4Level": g4_check.SUPPORTED_LEVEL,
            "id": recipe_id,
            "version": recipe_version,
            "category": recipe_category,
            "defaultLanguage": default_lang,
            "title": "recipe.title",
            "description": "recipe.description",
            "localizations": loc_map,
            "seed": int(node_digest[:8], 16),
            "nodes": [
                {
                    "id": "effect",
                    "node": {"id": node_id, "version": node_version},
                    "parameters": instance_params,
                    "position": [320, 120],
                }
            ],
            "routes": [
                {
                    "id": "main",
                    "nodes": ["effect"],
                }
            ],
            "uses": {
                "photo": {"enabled": True, "route": "main"},
                "motionPhoto": {"enabled": True, "route": "main"},
                "video": {"enabled": True, "route": "main"},
            },
            "cover": "media/cover.jpg",
            "license": "licenses/license.txt",
        }
        if node_manifest["kind"] == "assist":
            # All uses share this preview route, even when the assistant supplies audio.
            recipe_manifest["routes"] = [{"id": "main", "nodes": [], "assist": "effect"}]
        if author is not None:
            recipe_manifest["author"] = {"name": author}
        (stage / g4_check.MANIFEST).write_text(
            json.dumps(recipe_manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        report = pack(stage, output, prepare=True, official_nodes=official_nodes)
        if used_placeholder_cover or used_node_placeholder_cover:
            report["placeholderCover"] = True
        return report


# Hand-authored starting points for the public processing nodes. Keep the versions
# explicit so changes to the available parameters require an editorial decision.
INSTANCE_TEMPLATES = {
    "tone": ("1.0.1", {"ev": 0.1, "contrast": 0, "highlights": 0, "shadows": 0, "whites": 0, "blacks": 0}),
    "auto-exposure": ("1.0.1", {"metering": "highlight"}),
    "white-balance": ("1.0.1", {"temperature": 5500, "tint": 0}),
    "saturation": ("1.0.1", {"saturation": 0, "vibrance": 8}),
    "hsl": ("1.0.1", {
        "band": "blue",
        **{f"{band}_{channel}": 0
           for band in ("red", "orange", "yellow", "green", "aqua", "blue", "purple", "magenta")
           for channel in ("hue", "saturation", "lightness")},
    }),
    "curve": ("1.0.1", {
        "channel": "rgb", "rgb": [[0, 0], [0.25, 0.22], [0.75, 0.78], [1, 1]],
        **{channel: [[0, 0], [1, 1]] for channel in ("red", "green", "blue")},
    }),
    "lut": ("1.0.1", {
        "lookup_table": {"package": "node", "path": "materials/neutral.cube"}, "amount": 80,
        "input_encoding": "srgb", "output_encoding": "srgb", "interpolation": "tetrahedral",
    }),
    "fotufilm": ("1.1.0", {
        "film": "gold200", "grain": 0.45, "halation": 0.2,
        "stocks": {"package": "node", "path": "materials/stocks.f32"},
    }),
    "grain": ("1.0.1", {"amount": 0.45, "size": 1, "color": 0.15}),
    "halation": ("1.1.0", {"amount": 0.25, "size": 1, "threshold": 0.7}),
    "soft-glow": ("1.1.0", {"filter": "black-pro-mist", "density": "quarter"}),
    "vignette": ("1.0.1", {"amount": -0.4, "radius": 75, "feather": 70}),
    "film-accident": ("1.0.1", {"leak": 10, "dust": 15, "scratch": 0, "static_marks": 0}),
    "tilt-shift": ("1.0.1", {
        "style": "band", "blur": 3, "center": [0.5, 0.5], "range": 32, "transition": 24, "angle": 0,
    }),
    "rgb-split": ("1.0.1", {"distance": 1.5, "angle": 0}),
    "crop-rotate": ("1.0.1", {
        "aspect": "original", "center": [0.5, 0.5], "width": 100, "height": 100,
        "turns": 0, "angle": 0, "flip_h": False, "flip_v": False,
    }),
    "border": ("1.1.0", {
        "style": "classic", "aspect": "original", "finish": "white", "wall_size": 8, "film_format": "135",
        "scale": 85, "width": 8, "backdrop_kind": "solid", "backdrop_pattern": "cotton", "color": [1, 1, 1, 1],
        "backdrop_color_mode": "fixed", "backdrop_mood": "natural", "backdrop_image": "unselected",
        "corner_radius": 0, "shadow": 0, "capture_info": "off", "show_location": False, "custom_text": "",
        "font_bold": {"system": "bold"},
    }),
    "text": ("1.0.0", {
        "caption": "Here", "font": {"system": "medium"}, "color": [1, 1, 1, 1], "position": [0.5, 0.8],
        "size": 9, "rotation": 0, "opacity": 100, "blend": "normal", "shadow": 20, "stroke": 0,
        "placement": "overlay",
    }),
    "date-stamp": ("1.0.1", {
        "format": "yy-dot", "color": [1, 0.55, 0.18, 1], "position": [0.78, 0.9],
        "size": 0.035, "rotation": 0, "opacity": 90,
        "digits": {"package": "node", "path": "materials/digit-atlas.png"},
    }),
    "collage": ("1.0.0", {
        "aspect": "3-4", "template": "duo-v", "margin": 2, "gap": 1, "corner_radius": 0, "inner_shadow": 0,
        "slant_angle": 30, "backdrop_kind": "solid", "backdrop_pattern": "cotton", "background": [1, 1, 1, 1],
        "backdrop_color_mode": "fixed", "backdrop_mood": "natural", "backdrop_image": "unselected",
        **{f"photo_{i}": "unselected" for i in range(2, 10)},
        **{f"slot_{i}_source": 0 if i == 0 else -1 for i in range(9)},
        **{f"slot_{i}_offset": [0.5, 0.5] for i in range(9)},
        **{f"slot_{i}_zoom": 1 for i in range(9)},
    }),
    "image-overlay": ("1.1.0", {
        "image": "unselected", "position": [0.5, 0.5], "size": 40, "rotation": 0,
        "opacity": 90, "blend": "normal", "placement": "overlay",
    }),
    "double-exposure": ("1.0.1", {
        "image": "unselected", "mode": "screen", "strength": 0.55,
        "position": [0.5, 0.5], "scale": 100, "rotation": 0,
    }),
}


def builtin_instance(name, identifier, catalog):
    """Return a paste-ready recipe instance checked against the pinned public version."""
    g4_check.require(name in INSTANCE_TEMPLATES, "Choose a template from " + ", ".join(sorted(INSTANCE_TEMPLATES)))
    g4_check.require(g4_check.RECIPE_NAME.fullmatch(identifier), "Instance ID must match [a-z][a-z0-9-]{0,63}")
    version, values = INSTANCE_TEMPLATES[name]
    node = g4_check.OFFICIAL_PREFIX + name
    where = f"{node} {version}"
    spec = catalog.get(node, {}).get(version)
    g4_check.require(spec and spec.get("levelSource") and spec["kind"] == "processing" and spec["g4Level"] == 2,
                     f"No matching public G4 Level 2 processing declaration for {where}")

    def material(package, path, place):
        g4_check.check_path(path, g4_check.PATH_LIMITS["node"])
        g4_check.require(package == "node" and path in spec["nodeMaterials"],
                         f"{place} requires a material supplied by {where}")

    parameters = spec["instanceParameters"]
    g4_check.check_instance_keys(values, parameters.keys(), where + ".parameters")
    for key, value in values.items():
        place = f"{where}.parameters.{key}"
        g4_check.check_parameter_value(parameters[key], value, place, material)
        g4_check.check_media_result(spec.get("mediaControls", {}).get(key), value, place)
    return {"id": identifier, "node": {"id": node, "version": version}, "parameters": copy.deepcopy(values)}


RECIPE_EXAMPLES = {
    "last-train": ("after-school", "dcf6e829-e326-4a39-b486-5a39d78b4afe"),
    "mms": ("mms-03", "9863e540-3b87-4495-90bc-b7b88a0a9378"),
    "silver": ("mms-03", "01d87c4f-df07-4534-b648-8ff3b1aaaaf2"),
}


def skill_directory():
    folder = Path(__file__).resolve().parent
    return folder.parent if folder.name == "scripts" else folder.parent / "skills/gugu-creator"


def init_recipe(example, destination):
    """Make a new editable copy of one bundled recipe, retaining credit and provenance."""
    camera, identifier = RECIPE_EXAMPLES[example]
    source = skill_directory() / "assets/cameras" / camera / "recipes" / identifier
    g4_check.require(not destination.resolve().is_relative_to(source.resolve()), "Choose a directory outside the example")
    files = {key: path.read_bytes() for key, path, _ in source_entries(source, None, "recipe")}
    g4_check.require(g4_check.MANIFEST in files, "Missing example manifest")
    report = g4_check.check_recipe(files, catalog=g4_check.official_node_catalog())
    g4_check.require(report["id"] == identifier and not report["warnings"], "Check the bundled recipe example")
    draft = g4_check.read_json(files.pop(g4_check.MANIFEST), g4_check.MANIFEST)
    parent = {key: report[key] for key in ("id", "version", "digest")}
    draft["derivedFrom"] = [parent, *draft.get("derivedFrom", [])[:31]]
    draft.pop("files")
    draft.pop("author", None)
    draft.update(id=str(uuid.uuid4()), version=1)
    files[g4_check.MANIFEST] = json.dumps(draft, ensure_ascii=False, indent=2).encode()
    creator = g4_check.creator_identity()
    destination.mkdir()
    for key, data in files.items():
        path = destination / key
        path.parent.mkdir(exist_ok=True, parents=True)
        with path.open("xb") as out:
            out.write(data)
    return {"source": str(destination), "id": draft["id"], "version": 1, "derivedFrom": draft["derivedFrom"],
            "creator": creator}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--instance", nargs=2, metavar=("NODE", "ID"),
                        help="Print an editable JSON instance for nodes[]. Templates: " + ", ".join(sorted(INSTANCE_TEMPLATES)))
    parser.add_argument("--init-recipe", action="store_true",
                        help="Create a new editable recipe: --init-recipe {last-train,mms,silver} NEW_DIRECTORY")
    parser.add_argument("--prepare", action="store_true", help="Compute the draft's manifest digests and write them only to the output package")
    parser.add_argument("--wrap-recipe", action="store_true",
                        help="Wrap a .g4n or node draft directory in an importable .g4r for trial shooting")
    parser.add_argument("--cover", type=Path, help="With --wrap-recipe: use a 1280×960 JPEG cover without EXIF. Omit to generate a trial cover")
    parser.add_argument("--params", type=Path, help="With --wrap-recipe: override node defaults using JSON, including exports from preview_g4.py")
    parser.add_argument("--category", help=f"With --wrap-recipe: set the recipe category ({'/'.join(sorted(g4_check.RECIPE_CATEGORIES))})")
    parser.add_argument("--id", dest="recipe_id", help="With --wrap-recipe: set the recipe UUIDv4. Generated automatically by default")
    parser.add_argument("--version", dest="recipe_version", type=int, help="With --wrap-recipe: set the recipe revision (default 1)")
    parser.add_argument("--title", help="With --wrap-recipe: use one title across all languages. Defaults to localized node titles")
    parser.add_argument("--author", metavar="NAME", help="With --wrap-recipe: set the recipe author's name. Omit for no attribution")
    parser.add_argument("--cover-notice", type=Path, metavar="FILE",
                        help="With --wrap-recipe --cover: UTF-8 cover source, author and license notice")
    parser.add_argument("--license", dest="license_file", type=Path, metavar="FILE",
                        help="With --wrap-recipe: UTF-8 text of the license for the author's recipe contribution")
    parser.add_argument("directory", nargs="?", type=Path, help="Resource directory. With --wrap-recipe, a .g4n or node draft directory")
    parser.add_argument("output", nargs="?", type=Path, help="Output .g4n, .g4r, or .g4o. Replaces an existing file only after successful validation")
    parser.add_argument("--official-nodes", type=Path, metavar="JSON", help=argparse.SUPPRESS)
    args = parser.parse_intermixed_args()
    if args.instance:
        if args.directory or args.output or args.prepare or args.wrap_recipe or args.init_recipe or args.official_nodes:
            parser.error("Use --instance NODE ID on its own")
    elif args.directory is None or args.output is None:
        parser.error("Provide a source and an output path")
    if args.wrap_recipe and args.prepare:
        parser.error("--wrap-recipe computes digests automatically. Omit --prepare.")
    if not args.wrap_recipe and any(
        value is not None for value in (args.cover, args.params, args.category, args.recipe_id, args.recipe_version, args.title,
                                        args.author, args.license_file, args.cover_notice)
    ):
        parser.error("--cover/--params/--category/--id/--version/--title/--author/--license/--cover-notice can only be used with --wrap-recipe.")
    try:
        if args.instance:
            rules = skill_directory() / "references" / g4_check.BUILTIN_RULES
            report = builtin_instance(*args.instance, catalog=g4_check.official_node_catalog(rules))
        elif args.init_recipe:
            if args.prepare or args.wrap_recipe or args.official_nodes or str(args.directory) not in RECIPE_EXAMPLES:
                parser.error("Use --init-recipe {last-train,mms,silver} NEW_DIRECTORY on its own")
            report = init_recipe(str(args.directory), args.output)
        elif args.wrap_recipe:
            report = wrap_node_as_recipe(
                args.directory,
                args.output,
                cover=args.cover,
                params_file=args.params,
                category=args.category,
                recipe_id=args.recipe_id,
                recipe_version=1 if args.recipe_version is None else args.recipe_version,
                title=args.title,
                author=args.author,
                license_file=args.license_file,
                cover_notice=args.cover_notice,
                official_nodes=args.official_nodes,
            )
        else:
            report = pack(args.directory, args.output, prepare=args.prepare, official_nodes=args.official_nodes)
    except (OSError, g4_check.Invalid) as error:
        parser.exit(1, f"Packaging failed: {error}\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
