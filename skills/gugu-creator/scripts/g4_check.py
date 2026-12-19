#!/usr/bin/env python3
# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Required Notice: Copyright (c) 2026 杭州偶得网络科技有限公司
"""Validate the contents, manifest, and file identities of G4 node, recipe, and original media packages.

Applies the static rules for the G4 package format, node runtime, recipes, and original media.
This check decodes bundled 3D LUTs. It does not compile or execute node programs.

The app reserves the ai.oude.node. prefix for built-in nodes and rejects external nodes with these IDs.
Recipes reference built-in nodes by ID and version. The app checks their availability at import.
Third-party nodes include shaders/. The app ignores their platform builds.
"""
import argparse
import hashlib
import io
import json
import math
import re
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import unicodedata
import zlib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile

KINDS = {".g4n": "node", ".g4r": "recipe", ".g4o": "original"}
TYPES = {"node": "ai.oude.node", "recipe": "ai.oude.recipe", "original": "ai.oude.original"}
LIMITS = {"node": 256 << 20, "recipe": 256 << 20, "original": 2 << 30}
PATH_LIMITS = {"node": 255, "recipe": 512, "original": 255}
MAX_ENTRIES = 10_000
# 每条路线（按来源分别计）最多的节点实例数，含转换节点和停用实例；输入、输出与 RAW 显影是宿主节点，不计。
MAX_RECIPE_ROUTE_NODES = 16
MANIFEST = "manifest.json"
COVER = "media/cover.jpg"
SUPPORTED_LEVEL = 2

NODE_CATEGORIES = {"adjust", "film", "portrait", "creative", "info", "other"}
RECIPE_CATEGORIES = {"beauty", "color", "vintage", "art", "mode", "decor", "uncategorized"}
SOURCES = {"system", "raw", "linear-raw", "log"}
UNITS = {"%", "°", "EV", "K", "ref px", "×", "s"}
CONTROLS = {"number": "slider", "integer": "slider", "boolean": "toggle", "choice": "picker",
            "color": "color", "point": "layout", "curve": "curve", "text": "textField", "material": "file"}
# Additional control types supported for each parameter type.
EXTRA_CONTROLS = {"point": {"crop", "mask", "collage"}, "number": {"layout"}, "choice": {"backdrop"}}
BACKDROP_KINDS = {"solid", "pattern", "image", "blur"}
BACKDROP_PATTERNS = {
    "cotton", "watercolor", "linen",
    "grid", "dots", "pinstripe", "gingham", "checker", "herringbone", "diamond", "terrazzo",
    "polka", "dalmatian", "daisy", "blossom", "botanical",
}
BACKDROP_COLOR_MODES = {"fixed", "adaptive-light", "adaptive-dark"}
BACKDROP_BLUR_MOODS = {"natural", "spotlight", "airy"}
KNOWN_CONTROLS = set(CONTROLS.values()) | {control for controls in EXTRA_CONTROLS.values() for control in controls}
CURVE_POINTS = 16
CURVE_GAP = 0.01
ASPECT = re.compile(r"free|original|[1-9][0-9]{0,3}-[1-9][0-9]{0,3}")
MATERIALS = {"image": {".png", ".jpg", ".jpeg", ".webp"}, "numericImage": {".png"},
             "lut3d": {".cube", ".png"}, "buffer": {".f32"}, "font": {".ttf", ".otf"},
             "audio": {".wav", ".m4a"}}
AUDIO_EXTENSIONS = {".wav", ".m4a"}
AUDIO_EVENTS = {"control", "capture", "recordStop"}
AUDIO_MIN_SECONDS = 0.020
# Not a product limit: only guards against forged files that decode into huge PCM.
AUDIO_DECODE_SAFETY_SECONDS = 3_600.0
AUDIO_MAX_ENTRIES = 4
AUDIO_MAX_ROUTE_ENTRIES = 4
AUDIO_PICKS = {"selected", "cycle", "random"}
MATERIAL_LIST_MIN = 2
MATERIAL_LIST_MAX = 16
MATERIAL_LIST_NAME_MAX = 64
AUDIO_TIMELINE_MAX = 8
AUDIO_TIMELINE_FIELDS = {"in", "out", "at", "volume", "loop"}
TIMELINE_SECONDS_MAX = 86_400
AUDIO_MIN_RATE = 8_000
AUDIO_MAX_RATE = 96_000
MPEG4_SAMPLE_RATES = (96_000, 88_200, 64_000, 48_000, 44_100, 32_000, 24_000, 22_050,
                      16_000, 12_000, 11_025, 8_000, 7_350)
LUT_LAYOUTS = {"horizontalStrip", "verticalStrip", "hald", "squareTiles"}
# Encoding identifiers for LUTs. See node-guide.en.md, LUT encoding declaration.
LUT_ENCODINGS = {"srgb", "display-p3", "linear-rec2020", "bt709-gamma22", "bt709-gamma24", "bt709-bt1886",
                 "rec2020-apple-log", "apple-gamut-apple-log2", "f-gamut-flog", "f-gamut-flog2",
                 "f-gamut-c-flog2-c", "s-gamut3-cine-slog3", "s-gamut3-slog3", "v-gamut-vlog", "arri-wg3-logc3",
                 "arri-wg4-logc4", "red-wg-log3g10", "rec2020-nlog", "cinema-gamut-clog2", "cinema-gamut-clog3",
                 "rec2020-llog", "d-gamut-dlog", "davinci-wide-gamut-intermediate"}
DISPLAY_LUT_ENCODINGS = {"srgb", "display-p3", "bt709-gamma22", "bt709-gamma24", "bt709-bt1886"}
SCENE_LUT_ENCODINGS = LUT_ENCODINGS - DISPLAY_LUT_ENCODINGS - {"linear-rec2020"}
COLOR_DOMAIN_INPUTS = {"scene", "display", "any"}
COLOR_DOMAIN_OUTPUTS = {"scene", "display", "preserve"}
FORMATS = {"rgba32float", "rgba16float", "r32float"}
TEXTURED = {"person.mask", "foreground.mask", "skin.mask", "sky.mask", "depth.map", "motion.vectors", "text.raster", "recipe.input"}
EVENTS = {"touch", "device.shake", "audio.onset"}
ANALYZED = {"face.landmarks", "face.mesh", "person.mask", "foreground.mask", "skin.mask", "sky.mask", "depth.map",
            "subject.bounds"}
SEMANTICS = {"capture.datetime", "capture.random", "capture.exif", "capture.exposure", "capture.source", "capture.location",
             "camera.state", "image.presentation", "image.inputDomain", "image.headroom", "device.gravity", "device.acceleration",
             "device.rotationRate", "device.attitude", "device.heading", "audio.samples", "audio.levels",
             "face.landmarks", "face.mesh", "recipe.rawExposure", "subject.bounds"} | TEXTURED | EVENTS
EXIF_FIELDS = {"iso", "exposureSeconds", "fNumber", "focalLengthMM", "focalLength35mmMM", "camera"}
PLATFORMS = {"metal-ios": (".metallib", b"MTLB"), "metal-macos": (".metallib", b"MTLB"),
             "vulkan": (".spv", b"\x03\x02#\x07")}
ASSET_KINDS = {"photo", "video", "embeddedMotionPhoto"}

SHA256 = re.compile(r"[0-9a-f]{64}")
# Node IDs have 1–8 dot-separated lowercase alphanumeric segments. Hyphens are allowed after the first character, up to 128 characters overall.
NODE_ID = re.compile(r"(?=[a-z0-9.-]{1,128}\Z)[a-z0-9][a-z0-9-]{0,63}(?:\.[a-z0-9][a-z0-9-]{0,63}){0,7}")
# The GUGU app reserves this namespace for built-in nodes.
OFFICIAL_PREFIX = "ai.oude.node."
# Recipe and original media IDs are lowercase UUIDv4. See g4.en.md, ID format.
RESOURCE_ID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}")
DERIVED_LIMIT = 32
NAME = re.compile(r"[a-z][a-z0-9_]{0,63}")
RECIPE_NAME = re.compile(r"[a-z][a-z0-9-]{0,63}")
SEGMENT = re.compile(r"[a-z0-9_-][a-z0-9._-]*")
NODE_VERSION = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
LANGUAGE = re.compile(r"[A-Za-z]{2,8}(-[A-Za-z0-9]{1,8})*")
CONTROL_CHARACTERS = re.compile("[\x00-\x1f\x7f-\x9f\u2028\u2029]")

LOCAL = struct.Struct("<4s5H3I2H")
END = struct.Struct("<4s4H2IH")
ZIP64_END = struct.Struct("<4sQ2H2I4Q")
ZIP64_LOCATOR = struct.Struct("<4sIQI")
FORBIDDEN_ZIP_FLAGS = (1 << 0) | (1 << 3) | (1 << 6) | (1 << 13)


class Invalid(ValueError):
    pass


# Use the SHA-256 of the normalized layout for each ABI level. Prefer the local layout file when available.
ABI_LAYOUTS = {1: "8263fb70edd4bc232e767cb46f9fd0bc942ed6b8a74cb5c20dead99d8972731e",
               2: "5fb12ca9937acf89d297e7b23884d329e9839bfa99af814752497c17db43d71d"}
WGSL_BLANK = frozenset("\t\n\v\f\r \x85\u200e\u200f\u2028\u2029")
WGSL_LINE_BREAK = frozenset("\n\v\f\r\x85\u2028\u2029")


def canonical_wgsl(text):
    """Replace comments and whitespace runs with a space, then trim before hashing UTF-8 for toolchain.abi."""
    pieces, index = [], 0
    while index < len(text):
        pair = text[index:index + 2]
        if pair == "//":
            while index < len(text) and text[index] not in WGSL_LINE_BREAK:
                index += 1
            pieces.append(" ")
        elif pair == "/*":
            depth = 0
            while True:
                require(index < len(text), "Unterminated block comment in ABI layout")
                pair = text[index:index + 2]
                if pair == "/*":
                    depth, index = depth + 1, index + 2
                elif pair == "*/":
                    depth, index = depth - 1, index + 2
                    if depth == 0:
                        break
                else:
                    index += 1
            pieces.append(" ")
        else:
            pieces.append(" " if text[index] in WGSL_BLANK else text[index])
            index += 1
    return re.sub(" +", " ", "".join(pieces)).strip(" ").encode("utf-8")


def abi_layout_sha256(abi):
    """Return the normalized digest for the declared layout level."""
    here = Path(__file__).resolve().parent
    name = f"g4-abi-{abi}.wgsl"
    for candidate in (here.parent / "schemas" / name, here.parent / "references" / name, here / name):
        if candidate.is_file():
            return sha(canonical_wgsl(candidate.read_text(encoding="utf-8")))
    return ABI_LAYOUTS.get(abi)


# WASM modules


def leb(data, offset, end):
    value = shift = 0
    while True:
        require(offset < end and shift < 35 and (shift < 28 or data[offset] <= 15), "Invalid WASM integer encoding")
        byte = data[offset]
        offset += 1
        value |= (byte & 0x7f) << shift
        shift += 7
        if not byte & 0x80:
            return value, offset


def wasm_sections(data, where):
    """Read import count, start presence, exports, and the exported memory limit without validating instructions."""
    require(data[:8] == b"\x00asm\x01\x00\x00\x00", where + " is not a WebAssembly version 1 module")
    offset, imports, start, exports, memories = 8, 0, False, {}, []
    seen = set()
    while offset < len(data):
        section = data[offset]
        size, offset = leb(data, offset + 1, len(data))
        end = offset + size
        require(end <= len(data), where + " section extends beyond the module")
        if section in (2, 5, 7, 8):
            require(section not in seen, where + " duplicate WASM section")
            seen.add(section)
        if section == 2:
            imports, cursor = leb(data, offset, end)
            require(imports or cursor == end, where + " invalid WASM import section size")
        elif section == 5:
            count, cursor = leb(data, offset, end)
            require(count == 1, where + " must declare one linear memory")
            flags, cursor = leb(data, cursor, end)
            minimum, cursor = leb(data, cursor, end)
            maximum, cursor = leb(data, cursor, end)
            require(flags == 1 and cursor == end and minimum <= maximum <= 1024,
                    where + " requires unshared 32-bit memory with a maximum of at most 1024 pages")
            memories.append((flags, minimum, maximum))
        elif section == 7:
            count, cursor = leb(data, offset, end)
            for _ in range(count):
                length, cursor = leb(data, cursor, end)
                require(cursor + length < end, where + " truncated WASM export")
                name = data[cursor:cursor + length].decode("utf-8")
                require(name not in exports, where + " duplicate WASM export")
                cursor += length
                kind = data[cursor]
                index, cursor = leb(data, cursor + 1, end)
                exports[name] = (kind, index)
            require(cursor == end, where + " invalid WASM export section size")
        elif section == 8:
            start = True
        offset = end
    return imports, start, exports, memories


def check_wasm(data, required, where):
    imports, start, exports, memories = wasm_sections(data, where)
    require(imports == 0, where + " must have no imports")
    require(not start, where + " must have no start function")
    memory = exports.get("memory")
    require(memory is not None and memory[0] == 2 and memory[1] < len(memories), where + " must export memory")
    missing = sorted(name for name in required if exports.get(name, (None,))[0] != 0)
    require(not missing, where + " is missing exports: " + ", ".join(missing))


def require(condition, message):
    if not condition:
        raise Invalid(message)


OFFICIAL_NODES = "official-nodes.json"

BUILTIN_RULES = "builtin-validation.json"


def catalog_path(path=None):
    if path is not None:
        return Path(path)
    here = Path(__file__).resolve().parent
    if here.name == "scripts":
        return here.parent / "references" / BUILTIN_RULES
    return here.parent / "schemas" / OFFICIAL_NODES


def creator_identity(official_nodes=None):
    """Identify the distribution separately from the checker and rules actually in use."""
    checker = Path(__file__).resolve()
    identity = {"checkerSHA256": sha(checker.read_bytes())}
    manifest = checker.parent.parent / "references/source-manifest.json"
    if checker.parent.name == "scripts" and manifest.is_file():
        identity["releaseSHA256"] = sha(manifest.read_bytes())
    rules = catalog_path(official_nodes)
    if rules.is_file():
        data = rules.read_bytes()
        identity["rulesSHA256"] = sha(data)
        document = read_json(data, rules.name)
        if isinstance(document, dict) and document.get("format") == "gugu-builtin-validation":
            identity["iosVersion"] = document.get("iosVersion")
    return identity


def official_node_catalog(path=None):
    """Load a supplied catalog, the bundled validation rules or the authoring catalog."""
    default = path is None
    path = catalog_path(path)
    if default and not path.is_file():
        require(path.name != BUILTIN_RULES, f"Missing {BUILTIN_RULES}. Reinstall the complete GUGU Creator skill")
        return None
    return parse_node_catalog(path.read_bytes(), path)


def parse_node_catalog(data, path):
    document = read_json(data, path.name)
    require(isinstance(document, dict), path.name + " must be an object")
    public = document.get("format") == "gugu-builtin-validation"
    if public:
        object_fields(document, {"format", "iosVersion", "rules"}, set(), path.name)
        require(isinstance(document["iosVersion"], str) and NODE_VERSION.fullmatch(document["iosVersion"]),
                path.name + " must specify a target iOS version")
    entries = document.get("rules" if public else "nodes")
    require(isinstance(entries, list) and entries, path.name + " must contain built-in node declarations")
    catalog = {}
    for item in entries:
        require(isinstance(item, dict) and isinstance(item.get("id"), str) and NODE_ID.fullmatch(item["id"])
                and item["id"].startswith(OFFICIAL_PREFIX)
                and item["id"] not in catalog and isinstance(item.get("versions"), list) and item["versions"],
                path.name + " contains an invalid node entry")
        versions = {}
        for entry in item["versions"]:
            require(isinstance(entry, dict) and isinstance(entry.get("version"), str)
                    and NODE_VERSION.fullmatch(entry["version"]) and entry["version"] not in versions,
                    f"{path.name} has an invalid version entry for {item['id']}")
            if public:
                object_fields(entry, {"version", "g4Level", "kind", "instanceParameters", "nodeMaterials"},
                              {"videoGeometry", "mediaControls", "overlayItemCount", "audioEntryCount", "conversion"},
                              path.name)
                entry["levelSource"] = "GUGU iOS " + document["iosVersion"]
            else:
                require(isinstance(entry.get("package"), str) and SHA256.fullmatch(entry["package"]),
                        f"{path.name} has an invalid package identity for {item['id']}")
            require(is_int(entry.get("g4Level")) and entry["g4Level"] >= 2,
                    f"{path.name} has no valid g4Level for {item['id']} {entry['version']}")
            require(entry.get("videoGeometry") in (None, "preserve", "affine", "warp"),
                    f"{path.name} has an invalid video geometry")
            controls = entry.get("mediaControls", {})
            require(isinstance(controls, dict) and all(NAME.fullmatch(key) and media in ("image", "motionPhoto", "video")
                    for key, media in controls.items()), f"{path.name} has invalid media controls")
            if "overlayItemCount" in entry:
                count = entry["overlayItemCount"]
                require(type(count) is int and 1 <= count <= 64 and entry.get("kind") == "assist",
                        f"{path.name} has an invalid overlay item count")
            if "audioEntryCount" in entry:
                count = entry["audioEntryCount"]
                require(is_int(count) and 0 <= count <= AUDIO_MAX_ENTRIES
                        and entry.get("kind") in ("processing", "assist") and "conversion" not in entry,
                        f"{path.name} has an invalid audio entry count")
            if "captureAssist" in entry:
                require(entry["captureAssist"] == "poseGuide" and "conversion" not in entry,
                        f"{path.name} has an invalid capture assistance declaration")
            if "conversion" in entry:
                for outputs in conversion_sources(entry, path.name).values():
                    for output in outputs.values():
                        require(isinstance(output, dict), f"{path.name} has an invalid conversion output")
                        if "audioTrackCount" in output:
                            count = output["audioTrackCount"]
                            require(is_int(count) and 0 <= count <= AUDIO_MAX_ENTRIES and "audioTracks" not in output,
                                    f"{path.name} has an invalid conversion audio track count")
            if "instanceParameters" in entry:
                specs = entry["instanceParameters"]
                require(isinstance(specs, dict) and all(NAME.fullmatch(k) and isinstance(v, dict)
                        and v.get("type") in CONTROLS and v.get("quickSetting", False) is False
                        for k, v in specs.items())
                        and controls.keys() <= specs.keys(), f"{path.name} has invalid instance parameters")
                materials = entry.get("nodeMaterials")
                require(isinstance(materials, list) and all(isinstance(p, str) and p.startswith("materials/")
                        for p in materials), f"{path.name} has invalid node materials")
            versions[entry["version"]] = entry
        catalog[item["id"]] = versions
    return catalog


def route_assist(route):
    """Return the route's capture assistance instance ID as a list of zero or one."""
    return [route["assist"]] if "assist" in route else []


def builtin_version(catalog, node_id, version):
    """Use the highest patch in the same series, or the nearest higher minor if that series is absent."""
    wanted = tuple(map(int, version.split(".")))
    candidates = [tuple(map(int, item.split("."))) for item in catalog.get(node_id, {})]
    candidates = [item for item in candidates if item[0] == wanted[0] and item[1] >= wanted[1]]
    best = min(candidates, key=lambda item: (item[1], -item[2]), default=None)
    if best is None or best < wanted:
        return None
    return ".".join(map(str, best))


def video_plan_geometry(manifest):
    variant = manifest.get("definition", manifest).get("variants", {}).get("video")
    if variant is None:
        return None
    return manifest["execution"][variant["plan"]].get("geometry", "preserve")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def is_int(value):
    return type(value) is int


def is_number(value):
    return type(value) in (int, float) and math.isfinite(value)


# ZIP containers


def directory_record(data):
    require(len(data) >= END.size, "Missing ZIP end of central directory record")
    directory_end = len(data) - END.size
    magic, *values, comment = END.unpack_from(data, directory_end)
    require(magic == b"PK\x05\x06" and comment == 0, "G4 requires a ZIP with no archive comment")
    locator = directory_end - ZIP64_LOCATOR.size
    if locator >= 0 and data[locator:locator + 4] == b"PK\x06\x07":
        _, disk, directory_end, disks = ZIP64_LOCATOR.unpack_from(data, locator)
        require(disk == 0 and disks == 1 and directory_end + ZIP64_END.size <= locator, "Invalid ZIP64 locator")
        magic, size, _, _, *resolved = ZIP64_END.unpack_from(data, directory_end)
        require(magic == b"PK\x06\x06" and directory_end + 12 + size == locator, "Invalid ZIP64 end of central directory record")
        sentinels = (0xffff,) * 4 + (0xffffffff,) * 2
        require(all(value in (sentinel, actual) for value, sentinel, actual in zip(values, sentinels, resolved)),
                "ZIP64 and ZIP end records disagree")
        values = resolved
    disk, directory_disk, disk_entries, entries, directory_bytes, directory_offset = values
    require(disk == directory_disk == 0 and disk_entries == entries, "G4 does not support multi-disk ZIP archives")
    require(directory_offset + directory_bytes == directory_end, "ZIP central directory offset or size does not match")
    # Bound the actual central directory before ZipFile allocates objects for every entry.
    require(0 < entries <= MAX_ENTRIES, f"Expected 1 to {MAX_ENTRIES} ZIP entries")
    offset = directory_offset
    for _ in range(entries):
        require(offset + 46 <= directory_end and data[offset:offset + 4] == b"PK\x01\x02",
                "Invalid ZIP central directory")
        offset += 46 + sum(struct.unpack_from("<HHH", data, offset + 28))
    require(offset == directory_end, "ZIP central directory count or size does not match")
    return entries, directory_offset


def local_sizes(extra, plain, compressed):
    original = plain, compressed
    count = original.count(0xffffffff)
    sizes, seen, offset = original, False, 0
    while offset < len(extra):
        require(offset + 4 <= len(extra), "Missing ZIP local extra field header")
        marker, size = struct.unpack_from("<HH", extra, offset)
        start, offset = offset + 4, offset + 4 + size
        require(offset <= len(extra), "Invalid ZIP local extra field length")
        if marker == 1:
            require(not seen and size >= 8 * count, "Duplicate or missing ZIP64 local size field")
            values = iter(struct.unpack_from("<" + "Q" * count, extra, start))
            sizes = tuple(next(values) if value == 0xffffffff else value for value in original)
            seen = True
    require(count == 0 or seen, "Missing ZIP64 local extra field")
    return sizes


def check_path(name, limit):
    require(len(name.encode()) <= limit, "Path is too long: " + name)
    parts = name.split("/")
    require(all(part and len(part.encode()) <= 255 and SEGMENT.fullmatch(part) for part in parts),
            "Invalid path. Use lowercase letters, digits, periods, underscores, and hyphens. No segment may begin with a period: " + name)


def read_entries(data, kind):
    """Validate a ZIP under the G4 file format and return {path: original bytes}."""
    entries, directory_offset = directory_record(data)
    with ZipFile(io.BytesIO(data)) as archive:
        records = archive.infolist()
        require(entries == len(records) and directory_offset == archive.start_dir, "ZIP central directory offset or entry count does not match")
        require(0 < len(records) <= MAX_ENTRIES, f"Expected 1 to {MAX_ENTRIES} ZIP entries")
        require(sum(record.file_size for record in records) <= LIMITS[kind],
                f"Uncompressed size exceeds {LIMITS[kind] >> 20} MiB")
        names = [record.filename for record in records]
        require(len(set(names)) == len(names), "Duplicate path")
        name_set = set(names)
        for name in names:
            check_path(name, PATH_LIMITS[kind])
            prefix = name
            while "/" in prefix:
                prefix = prefix.rsplit("/", 1)[0]
                require(prefix not in name_set, "File path is also a directory prefix: " + prefix)
        offset, files = 0, {}
        for record in sorted(records, key=lambda item: item.header_offset):
            mode = stat.S_IFMT(record.external_attr >> 16) if record.create_system == 3 else 0
            require(record.filename == record.orig_filename and not record.comment and not record.is_dir()
                    and not record.external_attr & 0x10 and mode in (0, stat.S_IFREG) and record.volume == 0,
                    "Expected a regular file entry without a comment: " + record.filename)
            require(record.compress_type in (ZIP_STORED, ZIP_DEFLATED) and not record.flag_bits & FORBIDDEN_ZIP_FLAGS,
                    "Entry uses encryption, a data descriptor, or a compression method other than store or deflate: " + record.filename)
            require(record.header_offset == offset and offset + LOCAL.size <= archive.start_dir,
                    "Unexpected data before or between ZIP entries")
            signature, _, flags, method, _, _, crc, compressed, plain, name_bytes, extra_bytes = (
                LOCAL.unpack_from(data, offset))
            start = offset + LOCAL.size
            extra = start + name_bytes
            contents = extra + extra_bytes
            plain, compressed = local_sizes(data[extra:contents], plain, compressed)
            require(signature == b"PK\x03\x04" and data[start:extra] == record.filename.encode("ascii")
                    and (flags, method, crc, plain, compressed) == (
                        record.flag_bits, record.compress_type, record.CRC, record.file_size, record.compress_size),
                    "Local header disagrees with the central directory: " + record.filename)
            offset = contents + compressed
            require(offset <= archive.start_dir, "File data extends past the start of the central directory: " + record.filename)
            raw = memoryview(data)[contents:offset]
            if method == ZIP_STORED:
                require(compressed == plain, "Stored entry has different compressed and uncompressed sizes: " + record.filename)
                value = bytes(raw)
            else:
                decoder = zlib.decompressobj(-15)
                value = decoder.decompress(raw, plain + 1)
                require(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail,
                        "Invalid deflate stream length or termination: " + record.filename)
            require(len(value) == plain and zlib.crc32(value) == crc, "Content length or CRC does not match: " + record.filename)
            files[record.filename] = value
        require(offset == archive.start_dir, "Gap between the final entry and the central directory")
        return files


# JSON and shared manifest rules


def read_json(data, where):
    require(not data.startswith(b"\xef\xbb\xbf"), where + " must not contain a BOM")

    def unique(pairs):
        value = dict(pairs)
        require(len(value) == len(pairs), where + " contains duplicate keys")
        return value

    def walk(value):
        if isinstance(value, dict):
            for key, item in value.items():
                walk(key)
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)
        else:
            require(value is not None, where + " must not contain null")
            if isinstance(value, str):
                require(not any(0xD800 <= ord(character) <= 0xDFFF for character in value),
                        where + " contains an unpaired UTF-16 surrogate")
            require(not is_int(value) or abs(value) <= (1 << 53) - 1, where + " contains an integer outside the exact range ±(2^53 - 1)")
            require(type(value) is not float or math.isfinite(value), where + " contains a non-finite value")

    try:
        value = json.loads(data.decode("utf-8"), object_pairs_hook=unique,
                           parse_constant=lambda token: (_ for _ in ()).throw(Invalid(where + " contains a non-finite value")))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise Invalid(where + " is not valid UTF-8 JSON: " + str(error)) from None
    walk(value)
    return value


def object_fields(value, required, optional, where):
    require(isinstance(value, dict), where + " must be an object")
    missing = required - value.keys()
    extra = value.keys() - required - optional
    require(not missing, where + " is missing fields: " + ", ".join(sorted(missing)))
    require(not extra, where + " has unrecognized fields: " + ", ".join(sorted(extra)))


def declared_file(value):
    return (isinstance(value, dict) and set(value) == {"bytes", "sha256"} and is_int(value["bytes"])
            and value["bytes"] >= 0 and isinstance(value["sha256"], str) and SHA256.fullmatch(value["sha256"]))


def check_file_table(declared, actual, where):
    require(isinstance(declared, dict) and all(declared_file(value) for value in declared.values()),
            where + " files must map paths to bytes and sha256")
    missing = actual.keys() - declared.keys()
    extra = declared.keys() - actual.keys()
    require(not missing, where + " files is missing entries: " + ", ".join(sorted(missing)[:5]))
    require(not extra, where + " files lists entries absent from the package: " + ", ".join(sorted(extra)[:5]))
    for path, data in actual.items():
        require((declared[path]["bytes"], declared[path]["sha256"]) == (len(data), sha(data)),
                "File size or digest does not match: " + path)


JPEG_FRAMES = {0xc0, 0xc1, 0xc2, 0xc3, 0xc5, 0xc6, 0xc7, 0xc9, 0xca, 0xcb, 0xcd, 0xce, 0xcf}


def jpeg_segments(data):
    """Parse JPEG segments at marker boundaries, skipping FF00 escapes and RST0…RST7 in scans."""
    for marker, body, _, _ in jpeg_segment_ranges(data):
        yield marker, body


def jpeg_segment_ranges(data, *, original=False):
    """Return segment offsets too, so material packaging can preserve the compressed pixels."""
    require(data.startswith(b"\xff\xd8"), "Not a valid JPEG file")
    pos = 2
    in_scan = False
    saw_frame = saw_scan = False
    while pos < len(data):
        if in_scan:
            pos = data.find(b"\xff", pos)
            if pos == -1:
                break
        require(data[pos] == 0xff, "Invalid data between JPEG segments")
        start = pos
        while pos < len(data) and data[pos] == 0xff:
            pos += 1
        require(pos < len(data), "Truncated JPEG marker")
        marker = data[pos]
        pos += 1
        if marker == 0x00 or 0xd0 <= marker <= 0xd7:
            require(in_scan, "JPEG escape or restart marker outside scan data")
            continue
        in_scan = False
        if marker == 0xd9:
            require(saw_scan, "JPEG has no image scan")
            if original:
                # A gain map can follow the main JPEG. Inspect every image before the motion tail.
                if data.startswith(b"\xff\xd8", pos):
                    pos += 2
                    saw_frame = saw_scan = False
                    continue
                yield marker, b"", start, pos
            else:
                require(pos == len(data), "Unexpected data after the JPEG end marker")
            return
        if marker == 0x01:  # Standalone TEM marker
            continue
        require(marker >= 0xc0 and marker != 0xd8, "Invalid JPEG segment marker")
        require(pos + 2 <= len(data), "Truncated JPEG segment header")
        length = struct.unpack_from(">H", data, pos)[0]
        require(length >= 2 and pos + length <= len(data), "Invalid JPEG segment length or truncated file")
        body = data[pos + 2:pos + length]
        pos += length
        if marker in JPEG_FRAMES:
            require(len(body) >= 6 and body[5] > 0 and len(body) == 6 + 3 * body[5], "Invalid JPEG frame header")
            saw_frame = True
        elif marker == 0xda:
            require(saw_frame and len(body) >= 4 and 1 <= body[0] <= 4 and len(body) == 4 + 2 * body[0],
                    "Invalid JPEG scan header")
            in_scan = saw_scan = True
        yield marker, body, start, pos
    raise Invalid("Missing JPEG end marker")


def frame_size(body):
    height, width = struct.unpack_from(">HH", body, 1)
    return width, height


def jpeg_size(data):
    try:
        return next((frame_size(body) for marker, body in jpeg_segments(data) if marker in JPEG_FRAMES), None)
    except Invalid:
        return None


def check_photoshop_resources(body):
    """Read even-padded Photoshop resources. A malformed resource cannot be treated as empty IPTC."""
    header = b"Photoshop 3.0\x00"
    require(body.startswith(header), "Unrecognized APP13 metadata segment")
    pos = len(header)
    while pos < len(body):
        require(pos + 7 <= len(body) and body[pos:pos + 4] == b"8BIM", "Invalid APP13 resource header")
        resource_id = struct.unpack_from(">H", body, pos + 4)[0]
        name_size = 1 + body[pos + 6]
        size_offset = pos + 6 + name_size + name_size % 2
        require(size_offset + 4 <= len(body), "Truncated APP13 resource name")
        size = struct.unpack_from(">I", body, size_offset)[0]
        pos = size_offset + 4 + size + size % 2
        require(pos <= len(body), "Truncated APP13 resource payload")
        if size:
            require(resource_id not in (0x0409, 0x040c), "Remove the Photoshop thumbnail. A public cover must contain one image")
            require(resource_id != 0x0404, "Contains nonempty APP13 (IPTC) metadata")
            require(resource_id not in (0x0422, 0x0423, 0x0424), "APP13 resource contains EXIF or XMP metadata")


def check_jpeg_metadata(marker, body, *, repository):
    if marker == 0xe0:
        if body.startswith(b"JFIF\x00"):
            require(len(body) >= 14, "Truncated JFIF header")
            require(body[12:14] == b"\x00\x00", "Remove the JFIF thumbnail. A public cover must contain one image")
            require(len(body) == 14, "Undeclared data after the JFIF header")
        elif body.startswith(b"JFXX\x00"):
            raise Invalid("Remove the JFXX thumbnail. A public cover must contain one image")
        elif repository:
            raise Invalid("Unrecognized APP0 metadata segment")
    elif marker == 0xe1:
        if body.startswith(b"Exif\x00\x00"):
            raise Invalid("Contains EXIF metadata")
        if body.startswith(b"http://ns.adobe.com/xap/"):
            raise Invalid("Contains XMP metadata")
        raise Invalid("Unrecognized APP1 metadata segment")
    elif marker == 0xed:
        check_photoshop_resources(body)
    elif marker == 0xfe:
        require(not body.strip(b"\x00 \t\r\n"), "Contains a nonempty COM segment")
    elif marker == 0xe2:
        require(not body.startswith(b"MPF\x00"), "Remove the MPF segment. A public cover must contain one image")
        if repository:
            require(body.startswith(b"ICC_PROFILE\x00"), "Unrecognized APP2 segment")
    elif marker == 0xeb:
        raise Invalid("Remove the APP11 segment, which may contain thumbnails, before release")
    elif marker == 0xee:
        require(len(body) == 12 and body.startswith(b"Adobe\x00"), "Unrecognized APP14 metadata segment")
    elif 0xe0 <= marker <= 0xef:
        raise Invalid(f"Contains an APP{marker - 0xe0} metadata segment")


def inspect_jpeg_cover(data, *, repository):
    """Read the full JPEG and check cover metadata. Public repositories also restrict unknown APP segments."""
    size, issues = None, []
    try:
        for marker, body in jpeg_segments(data):
            if marker in JPEG_FRAMES and size is None:
                size = frame_size(body)
            try:
                check_jpeg_metadata(marker, body, repository=repository)
            except Invalid as error:
                issues.append(str(error))
    except Invalid as error:
        issues.append(str(error))
    return size, issues


PLACEHOLDER_COVER_RE = re.compile(r"Auto-generated\s+\d+x\d+\s+placeholder\s+cover", re.IGNORECASE)
# Original JPEG bytes from pack_g4.make_placeholder_jpeg at node and recipe cover sizes.
PLACEHOLDER_COVER_HASHES = {
    "b9f25ff65c900f84cab29f96d065a4eacceffb1b81b9e5a9789532b18e0f41ae",
    "4b6c78ae0eda3297b83646c57cfca1719e0abe11aaef7c096cfb6409b3d3d3ff",
}
WGSL_INT_LITERAL_RE = re.compile(r"^(?:0[xX][0-9a-fA-F]+|[1-9][0-9]*)[ui]?$")
WGSL_DECL_NAME_RE = re.compile(
    r"\b(?:fn|struct|alias|const)\s+([A-Za-z_][A-Za-z0-9_]*)\b"
    r"|\bvar(?:\s*<[^>]+>)?\s+([A-Za-z_][A-Za-z0-9_]*)\b"
)
WGSL_OUT_TEX_RE = re.compile(
    r"(?:@group\s*\(\s*0\s*\)\s*@binding\s*\(\s*2\s*\)|@binding\s*\(\s*2\s*\)\s*@group\s*\(\s*0\s*\))"
    r"\s*var\s+[A-Za-z_][A-Za-z0-9_]*\s*:\s*texture_storage_2d\s*<\s*([a-z0-9_]+)\s*,\s*write\s*>"
)


def check_wgsl_extensions(clean, where):
    """Check before constant folding. A user-defined function can shadow a built-in."""
    require(not re.search(r"\boverride\s+", clean),
            f"{where} G4 Level 2 does not allow WGSL override constants")
    directive = re.search(r"\b(enable|requires)\s+", clean)
    if directive:
        raise Invalid(f"{where} G4 Level 2 does not allow WGSL {directive[1]} directives")
    for name in ("dot4I8Packed", "dot4U8Packed"):
        if name in clean and re.search(rf"\b{name}\s*\(", clean):
            require(re.search(rf"\bfn\s+{name}\s*\(", clean),
                    f"{where} G4 Level 2 does not allow the WGSL extension function {name}")


def check_wgsl_entry(entry, where):
    require(isinstance(entry, str) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", entry)
            and not entry.startswith(("G4", "g4_")), where + " entry is invalid or starts with G4 or g4_")


def check_wgsl_source(source_bytes, entry, expected_format, dispatch_modes, where):
    """Check WGSL structure and return the declared workgroup size without invoking a compiler."""
    check_wgsl_entry(entry, where)
    try:
        text = source_bytes.decode("utf-8")
    except UnicodeDecodeError:
        require(False, where + " is not valid UTF-8 text")
    clean = canonical_wgsl(text).decode("utf-8")
    check_wgsl_extensions(clean, where)
    function = re.search(rf"\bfn\s+{re.escape(entry)}\s*\(", clean)
    require(function is not None, f"{where} has no manifest entry point fn {entry}(...)")
    # Entry attributes follow the end of the previous top-level declaration. A module can have several entry points.
    start = max(clean.rfind("}", 0, function.start()), clean.rfind(";", 0, function.start())) + 1
    attributes = clean[start:function.start()]
    require(bool(re.search(r"@\s*compute\b", attributes)), f"{where} entry point {entry} is not a compute function")
    workgroup = re.search(r"@\s*workgroup_size\s*\(([^)]*)\)", attributes)
    require(workgroup is not None, f"{where} entry point {entry} is missing @workgroup_size(...)")
    raw_args = workgroup[1]
    parts = [part.strip() for part in raw_args.split(",")]
    if parts and parts[-1] == "":
        parts.pop()
    require(1 <= len(parts) <= 3, f"{where} @workgroup_size({raw_args}) requires one to three arguments")
    dims = []
    for part in parts:
        require(bool(WGSL_INT_LITERAL_RE.fullmatch(part)),
                f"{where} @workgroup_size({raw_args}) requires positive integer literals without overrides or identifiers")
        dims.append(int(part.rstrip("ui"), 0))
    x, y, z = (dims + [1, 1])[:3]
    require(min(x, y, z) >= 1 and z <= 64 and x * y * z <= 256,
            f"{where} @workgroup_size({raw_args}) exceeds the size limit")
    if "pixel" in dispatch_modes:
        require(z == 1, f"{where} pixel dispatch requires @workgroup_size z = 1")
    if "row" in dispatch_modes:
        require(y == 1 and z == 1, f"{where} row dispatch requires @workgroup_size(N, 1, 1)")
    for match in WGSL_DECL_NAME_RE.finditer(clean):
        ident = match.group(1) or match.group(2)
        require(not ident.startswith(("G4", "g4_")),
                f"{where} declares {ident}, which starts with a reserved prefix (G4, g4_, or G4_)")
    if expected_format is not None:
        out_matches = WGSL_OUT_TEX_RE.findall(clean)
        if out_matches:
            for fmt in out_matches:
                require(fmt == expected_format,
                        f"{where} @group(0) @binding(2) declares {fmt}, but the manifest step requires {expected_format}")
    return x, y, z


def check_cover(files, where, dimensions, warnings):
    require(COVER in files, where + " is missing the cover at media/cover.jpg")
    data = files[COVER]
    width, height = dimensions
    require(len(data) <= 512 << 10 and jpeg_size(data) == dimensions,
            f"{where} cover must be a {width}×{height} JPEG, at most 512 KiB")
    notice = files.get("licenses/cover.txt", b"").decode("utf-8", "replace")
    if sha(data) in PLACEHOLDER_COVER_HASHES or PLACEHOLDER_COVER_RE.search(notice):
        replacement = "actual output or a thematic illustration" if width == 640 else "a representative rendered cover"
        warnings.append(f"{where} uses an autogenerated trial cover. Replace it with {replacement} before release")


def check_author(value, where):
    object_fields(value, {"name"}, {"url"}, where + ".author")
    require(isinstance(value["name"], str) and value["name"].strip(), where + ".author.name must not be empty")
    require("url" not in value or isinstance(value["url"], str) and value["url"].startswith(("https://", "http://")),
            where + ".author.url must be a URL")


def check_derived(value, kind, where, own_id):
    """Validate newest-first derivation entries, each with id, version, and digest. See g4.en.md."""
    require(isinstance(value, list) and 1 <= len(value) <= DERIVED_LIMIT,
            f"{where}.derivedFrom must be an array with 1 to {DERIVED_LIMIT} entries")
    seen = set()
    for index, item in enumerate(value):
        place = f"{where}.derivedFrom[{index}]"
        object_fields(item, {"id", "version", "digest"}, set(), place)
        require(isinstance(item["digest"], str) and SHA256.fullmatch(item["digest"]), place + ".digest must be a package identity digest")
        check_identity(kind, item["id"], item["version"], place)
        require(item["id"] != own_id, place + " must not reference its own ID")
        require(item["id"] not in seen, place + " repeats an ID in the derivation chain")
        seen.add(item["id"])


def check_level(manifest, where):
    """Reject unknown levels before interpreting their fields or defaults."""
    level = manifest.get("g4Level") if isinstance(manifest, dict) else None
    if isinstance(manifest, dict) and "abi" in manifest:
        raise Invalid(f"{where}.abi is not allowed. Declare the minimum level in {where}.g4Level.")
    require(is_int(level) and level >= 2, f"{where}.g4Level must be an integer starting at 2")
    require(level <= SUPPORTED_LEVEL, f"{where}.g4Level {level} requires newer tools and app")


def check_identity(kind, identifier, version, where):
    pattern = NODE_ID if kind == "node" else RESOURCE_ID
    require(isinstance(identifier, str) and pattern.fullmatch(identifier), where + " has an invalid id format")
    if kind == "node":
        require(isinstance(version, str) and NODE_VERSION.fullmatch(version), where + " version must be major.minor.patch")
    else:
        require(is_int(version) and version >= 1, where + " revision must be a positive integer")


# Unicode White_Space, matching Swift Unicode.Scalar.Properties.isWhitespace.
HINT_WHITESPACE = "\t\n\v\f\r \u0085\u00a0\u1680" + "".join(map(chr, range(0x2000, 0x200b))) + "\u2028\u2029\u202f\u205f\u3000"


def valid_first_use_hint(text):
    return (isinstance(text, str) and not any(char in "\n\r\v\f\u0085\u2028\u2029" for char in text)
            and 1 <= len(text.strip(HINT_WHITESPACE)) <= 80)


def check_shortcut_title(text, where):
    title = text.strip(HINT_WHITESPACE) if isinstance(text, str) else ""
    require(title and not any(unicodedata.category(char) == "Cc" for char in title),
            where + " must be nonempty and contain no control characters")
    require(len(title) <= 100, where + " must have at most 100 Unicode scalars")


def check_localizations(manifest, files, keys, where, *, official=False, first_use_hint=None, shortcut_title_keys=()):
    layouts = manifest["localizations"]
    language = manifest["defaultLanguage"]
    require(isinstance(layouts, dict) and layouts and all(
        isinstance(tag, str) and LANGUAGE.fullmatch(tag) for tag in layouts), where + " has invalid localizations")
    tags = {tag.lower() for tag in layouts}
    require(len(tags) == len(layouts), where + " localizations contains duplicate language tags (case-insensitive)")
    require(isinstance(language, str) and language in layouts, where + " localizations is missing the default language")
    if official:
        require(language == "en" and "zh-hans" in tags, where + " official localizations must default to en and include zh-Hans")
    for tag, path in layouts.items():
        require(isinstance(path, str) and path in files and path.startswith("localizations/") and path.endswith(".json"),
                where + " is missing a localization file: " + str(path))
        strings = read_json(files[path], path)
        require(all(isinstance(text, str) for text in strings.values()), path + " must be a flat object mapping keys to strings")
        if first_use_hint is not None and first_use_hint in strings:
            require(valid_first_use_hint(strings[first_use_hint]), path + " first-use viewfinder hint must be one line of 1 to 80 Unicode scalar values")
        if tag == language:
            missing = {key for key in keys if key not in strings}
            require(not missing, where + " is missing default-language keys: " + ", ".join(sorted(missing)[:5]))
        for key in shortcut_title_keys:
            if key not in strings:
                continue
            check_shortcut_title(strings[key], path + f" shortcut title {key}")
        if official and tag.lower() in {"en", "zh-hans"}:
            missing = {key for key in keys if not strings.get(key, "").strip()}
            require(not missing, where + f" official {tag} localization has missing or blank strings: " + ", ".join(sorted(missing)[:5]))


# Nodes


SYSTEM_FONT_WEIGHTS = {"regular", "medium", "semibold", "bold"}


def is_system_font(value):
    """The app's system font reference {"system": weight}, available from G4 Level 2 for font materials."""
    return isinstance(value, dict) and "system" in value


def is_audio_none(value):
    return value == "none"


def is_audio_file_reference(value):
    if isinstance(value, dict) and isinstance(value.get("path"), str):
        path = value["path"].lower()
        return any(path.endswith(ext) for ext in AUDIO_EXTENSIONS)
    return False


def _wav_inspect(data, where):
    require(len(data) >= 44 and data[:4] == b"RIFF" and data[8:12] == b"WAVE",
            where + " must be a valid RIFF WAVE file")
    pos = 12
    fmt = None
    data_size = None
    while pos + 8 <= len(data):
        chunk_id = data[pos:pos + 4]
        chunk_size = struct.unpack_from("<I", data, pos + 4)[0]
        body_start = pos + 8
        body_end = body_start + chunk_size
        require(body_end <= len(data), where + " has a truncated WAVE chunk")
        if chunk_id == b"fmt ":
            require(chunk_size >= 16, where + " WAVE fmt chunk is too short")
            audio_format, channels, sample_rate, _byte_rate, block_align, bits_per_sample = struct.unpack_from(
                "<HHIIHH", data, body_start
            )
            if audio_format == 0xFFFE:
                require(chunk_size >= 40, where + " WAVE_FORMAT_EXTENSIBLE fmt chunk is too short")
                subformat = data[body_start + 24:body_start + 40]
                if subformat == b"\x01\x00\x00\x00\x00\x00\x10\x00\x80\x00\x00\xaa\x00\x38\x9b\x71":
                    audio_format = 1
                elif subformat == b"\x03\x00\x00\x00\x00\x00\x10\x00\x80\x00\x00\xaa\x00\x38\x9b\x71":
                    audio_format = 3
            fmt = (audio_format, channels, sample_rate, block_align, bits_per_sample)
        elif chunk_id == b"data":
            data_size = chunk_size
        pos = body_end + (chunk_size & 1)
    require(fmt is not None and data_size is not None, where + " WAVE file is missing fmt or data chunk")
    audio_format, channels, sample_rate, block_align, bits_per_sample = fmt
    pcm_ok = (audio_format == 1 and bits_per_sample in (16, 24)) or (audio_format == 3 and bits_per_sample == 32)
    require(pcm_ok, where + " WAV must be 16/24-bit signed integer PCM or 32-bit IEEE float PCM")
    require(1 <= channels <= 2, where + " audio must have 1 or 2 channels")
    require(AUDIO_MIN_RATE <= sample_rate <= AUDIO_MAX_RATE, where + " audio sample rate must be 8,000–96,000 Hz")
    expected_align = channels * (bits_per_sample // 8)
    require(block_align == expected_align and block_align > 0, where + " WAVE block alignment is invalid")
    frames = data_size // block_align
    require(frames > 0, where + " WAV contains no audio frames")
    return frames / sample_rate


def _mp4_boxes(data, start, end):
    pos = start
    while pos + 8 <= end:
        size, box_type = struct.unpack_from(">I4s", data, pos)
        header = 8
        if size == 1:
            if pos + 16 > end:
                break
            size = struct.unpack_from(">Q", data, pos + 8)[0]
            header = 16
        elif size == 0:
            size = end - pos
        if size < header or pos + size > end:
            break
        yield box_type, pos + header, pos + size
        pos += size


def _parse_esds_asc(data, start, end):
    # FullBox header (4 bytes), then ES_Descriptor (tag 0x03) -> DecoderConfigDescriptor (0x04) -> DecoderSpecificInfo (0x05).
    pos = start + 4

    def read_len(offset):
        length = 0
        for _ in range(4):
            if offset >= end:
                return None, offset
            b = data[offset]
            offset += 1
            length = (length << 7) | (b & 0x7F)
            if not (b & 0x80):
                return length, offset
        return length, offset

    while pos < end:
        tag = data[pos]
        pos += 1
        length, pos = read_len(pos)
        if length is None or pos + length > end:
            return None
        if tag == 0x03:
            if pos + 3 > end:
                return None
            flags = data[pos + 2]
            pos += 3
            if flags & 0x80:
                pos += 2
            if flags & 0x40:
                if pos >= end:
                    return None
                pos += 1 + data[pos]
            if flags & 0x20:
                pos += 2
        elif tag == 0x04:
            if pos + 13 > end:
                return None
            obj_type = data[pos]
            if obj_type != 0x40:  # MPEG-4 Audio
                return None
            pos += 13
        elif tag == 0x05:
            return data[pos:pos + length]
        else:
            pos += length
    return None


def _m4a_inspect(data, where):
    require(len(data) >= 16, where + " is not a valid M4A file")
    boxes = list(_mp4_boxes(data, 0, len(data)))
    require(any(t == b"ftyp" for t, _, _ in boxes), where + " M4A is missing ftyp box")
    require(any(t == b"mdat" for t, _, _ in boxes), where + " M4A is missing mdat box")
    moov = next(((s, e) for t, s, e in boxes if t == b"moov"), None)
    require(moov is not None, where + " M4A is missing moov box")
    moov_children = list(_mp4_boxes(data, moov[0], moov[1]))
    mvhd_timescale = None
    for box_type, s, e in moov_children:
        if box_type == b"mvhd" and e - s >= 20:
            version = data[s]
            if version == 1 and e - s >= 24:
                mvhd_timescale = struct.unpack_from(">I", data, s + 20)[0]
            elif version == 0:
                mvhd_timescale = struct.unpack_from(">I", data, s + 12)[0]
    audio_tracks = []
    for box_type, s, e in moov_children:
        if box_type == b"trak":
            mdia = next(((ms, me) for mt, ms, me in _mp4_boxes(data, s, e) if mt == b"mdia"), None)
            if mdia is None:
                continue
            hdlr_type = None
            mdhd_timescale = None
            mdhd_duration = None
            stbl = None
            for mt, ms, me in _mp4_boxes(data, mdia[0], mdia[1]):
                if mt == b"hdlr" and me - ms >= 12:
                    hdlr_type = data[ms + 8:ms + 12]
                elif mt == b"mdhd" and me - ms >= 24:
                    version = data[ms]
                    if version == 1 and me - ms >= 32:
                        mdhd_timescale = struct.unpack_from(">I", data, ms + 20)[0]
                        mdhd_duration = struct.unpack_from(">Q", data, ms + 24)[0]
                    elif version == 0:
                        mdhd_timescale = struct.unpack_from(">I", data, ms + 12)[0]
                        mdhd_duration = struct.unpack_from(">I", data, ms + 16)[0]
                elif mt == b"minf":
                    stbl = next(((bs, be) for bt, bs, be in _mp4_boxes(data, ms, me) if bt == b"stbl"), None)
            if hdlr_type != b"soun":
                continue
            edts = next(((es, ee) for et, es, ee in _mp4_boxes(data, s, e) if et == b"edts"), None)
            elst_duration = None
            if edts is not None and mvhd_timescale:
                elst = next(((ls, le) for lt, ls, le in _mp4_boxes(data, edts[0], edts[1]) if lt == b"elst"), None)
                if elst is not None and elst[1] - elst[0] >= 8:
                    ver = data[elst[0]]
                    count = struct.unpack_from(">I", data, elst[0] + 4)[0]
                    ep = elst[0] + 8
                    total_edit = 0
                    for _ in range(count):
                        if ver == 1 and ep + 20 <= elst[1]:
                            seg_dur, media_time = struct.unpack_from(">Qq", data, ep)
                            ep += 20
                        elif ver == 0 and ep + 12 <= elst[1]:
                            seg_dur, media_time = struct.unpack_from(">Ii", data, ep)
                            ep += 12
                        else:
                            break
                        if media_time >= 0 and seg_dur > 0:
                            total_edit += seg_dur
                    if total_edit > 0:
                        elst_duration = total_edit / mvhd_timescale
            audio_tracks.append((stbl, mdhd_timescale, mdhd_duration, elst_duration))
    require(len(audio_tracks) == 1, where + " M4A must contain exactly one audio track")
    stbl, mdhd_timescale, mdhd_duration, elst_duration = audio_tracks[0]
    require(stbl is not None, where + " M4A audio track is missing stbl box")
    stsd = next(((s, e) for t, s, e in _mp4_boxes(data, stbl[0], stbl[1]) if t == b"stsd"), None)
    stts = next(((s, e) for t, s, e in _mp4_boxes(data, stbl[0], stbl[1]) if t == b"stts"), None)
    require(stsd is not None and stsd[1] - stsd[0] >= 16, where + " M4A is missing valid stsd box")
    entries = list(_mp4_boxes(data, stsd[0] + 8, stsd[1]))
    require(len(entries) == 1 and entries[0][0] == b"mp4a", where + " M4A must use AAC-LC (mp4a) encoding only")
    entry_s, entry_e = entries[0][1], entries[0][2]
    require(entry_e - entry_s >= 28, where + " M4A mp4a sample entry is truncated")
    esds = next(((s, e) for t, s, e in _mp4_boxes(data, entry_s + 28, entry_e) if t == b"esds"), None)
    require(esds is not None, where + " M4A mp4a entry is missing esds box")
    asc = _parse_esds_asc(data, esds[0], esds[1])
    require(asc is not None and len(asc) >= 2, where + " M4A has invalid AAC AudioSpecificConfig")
    bits = (asc[0] << 8) | asc[1]
    aot = (bits >> 11) & 0x1F
    require(aot == 2, where + f" M4A must be AAC-LC (audioObjectType 2), found {aot}")
    freq_idx = (bits >> 7) & 0x0F
    if freq_idx == 15:
        require(len(asc) >= 5, where + " M4A explicit sample rate is truncated")
        val = int.from_bytes(asc[:5], "big")
        sample_rate = (val >> 7) & 0xFFFFFF
        channels = (val >> 3) & 0x0F
    else:
        require(freq_idx < len(MPEG4_SAMPLE_RATES), where + " M4A has an unsupported sample rate index")
        sample_rate = MPEG4_SAMPLE_RATES[freq_idx]
        channels = (bits >> 3) & 0x0F
    require(1 <= channels <= 2, where + " M4A audio must have 1 or 2 channels")
    require(AUDIO_MIN_RATE <= sample_rate <= AUDIO_MAX_RATE, where + " M4A sample rate must be 8,000–96,000 Hz")
    stts_samples = 0
    if stts is not None and stts[1] - stts[0] >= 8:
        count = struct.unpack_from(">I", data, stts[0] + 4)[0]
        sp = stts[0] + 8
        for _ in range(count):
            if sp + 8 > stts[1]:
                break
            sc, sd = struct.unpack_from(">II", data, sp)
            stts_samples += sc * sd
            sp += 8
    media_duration = None
    if mdhd_timescale and mdhd_duration:
        media_duration = mdhd_duration / mdhd_timescale
    elif stts_samples > 0:
        media_duration = stts_samples / sample_rate
    require(media_duration is not None and media_duration > 0, where + " M4A contains no audio frames")
    duration = min(elst_duration, media_duration) if elst_duration is not None else media_duration
    require(duration > 0, where + " M4A trimmed duration must be positive")
    decoder = shutil.which("ffmpeg")
    require(decoder is not None, where + " M4A audio verification requires FFmpeg on PATH")
    with tempfile.TemporaryDirectory(prefix="g4-audio-") as work:
        source = Path(work) / "audio.m4a"
        source.write_bytes(data)
        try:
            # MOV demuxing honors the edit list. Bound output above the maximum so an overlong input still fails.
            decoded = subprocess.run([
                decoder, "-nostdin", "-v", "error", "-xerror", "-protocol_whitelist", "file,pipe",
                "-f", "mov", "-i", str(source), "-map", "0:a:0", "-t", str(AUDIO_DECODE_SAFETY_SECONDS + 1),
                "-ac", str(channels), "-ar", str(sample_rate), "-c:a", "pcm_f32le", "-f", "f32le", "pipe:1",
            ], capture_output=True, check=True, timeout=30).stdout
        except (OSError, subprocess.SubprocessError) as error:
            raise Invalid(where + " M4A AAC-LC samples could not be decoded") from error
    frame_bytes = channels * 4
    require(len(decoded) % frame_bytes == 0, where + " M4A decoded to an incomplete audio frame")
    frames = len(decoded) // frame_bytes
    return frames / sample_rate


def inspect_audio_bytes(path, data, where):
    lower = path.lower()
    if lower.endswith(".wav"):
        duration = _wav_inspect(data, where)
    elif lower.endswith(".m4a"):
        duration = _m4a_inspect(data, where)
    else:
        raise Invalid(where + " audio extension must be .wav or .m4a")
    require(duration >= AUDIO_MIN_SECONDS - 1e-6,
            where + f" audio duration ({duration:.4f}s) must be at least {AUDIO_MIN_SECONDS:.3f}s")
    require(duration <= AUDIO_DECODE_SAFETY_SECONDS + 1e-6,
            where + f" audio duration ({duration:.3f}s) exceeds the {AUDIO_DECODE_SAFETY_SECONDS:.0f}s decode safety bound")
    return duration


def indexed_material(parameter):
    default = parameter.get("default")
    if parameter.get("type") == "material" and isinstance(default, dict) and "index" in default:
        return default
    return None


def material_list(parameter):
    """Return the list declaration of a material list parameter (G4 Level 2), or None."""
    if parameter.get("type") == "material" and "list" in parameter:
        return parameter["list"]
    return None


def is_audio_timeline(parameter):
    """An audio material list with mode timeline: every item is a track mixed at its own position."""
    return (material_list(parameter) is not None and parameter.get("kind") == "audio"
            and isinstance(parameter["list"], dict) and parameter["list"].get("mode") == "timeline")


def check_timeline_fields(item, where):
    """in/out are seconds within the audio file, at is the deliverable time, volume is 0…100, loop is boolean."""
    start = item.get("in", 0)
    require(is_number(start) and 0 <= start <= TIMELINE_SECONDS_MAX, where + ".in must be a number of seconds ≥ 0")
    if "out" in item:
        require(is_number(item["out"]) and start < item["out"] <= TIMELINE_SECONDS_MAX,
                where + ".out must be a number of seconds greater than in")
    if "at" in item:
        require(is_number(item["at"]) and 0 <= item["at"] <= TIMELINE_SECONDS_MAX, where + ".at must be a number of seconds ≥ 0")
    if "volume" in item:
        require(is_int(item["volume"]) and 0 <= item["volume"] <= 100, where + ".volume must be an integer in 0…100")
    if "loop" in item:
        require(type(item["loop"]) is bool, where + ".loop must be a boolean")


def is_user_photo(parameter):
    return parameter.get("type") == "material" and parameter.get("kind") == "image" and "control" in parameter


def is_material_list_value(value):
    return isinstance(value, dict) and "items" in value and "index" not in value


def check_material_list_selection(selected, count, nullable, where):
    """selected is a zero-based index into items; omitting it (None here) means no selection, for audio and user photos only."""
    if selected is None:
        require(nullable, where + ".selected may be omitted only for audio and user photo lists")
    else:
        require(is_int(selected) and 0 <= selected < count,
                where + f".selected must be a zero-based index into items (0…{count - 1})")


def effective_control_type(parameter):
    """Resolve a validated control without changing the declaration carried by the package."""
    control = parameter.get("control")
    if control is None:
        return None
    kind = control["type"]
    return kind if kind in KNOWN_CONTROLS else CONTROLS[parameter["type"]]


def check_material_list_default(parameter, where):
    """Validate a node material list default. Return the node material paths and item title keys."""
    spec = parameter["list"]
    object_fields(spec, {"max"}, {"mode"}, where + ".list")
    require("mode" not in spec or is_audio_timeline(parameter), where + ".list.mode requires an audio timeline")
    limit = spec["max"]
    require(is_int(limit) and MATERIAL_LIST_MIN <= limit <= MATERIAL_LIST_MAX,
            where + f".list.max must be an integer from {MATERIAL_LIST_MIN} to {MATERIAL_LIST_MAX}")
    timeline = is_audio_timeline(parameter)
    require(effective_control_type(parameter) == "file",
            where + " material list requires a file control")
    if timeline:
        require(limit <= AUDIO_TIMELINE_MAX and "selected" not in parameter["default"],
                where + f" audio timeline requires list.max of {MATERIAL_LIST_MIN} to {AUDIO_TIMELINE_MAX} and no selected")
    require(indexed_material(parameter) is None, where + " material list cannot also be an indexed material")
    default = parameter["default"]
    require(isinstance(default, dict), where + '.default of a material list must be {"items": [...], "selected": <index>}')
    object_fields(default, {"items"}, {"selected"}, where + ".default")
    items = default["items"]
    require(isinstance(items, list) and len(items) <= limit, where + ".default.items must be an array of at most list.max entries")
    photo = is_user_photo(parameter)
    paths, titles, seen = set(), set(), set()
    for i, item in enumerate(items):
        place = f"{where}.default.items[{i}]"
        require(isinstance(item, dict), place + ' must be an object with a reference and title; "none" and "unselected" are not list entries')
        require(isinstance(item.get("title"), str) and item["title"], place + ".title must be a localization key")
        titles.add(item["title"])
        reference = {key: field for key, field in item.items() if key != "title"}
        if is_system_font(reference):
            check_material_value(parameter, reference, place)
            identity = ("system", reference["system"])
        else:
            object_fields(reference, {"path"}, {"layout"}, place)
            path = check_material_value(parameter, reference if "layout" in reference else reference["path"], place)
            require(path.startswith("materials/"), place + " must reference a file under the node's materials/")
            paths.add(path)
            identity = ("path", path)
        require(timeline or identity not in seen, place + " repeats another entry in the list")
        seen.add(identity)
    nullable = parameter["kind"] == "audio" or photo
    require(nullable or items, where + ".default.items must not be empty except for audio and user photo lists")
    check_material_list_selection(default.get("selected"), len(items), nullable, where + ".default")
    return paths, titles


def check_material_list_name(item, where):
    if "name" not in item:
        return
    name = item["name"]
    require(isinstance(name, str), where + ".name must be a string")
    trimmed = name.strip(HINT_WHITESPACE)
    require(1 <= len(trimmed) <= MATERIAL_LIST_NAME_MAX
            and not any(unicodedata.category(char) == "Cc" for char in name),
            where + f".name must have 1 to {MATERIAL_LIST_NAME_MAX} Unicode scalars after trimming and no control characters")


def check_material_list_value(parameter, value, where, materials):
    """Validate a recipe value for a material list. Return the list entry references without names.

        parameter is None when the built-in declaration is unavailable."""
    require(isinstance(value, dict), where + ' material list value must be {"items": [...], "selected": <index>}')
    object_fields(value, {"items"}, {"selected"}, where)
    items = value["items"]
    limit = material_list(parameter)["max"] if parameter is not None else MATERIAL_LIST_MAX
    require(isinstance(items, list) and len(items) <= limit,
            where + f".items must be an array of at most {limit} entries")
    references, seen = [], set()
    timeline = parameter is not None and is_audio_timeline(parameter)
    for i, item in enumerate(items):
        place = f"{where}.items[{i}]"
        require(isinstance(item, dict), place + ' must be a reference object; "none" and "unselected" are not list entries')
        check_material_list_name(item, place)
        timed = item.keys() & AUDIO_TIMELINE_FIELDS
        require(not timed or parameter is None or timeline, place + " timeline fields require list.mode timeline")
        if timed or timeline:
            check_timeline_fields(item, place)
        reference = {key: field for key, field in item.items() if key != "name" and key not in AUDIO_TIMELINE_FIELDS}
        if is_system_font(reference):
            if parameter is not None:
                check_material_value(parameter, reference, place, materials)
            else:
                object_fields(reference, {"system"}, set(), place)
                require(isinstance(reference["system"], str) and reference["system"] in SYSTEM_FONT_WEIGHTS,
                        place + " system font weight must be regular, medium, semibold, or bold")
            identity = ("system", reference["system"])
        else:
            object_fields(reference, {"package", "path"}, {"layout"}, place)
            if parameter is not None:
                check_material_value(parameter, reference, place, materials)
            else:
                require(reference["package"] in ("recipe", "node") and isinstance(reference["path"], str),
                        place + ".package must be recipe or node with a path")
                materials(reference["package"], reference["path"], place)
            identity = (reference["package"], reference["path"])
        # All timing fields are optional. Without a declaration, an unselected audio list may be a timeline.
        possible_timeline = parameter is None and "selected" not in value and is_audio_file_reference(reference)
        require(timeline or possible_timeline or identity not in seen, place + " repeats another entry in the list")
        seen.add(identity)
        references.append(reference)
    if parameter is not None:
        nullable = parameter["kind"] == "audio" or is_user_photo(parameter)
        if "node" in parameter.get("sources", []):
            required = material_list_recipe_default(parameter["default"])["items"]
            require(all(item in references for item in required), where + " must retain declared built-in candidates")
        require(nullable or items, where + ".items must not be empty except for audio and user photo lists")
        if timeline:
            require("selected" not in value, where + " audio timeline values omit selected")
        else:
            check_material_list_selection(value.get("selected"), len(items), nullable, where)
    else:
        require("selected" not in value or (is_int(value["selected"]) and 0 <= value["selected"] < len(items)),
                where + ".selected must be a zero-based index into items")
    return references


def material_list_recipe_default(default):
    """Convert a node material list default to the equivalent recipe value referencing the node package."""
    items = []
    for item in default["items"]:
        reference = {key: field for key, field in item.items() if key != "title"}
        items.append(reference if is_system_font(reference) else {"package": "node", **reference})
    return {"items": items} | ({"selected": default["selected"]} if "selected" in default else {})


def check_parameter_value(parameter, value, where, materials=None):
    """Check parameter values. The materials resolver is None for node defaults."""
    kind = parameter["type"]
    if kind in ("number", "integer"):
        require(is_number(value) and (kind == "number" or is_int(value))
                and parameter["min"] <= value <= parameter["max"], where + " is out of range or has the wrong type")
    elif kind == "boolean":
        require(type(value) is bool, where + " must be a boolean")
    elif kind == "choice":
        require(isinstance(value, str) and value in {option["value"] for option in parameter["options"]},
                where + " is not a valid option")
    elif kind == "color":
        require(isinstance(value, list) and len(value) == 4 and all(map(is_number, value)), where + " must be [r, g, b, a]")
    elif kind == "point":
        require(isinstance(value, list) and len(value) == 2 and all(map(is_number, value)), where + " must be [x, y]")
        control = parameter.get("control")
        if isinstance(control, dict):
            layout = control.get("layout")
            if control.get("type") == "crop":
                require(all(0 <= coordinate <= 1 for coordinate in value), where + " crop center coordinates must be in 0…1")
            if control.get("type") == "mask":
                require(all(0 <= coordinate <= 1 for coordinate in value), where + " gradient mask anchor coordinates must be in 0…1")
    elif kind == "curve":
        require(isinstance(value, list) and 2 <= len(value) <= CURVE_POINTS and all(
            isinstance(point, list) and len(point) == 2 and all(is_number(c) and 0 <= c <= 1 for c in point)
            for point in value), where + f" must have 2 to {CURVE_POINTS} points [x, y] in 0…1")
        xs = [point[0] for point in value]
        require(xs[0] == 0 and xs[-1] == 1 and all(b - a >= CURVE_GAP - 1e-9 for a, b in zip(xs, xs[1:])),
                where + f" x values must increase from 0 to 1 with gaps of at least {CURVE_GAP}")
    elif kind == "text":
        require(isinstance(value, str) and len(value) <= parameter["maxLength"]
                and not CONTROL_CHARACTERS.search(value), where + " text is too long or contains a newline or control character")
    elif kind == "material":
        if material_list(parameter) is not None and materials is not None:
            check_material_list_value(parameter, value, where, materials)
            return
        return check_material_value(parameter, value, where, materials)


def check_collage_clip(value, where, abi, common, *, hold=False, allows_full_live_photo=False):
    object_fields(value, {"package", "path", "clip"}, set(), where)
    require(abi >= 2 and value["package"] == "recipe" and isinstance(value["path"], str)
            and value["path"].startswith("materials/") and value["path"] in common,
            where + " requires a recipe poster and G4 Level 2")
    clip = value["clip"]
    object_fields(clip, {"path", "kind", "duration", "playback"}, set(), where + ".clip")
    path = clip["path"]
    require(isinstance(path, str) and re.fullmatch(r"materials/[^/]+\.mov", path) and ".." not in path
            and path in common and 0 < len(common[path]) <= 64 << 20, where + " invalid collage movie")
    require(clip["kind"] in ("livePhoto", "video") and is_number(clip["duration"])
            and 0 < clip["duration"] <= (3.001 if clip["kind"] == "livePhoto" and not allows_full_live_photo else 86400),
            where + " invalid collage clip duration or kind")
    require(clip["playback"] in (("hold",) if hold else ("parallel", "sequential", "sequentialMuted")),
            where + " invalid material playback")
    data = common[path]
    # Validate box boundaries and the movie clock rather than matching strings in compressed samples.
    def child(parent, kind):
        matches = ((s, e) for typ, s, e in _mp4_boxes(data, *parent) if typ == kind)
        result = next(matches, None)
        require(result is not None and next(matches, None) is None, where + " missing or duplicate MOV " + kind.decode())
        return result

    top = (0, len(data))
    require(data[4:8] == b"ftyp" and any(t == b"mdat" and e > s for t, s, e in _mp4_boxes(data, *top)),
            where + " expected a MOV with media samples")
    movie = child(top, b"moov")
    start, end = child(movie, b"mvhd")
    require(end - start >= 20 and data[start] in (0, 1), where + " invalid MOV header")
    wide = data[start] == 1
    require(not wide or end - start >= 32, where + " truncated MOV header")
    scale, ticks = struct.unpack_from(">IQ" if wide else ">II", data, start + (20 if wide else 12))
    require(scale > 0 and ticks > 0 and abs(ticks / scale - clip["duration"]) < 0.05,
            where + " collage duration does not match the MOV")
    videos = 0
    for typ, start, end in _mp4_boxes(data, *movie):
        if typ != b"trak":
            continue
        media = child((start, end), b"mdia")
        handler, stop = child(media, b"hdlr")
        require(stop - handler >= 12, where + " truncated MOV handler")
        require(not hold or data[handler + 8:handler + 12] != b"soun", where + " a hold clip cannot contain an audio track")
        info = child(media, b"minf")
        refs, stop = child(child(info, b"dinf"), b"dref")
        require(stop - refs >= 8, where + " truncated MOV data references")
        count = 0
        for _, pos, limit in _mp4_boxes(data, refs + 8, stop):
            require(limit - pos >= 4 and data[pos + 3] & 1, where + " external MOV data reference")
            count += 1
        require(count > 0 and count == struct.unpack_from(">I", data, refs + 4)[0],
                where + " invalid MOV data references")
        if data[handler + 8:handler + 12] == b"vide":
            videos += 1
            # The movie clock may include a much longer audio track. Check the video track in movie ticks.
            header, limit = child((start, end), b"tkhd")
            require(limit - header >= 24 and data[header] in (0, 1), where + " invalid MOV track header")
            wide = data[header] == 1
            require(not wide or limit - header >= 36, where + " truncated MOV track header")
            video_ticks = struct.unpack_from(">Q" if wide else ">I", data, header + (28 if wide else 20))[0]
            require(video_ticks > 0 and abs(video_ticks / scale - clip["duration"]) < 0.05,
                    where + " video track does not cover the collage clip")
            samples, stop = child(child(info, b"stbl"), b"stsd")
            require(stop - samples > 8 and struct.unpack_from(">I", data, samples + 4)[0] > 0,
                    where + " missing video sample description")
    require(videos == 1, where + " expected exactly one MOV video track")
    require(not scan_original_privacy(path, data), where + " remove location metadata from the collage clip")


def check_material_sources(parameter, where):
    if "sources" not in parameter:
        require("included" not in parameter, where + ".included requires sources including node")
        return
    sources = parameter["sources"]
    require(effective_control_type(parameter) == "file"
            and isinstance(sources, list) and sources
            and all(isinstance(source, str) and source in ("node", "files", "photos", "frame") for source in sources)
            and len(sources) == len(set(sources)), where + ".sources requires a file control and distinct valid sources")
    kind, accept, default = parameter["kind"], parameter["accept"], parameter["default"]
    require("photos" not in sources or kind == "image" or (kind == "lut3d" and ".png" in accept),
            where + ".sources photos requires an image or a PNG LUT")
    require("frame" not in sources or (kind == "image" and set(accept) & {".png", ".jpg", ".jpeg"}),
            where + ".sources frame requires an image accepting PNG or JPEG")
    included = bool(default.get("items")) if "list" in parameter and isinstance(default, dict) else default not in ("unselected", "none")
    if "included" in parameter:
        choices = parameter["included"]
        require(kind in ("image", "lut3d") and "list" not in parameter
                and isinstance(choices, list) and 1 <= len(choices) <= 16,
                where + ".included requires 1…16 entries on a single image or LUT")
        seen = set()
        for i, item in enumerate(choices):
            place = f"{where}.included[{i}]"
            object_fields(item, {"path", "title"}, {"layout"}, place)
            require(isinstance(item["title"], str) and item["title"], place + ".title must be a localization key")
            ref = {key: value for key, value in item.items() if key != "title"}
            path = check_material_value(parameter, ref if "layout" in ref else ref["path"], place)
            require(path and path.startswith("materials/") and path not in seen, place + " requires a distinct material path")
            seen.add(path)
        if default != "unselected":
            expected = {"path": default} if isinstance(default, str) else default
            require(any({k: v for k, v in item.items() if k != "title"} == expected for item in choices),
                    where + ".default must match an included material and its layout")
        included = True
    require(("node" in sources) == included, where + ".sources node must match the bundled material(s)")


def check_media_result(media, value, where):
    if media is None or value == "unselected":
        return
    fields = {"package", "path"} if media == "image" else {"package", "path", "clip"}
    object_fields(value, fields, set(), where)
    path = value["path"]
    require(value["package"] in ("recipe", "node") and isinstance(path, str)
            and path.startswith("materials/") and Path(path).suffix in MATERIALS["image"],
            where + " requires an image under materials/")
    if media != "image":
        clip = value["clip"]
        require(value["package"] == "recipe" and isinstance(clip, dict) and clip.get("playback") == "hold"
                and clip.get("kind") == ("livePhoto" if media == "motionPhoto" else "video"),
                where + " clip does not match control.media")


def check_material_value(parameter, value, where, materials=None):
    """Check one material reference. The materials resolver is None for node defaults."""
    is_photo = parameter["kind"] == "image" and "control" in parameter
    if is_photo and value == "unselected":
        return
    if parameter["kind"] == "audio" and is_audio_none(value):
        return
    sources = parameter.get("sources")
    if sources is not None and materials is not None and isinstance(value, dict):
        if value.get("package") == "recipe":
            require(any(source != "node" for source in sources), where + " does not accept imported materials")
        else:
            default = parameter["default"]
            items = default["items"] if "list" in parameter else [default, *parameter.get("included", [])]
            choices = [({"path": item} if isinstance(item, str) else
                        {key: val for key, val in item.items() if key != "title"}) for item in items if isinstance(item, (str, dict))]
            require("node" in sources and {k: v for k, v in value.items() if k != "package"} in choices,
                    where + " must use a declared node material")
    if is_system_font(value):
        object_fields(value, {"system"}, set(), where)
        require(parameter["kind"] == "font"
                and isinstance(value["system"], str) and value["system"] in SYSTEM_FONT_WEIGHTS,
                where + " system font is for font materials only, with weight regular, medium, semibold, or bold")
        return
    is_png_lut = parameter["kind"] == "lut3d"
    if materials is None:
        require(not is_photo or "node" in (sources or []), where + " bundled image requires sources including node")
        if isinstance(value, dict):
            object_fields(value, {"path", "layout"}, set(), where)
            path = value["path"]
            require(is_png_lut and isinstance(path, str) and path.endswith(".png")
                    and isinstance(value["layout"], str) and value["layout"] in LUT_LAYOUTS,
                    where + " only a PNG LUT may use an object with layout as its default")
        else:
            path = value
            require(isinstance(path, str) and not (is_png_lut and path.endswith(".png")),
                    where + " PNG LUT default must specify path and layout")
        check_material_path(parameter, path, where)
        return path
    object_fields(value, {"package", "path"}, {"layout", "clip"} if is_photo else {"layout"}, where)
    check_media_result(parameter.get("media"), value, where)
    require(value["package"] in ("recipe", "node"), where + ".package must be recipe or node")
    require(not is_photo or value["package"] == "recipe" or "node" in (sources or []),
            where + " image must come from an allowed source")
    check_material_path(parameter, value["path"], where)
    png = is_png_lut and value["path"].endswith(".png")
    require(("layout" in value) == png and (not png or isinstance(value["layout"], str) and value["layout"] in LUT_LAYOUTS),
            where + " layout is required for PNG LUTs and forbidden for other materials")
    materials(value["package"], value["path"], where)


def check_material_path(parameter, path, where):
    require(isinstance(path, str) and "." in path, where + " has an invalid material path")
    require("sources" not in parameter or path.startswith("materials/"), where + " file must be under materials/")
    require(path[path.rindex("."):] in parameter["accept"], where + " extension is not allowed by accept")


def check_parameter(parameter, where, names):
    require(isinstance(parameter, dict), where + " must be an object")
    kind = parameter.get("type")
    fields = {
        "number": ({"min", "max"}, {"step", "unit"}), "integer": ({"min", "max"}, {"step", "unit"}),
        "boolean": (set(), set()), "choice": ({"options"}, set()), "color": (set(), set()),
        "point": (set(), {"collage"}), "curve": (set(), set()), "text": ({"maxLength"}, set()),
        "material": ({"kind", "accept"}, {"runWhenUnselected", "list", "sources", "included", "media", "encodings"}),
    }
    require(kind in fields, where + " has an unrecognized type: " + str(kind))
    required, optional = fields[kind]
    object_fields(parameter, {"id", "type", "default"} | required, {"control"} | optional, where)
    identifier = parameter["id"]
    require(isinstance(identifier, str) and NAME.fullmatch(identifier), where + " has an invalid id")
    names.add(identifier, where)
    if kind in ("number", "integer"):
        low, high = parameter["min"], parameter["max"]
        require(is_number(low) and is_number(high) and low <= high, where + " has invalid min or max")
        if kind == "integer":
            require(is_int(low) and is_int(high) and -16_777_216 <= low and high <= 16_777_216,
                    where + " integer range must stay within ±16,777,216")
        if "step" in parameter:
            step = parameter["step"]
            require(is_number(step) and step > 0 and (kind == "number" or is_int(step)), where + " has an invalid step")
        require("unit" not in parameter or parameter["unit"] in UNITS,
                where + " uses an unrecognized unit: " + str(parameter.get("unit")))
    elif kind == "choice":
        options = parameter["options"]
        require(isinstance(options, list) and options, where + " options must be a nonempty array")
        values, codes = set(), set()
        for option in options:
            object_fields(option, {"value", "code", "title"}, {"swatch", "thumbnail"}, where + ".options[]")
            require("swatch" not in option or (isinstance(option["swatch"], str)
                                               and re.fullmatch(r"#[0-9a-f]{6}", option["swatch"])),
                    where + " option swatch must be lowercase hexadecimal (#rrggbb)")
            require(isinstance(option["value"], str) and re.fullmatch(r"[a-z0-9-]+", option["value"])
                    and is_int(option["code"]) and 0 <= option["code"] <= 65_535,
                    where + " option value or code is invalid")
            require(option["value"] not in values and option["code"] not in codes, where + " has duplicate option values or codes")
            values.add(option["value"])
            codes.add(option["code"])
        require(len({"swatch" in option for option in options}) == 1, where + " swatches must appear on all options or none")
    elif kind == "text":
        require(is_int(parameter["maxLength"]) and 1 <= parameter["maxLength"] <= 256, where + " maxLength must be 1…256")
    elif kind == "material":
        require(parameter["kind"] in MATERIALS, where + " has an unrecognized material kind")
        if "runWhenUnselected" in parameter:
            require(isinstance(parameter["runWhenUnselected"], bool)
                    and parameter["kind"] == "image" and "control" in parameter,
                    where + " runWhenUnselected is a boolean for user photo parameters only")
        accept = parameter["accept"]
        require(isinstance(accept, list) and accept and set(accept) <= MATERIALS[parameter["kind"]]
                and len(set(accept)) == len(accept), where + " accept does not match the material kind")
        if "media" in parameter:
            media = parameter["media"]
            require(media in ("image", "motionPhoto", "video") and kind == "material" and parameter.get("kind") == "image"
                    and "list" not in parameter and isinstance(parameter.get("accept"), list)
                    and any(ext in (".png", ".jpg", ".jpeg") for ext in parameter["accept"])
                    and isinstance(parameter.get("sources", []), list)
                    and all(source in ("photos", "files", "node") for source in parameter.get("sources", []))
                    and (media == "image" or parameter["default"] == "unselected" and "included" not in parameter),
                    where + ".media requires a single image slot with compatible poster formats and sources")
    if "control" in parameter:
        control = parameter["control"]
        require(isinstance(control, dict), where + ".control must be an object")
        extra = {kind for kind in ("crop", "layout", "mask", "backdrop") if control.get("type") == kind}
        optional = {"unselectedPhoto"} if control.get("type") == "file" else set()
        if control.get("type") == "collage":
            optional.add("settings")
        if kind == "color" and control.get("type") == "color":
            optional.update(("presets", "original"))
        if kind == "choice" and control.get("type") == "picker":
            optional.add("adjustment")
        if kind in ("number", "integer") and control.get("type") == "slider":
            optional.add("gradient")
        object_fields(control, {"type", "title"} | extra, {"description", "group", "visibleWhen"} | optional,
                      where + ".control")
        declared = control["type"]
        require(isinstance(declared, str) and declared.strip(), where + ".control.type must be a nonempty string")
        allowed = {CONTROLS[kind]} | EXTRA_CONTROLS.get(kind, set())
        require(declared not in KNOWN_CONTROLS or declared in allowed,
                f"{where} cannot use control {declared} with type {kind}")
        if "presets" in control:
            presets = control["presets"]
            require(isinstance(presets, list) and presets
                    and all(isinstance(color, str) and re.fullmatch(r"#[0-9a-f]{6}", color) for color in presets)
                    and len(set(presets)) == len(presets),
                    where + ".control.presets must be a nonempty array of distinct lowercase #rrggbb colors")
        if "unselectedPhoto" in control:
            unselected = control["unselectedPhoto"]
            object_fields(unselected, {"summary", "clearTitle"}, set(), where + ".control.unselectedPhoto")
            require(parameter.get("runWhenUnselected") is True
                    and all(isinstance(key, str) and key for key in unselected.values()),
                    where + " unselectedPhoto requires a photo control that supports no selection and two localization keys")
        require("group" not in control or (isinstance(control["group"], str) and control["group"]),
                where + ".control.group must be a localization key")
    if kind == "material":
        check_material_sources(parameter, where)
    if material_list(parameter) is not None:
        paths, _titles = check_material_list_default(parameter, where)
        return paths
    selection = indexed_material(parameter)
    if selection is not None:
        object_fields(selection, {"index", "items"}, set(), where + ".default")
        require("control" not in parameter and "runWhenUnselected" not in parameter and parameter["kind"] != "font",
                where + " indexed material cannot have a control, runWhenUnselected, or kind font")
        require(isinstance(selection["index"], str) and NAME.fullmatch(selection["index"]),
                where + ".default.index must name a parameter or numeric output")
        require(isinstance(selection["items"], list) and selection["items"], where + ".default.items must be a nonempty array")
        paths = {path for i, item in enumerate(selection["items"])
                 if (path := check_parameter_value(parameter, item, f"{where}.default.items[{i}]")) is not None}
        require(all(path.startswith("materials/") for path in paths), where + " indexed material must be under the node's materials/")
        return paths
    path = check_parameter_value(parameter, parameter["default"], where + ".default")
    paths = {entry["path"] for entry in parameter.get("included", [])}
    if path is not None:
        paths.add(path)
    return paths


def check_crop_control(parameter, parameters, where):
    """Find parameters used by the crop control. See node-guide.en.md, Crop controls."""
    crop = parameter["control"]["crop"]
    object_fields(crop, {"size"}, {"aspect", "turns", "angle", "mirror"}, where + ".crop")
    referenced = []

    def target(name, kind, label):
        item = parameters.get(name) if isinstance(name, str) else None
        require(item is not None and item["type"] == kind, f"{where} {label} must reference a {kind} parameter: {name}")
        referenced.append(name)
        return item

    size = crop["size"]
    require(isinstance(size, list) and len(size) == 2, where + " size must be [width, height]")
    for name in size:
        item = target(name, "number", "size")
        require(item.get("unit") == "%" and item["min"] > 0 and item["max"] <= 100,
                f"{where} size parameter {name} must use % with min > 0 and max <= 100")
    if "aspect" in crop:
        item = target(crop["aspect"], "choice", "aspect")
        require(all(ASPECT.fullmatch(option["value"]) for option in item["options"]),
                where + " aspect options must be free, original, or <width>-<height>")
    if "turns" in crop:
        item = target(crop["turns"], "integer", "turns")
        require(item["min"] == 0 and item["max"] == 3, where + " turns must reference an integer parameter in 0…3")
    if "angle" in crop:
        item = target(crop["angle"], "number", "angle")
        require(item.get("unit") == "°" and -45 <= item["min"] and item["max"] <= 45,
                where + " angle must use degrees and stay within -45…45")
    if "mirror" in crop:
        mirror = crop["mirror"]
        require(isinstance(mirror, list) and len(mirror) == 2, where + " mirror must be [horizontal, vertical]")
        for name in mirror:
            target(name, "boolean", "mirror")
    require(len(set(referenced)) == len(referenced) and parameter["id"] not in referenced,
            where + " must reference distinct parameters other than the crop center itself")
    return {parameter["id"], *referenced}


def check_collage_control(parameter, parameters, where):
    """Validate collage control declaration and linked parameters. See node-guide.en.md, Collage controls."""
    collage = parameter["collage"]
    # 转换节点的拼图省略 photos，格内容为宿主管理的抽帧槽；处理节点与转换节点均可由 aspect 独立选择画幅。
    conversion = "photos" not in collage
    optional = {"margin", "gap", "cornerRadius", "innerShadow", "angle", "background", "settings", "aspect", "aspects"}
    object_fields(collage, {"template", "templates", "slots"} | (set() if conversion else {"photos"}),
                  optional, where + ".collage")
    template_id = collage["template"]
    selector = parameters.get(template_id) if isinstance(template_id, str) else None
    require(selector is not None and selector["type"] == "choice" and "control" in selector
            and "visibleWhen" not in selector["control"],
            where + " template must reference an unconditionally visible choice parameter")
    option_values = {option["value"] for option in selector["options"]}

    photos = collage.get("photos", [])
    require(conversion or isinstance(photos, list) and 1 <= len(photos) <= 8 and len(set(photos)) == len(photos),
            where + " photos must list 1…8 distinct user photo parameter IDs")
    for name in photos:
        item = parameters.get(name) if isinstance(name, str) else None
        require(item is not None and item["type"] == "material" and item.get("kind") == "image"
                and item.get("runWhenUnselected") is True and item.get("default") == "unselected"
                and "control" in item and "included" not in item
                and item.get("media") not in ("motionPhoto", "video"),
                f"{where} photo parameter {name} must be an optional user photo with runWhenUnselected: true")

    slots = collage["slots"]
    require(isinstance(slots, list) and 2 <= len(slots) <= 9, where + " slots must contain 2…9 entries")
    slot_refs = []
    for index, slot in enumerate(slots):
        place = f"{where}.slots[{index}]"
        object_fields(slot, {"offset", "zoom"} | (set() if conversion else {"source"}), set(), place)
        offset_id, zoom_id = slot["offset"], slot["zoom"]
        off = parameters.get(offset_id) if isinstance(offset_id, str) else None
        zm = parameters.get(zoom_id) if isinstance(zoom_id, str) else None
        if not conversion:
            source_id = slot["source"]
            src = parameters.get(source_id) if isinstance(source_id, str) else None
            require(src is not None and src["type"] == "integer" and src["min"] == -1 and src["max"] == len(photos)
                    and src.get("control", {}).get("type") not in {"layout", "crop", "collage"},
                    f"{place} source must reference an integer parameter in -1…{len(photos)} without layout/crop/collage control")
            slot_refs.append(source_id)
        require(off is not None and off["type"] == "point"
                and all(0 <= coord <= 1 for coord in off["default"])
                and effective_control_type(off) not in {"layout", "crop"}
                and (index == 0 or off.get("control", {}).get("type") != "collage"),
                f"{place} offset must reference a point parameter with default in 0…1 without nested layout/crop/collage control")
        require(zm is not None and zm["type"] == "number" and zm["min"] >= 1 and zm["max"] >= zm["min"]
                and zm.get("control", {}).get("type") not in {"layout", "crop", "collage"},
                f"{place} zoom must reference a number parameter with min >= 1 without layout/crop/collage control")
        slot_refs.extend([offset_id, zoom_id])
    require(slots[0]["offset"] == parameter["id"],
            where + " slots[0].offset must be the parameter carrying the collage control")

    style_refs = [template_id]
    has_aspect = "aspect" in collage
    require(has_aspect == ("aspects" in collage), where + " aspect and aspects must appear together")
    if has_aspect:
        aspect_id = collage["aspect"]
        chooser = parameters.get(aspect_id) if isinstance(aspect_id, str) else None
        require(chooser is not None and chooser["type"] == "choice" and "control" in chooser
                and effective_control_type(chooser) == "picker" and "visibleWhen" not in chooser["control"],
                where + " aspect must reference an unconditionally visible choice parameter with a picker")
        aspects = collage["aspects"]
        require(isinstance(aspects, dict) and set(aspects) == {option["value"] for option in chooser["options"]}
                and all(isinstance(r, list) and len(r) == 2 and all(is_int(v) and 1 <= v <= 99 for v in r)
                        for r in aspects.values()),
                where + " aspects must map every aspect option to two integers in 1…99")
        style_refs.append(aspect_id)

    templates = collage["templates"]
    require(isinstance(templates, dict) and set(templates.keys()) == option_values,
            where + " templates must cover every option value of template")
    slant_counts = {"duo": 2, "trio-v": 3, "trio-strip": 3, "quad-manga": 4, "quad-cross": 4}
    for key, spec in templates.items():
        place = f"{where}.templates.{key}"
        object_fields(spec, {"cells"} | (set() if has_aspect else {"aspect"}), {"polygons", "slant"}, place)
        if not has_aspect:
            aspect = spec["aspect"]
            require(isinstance(aspect, list) and len(aspect) == 2
                    and all(is_int(v) and 1 <= v <= 99 for v in aspect),
                    place + " aspect must be two integers in 1…99")
        cells = spec["cells"]
        require(isinstance(cells, list) and 1 <= len(cells) <= len(slots),
                place + f" cells must contain 1…{len(slots)} rectangles")
        for cell in cells:
            require(isinstance(cell, list) and len(cell) == 4 and all(is_number(v) for v in cell),
                    place + " each cell must be [x, y, w, h]")
            x, y, w, h = cell
            require(0 <= x <= 1 and 0 <= y <= 1 and w > 0 and h > 0
                    and x + w <= 1 + 1e-6 and y + h <= 1 + 1e-6,
                    place + " cell rectangle must stay within [0, 1]²")
        require(not ("polygons" in spec and "slant" in spec),
                place + " cannot declare both polygons and slant")
        if "polygons" in spec:
            polys = spec["polygons"]
            require(isinstance(polys, list) and len(polys) == len(cells),
                    place + " polygons must match cells length")
            for p_idx, poly in enumerate(polys):
                require(isinstance(poly, list) and 3 <= len(poly) <= 8,
                        f"{place}.polygons[{p_idx}] must have 3…8 vertices")
                for pt in poly:
                    require(isinstance(pt, list) and len(pt) == 2 and all(is_number(v) and 0 <= v <= 1 for v in pt),
                            f"{place}.polygons[{p_idx}] vertices must be [x, y] in [0, 1]²")
                area2 = sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
                            for i in range(len(poly)))
                require(area2 > 2e-4, f"{place}.polygons[{p_idx}] must be clockwise with positive area")
                for i in range(len(poly)):
                    a, b, c = poly[i], poly[(i + 1) % len(poly)], poly[(i + 2) % len(poly)]
                    cross = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
                    require(cross >= -1e-5, f"{place}.polygons[{p_idx}] must be convex")
        if "slant" in spec:
            slant = spec["slant"]
            require(slant in slant_counts and slant_counts[slant] == len(cells),
                    place + " slant must be one of duo/trio-v/trio-strip/quad-manga/quad-cross matching cells length")

    for key, expected_type, expected_unit in (
        ("margin", "number", "%"),
        ("gap", "number", "%"),
        ("cornerRadius", "number", "%"),
        ("innerShadow", "number", "%"),
        ("angle", "number", "°"),
        ("background", "color", None),
    ):
        if key in collage:
            ref_id = collage[key]
            item = parameters.get(ref_id) if isinstance(ref_id, str) else None
            require(item is not None and item["type"] == expected_type,
                    f"{where} {key} must reference a {expected_type} parameter")
            if expected_unit == "%":
                require(item.get("unit") == "%" and item["min"] >= 0,
                        f"{where} {key} must use % with min >= 0")
            elif expected_unit == "°":
                require(item.get("unit") == "°"
                        and item.get("control", {}).get("type") not in {"layout", "crop", "collage"},
                        f"{where} {key} must use ° without layout/crop/collage control")
            style_refs.append(ref_id)

    if "settings" in collage:
        extra_settings = collage["settings"]
        require(isinstance(extra_settings, list) and extra_settings
                and all(isinstance(ref_id, str) for ref_id in extra_settings),
                where + " settings must be a nonempty array of parameter IDs")
        for ref_id in extra_settings:
            item = parameters.get(ref_id)
            require(item is not None and "control" in item
                    and effective_control_type(item) not in {"layout", "crop", "collage"},
                    f"{where} settings entry {ref_id} must reference a visible parameter without layout/crop/collage control")
            style_refs.append(ref_id)

    managed = photos + slot_refs
    require(len(set(managed)) == len(managed) and len(set(style_refs)) == len(style_refs)
            and set(managed).isdisjoint(style_refs),
            where + " referenced parameters must be distinct and disjoint from template/style parameters")
    return set(managed) | set(style_refs)


def check_backdrop_control(parameter, parameters, where):
    """Validate backdrop control declaration and linked parameters."""
    backdrop = parameter["control"]["backdrop"]
    object_fields(backdrop, {"pattern", "color", "image"}, {"colorMode", "blurMood"}, where + ".backdrop")
    kind_values = {option["value"] for option in parameter["options"]}
    require(kind_values <= BACKDROP_KINDS and {"solid", "pattern", "image"} <= kind_values,
            where + " kind options must include solid, pattern, image and stay within solid/pattern/image/blur")
    has_blur = "blur" in kind_values
    require(has_blur == ("blurMood" in backdrop),
            where + " blurMood must be declared if and only if kind includes blur")

    referenced = []

    def target(name, expected_type, label):
        item = parameters.get(name) if isinstance(name, str) else None
        require(item is not None and item["type"] == expected_type,
                f"{where} {label} must reference a {expected_type} parameter: {name}")
        referenced.append(name)
        return item

    pat = target(backdrop["pattern"], "choice", "pattern")
    require({option["value"] for option in pat["options"]} == BACKDROP_PATTERNS,
            where + " pattern must declare the 16 canonical backdrop patterns")

    target(backdrop["color"], "color", "color")

    img = target(backdrop["image"], "material", "image")
    require(img.get("kind") == "image" and img.get("default") == "unselected"
            and img.get("runWhenUnselected") is True and "control" in img and "included" not in img
                and img.get("media") not in ("motionPhoto", "video"),
            where + " image must be an optional user photo with runWhenUnselected: true")

    if "colorMode" in backdrop:
        cm = target(backdrop["colorMode"], "choice", "colorMode")
        require({option["value"] for option in cm["options"]} == BACKDROP_COLOR_MODES,
                where + " colorMode must declare fixed, adaptive-light, adaptive-dark")

    if "blurMood" in backdrop:
        bm = target(backdrop["blurMood"], "choice", "blurMood")
        require({option["value"] for option in bm["options"]} == BACKDROP_BLUR_MOODS,
                where + " blurMood must declare natural, spotlight, airy")

    require(len(set(referenced)) == len(referenced) and parameter["id"] not in referenced,
            where + " must reference distinct parameters other than the backdrop kind itself")
    return set(referenced) | {parameter["id"]}


def check_static_png_chunks(data, label):
    cursor = 8
    has_data = False
    chunk = None
    while cursor + 12 <= len(data):
        size, chunk = struct.unpack_from(">I4s", data, cursor)
        end = cursor + 8 + size
        require(end + 4 <= len(data) and chunk not in (b"acTL", b"fcTL", b"fdAT")
                and zlib.crc32(data[cursor + 4:end]) == struct.unpack_from(">I", data, end)[0],
                label + " invalid or animated PNG")
        cursor = end + 4
        has_data |= chunk == b"IDAT" and size > 0
        if chunk == b"IEND":
            break
    require(has_data and chunk == b"IEND" and size == 0 and cursor == len(data),
            label + " incomplete PNG")


# PNG decoder from preview_g4.py, used under the following license.
# Copyright (c) 2026 杭州偶得网络科技有限公司
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in
# all copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
# THE SOFTWARE.
def decode_png_raw(data: bytes, *, forbid_transparency_chunk: bool = False) -> dict:
    """Decode static 8/16-bit gray, RGB, and RGBA PNG losslessly for numericImage and PNG LUT materials."""
    if len(data) < 33 or len(data) > LIMITS["node"] or data[:16] != b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR":
        raise ValueError("Not a valid PNG file")
    check_static_png_chunks(data, "Material")
    pos = 8
    width = height = bit_depth = color_type = interlace = None
    compressed = bytearray()
    ended = False
    while pos + 8 <= len(data):
        length = struct.unpack_from(">I", data, pos)[0]
        if pos + 12 + length > len(data):
            raise ValueError("Invalid PNG chunk length or truncated file")
        ctype = data[pos + 4:pos + 8]
        body = memoryview(data)[pos + 8:pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            if width is not None or length != 13:
                raise ValueError("Invalid PNG IHDR length")
            width, height, bit_depth, color_type, comp, filt, interlace = struct.unpack(">IIBBBBB", body)
            if not 1 <= width <= 16384 or not 1 <= height <= 16384:
                raise ValueError("PNG dimensions must be 1…16384 pixels per edge")
            if comp != 0 or filt != 0 or interlace not in (0, 1):
                raise ValueError("Unsupported PNG interlacing or compression")
            max_pixels = 65 ** 3 if forbid_transparency_chunk else 50_000_000
            if width * height > max_pixels:
                raise ValueError(f"PNG exceeds the {max_pixels}-pixel limit")
        elif ctype == b"tRNS" and forbid_transparency_chunk:
            raise ValueError("PNG 3D LUTs must not contain a tRNS transparency key")
        elif ctype == b"IDAT":
            compressed.extend(body)
        elif ctype == b"IEND":
            ended = length == 0 and pos == len(data)
            break
    if not ended or not compressed or color_type not in (0, 2, 4, 6) or bit_depth not in (8, 16):
        raise ValueError(f"Unsupported PNG format (bit_depth={bit_depth}, color_type={color_type})")
    channels = {0: 1, 2: 3, 4: 2, 6: 4}[color_type]
    bpp = channels * (bit_depth // 8)
    stride = width * bpp
    # Adam7 rows have independent filters in each pass. Empty passes have no filter bytes.
    passes = ((0, 0, 8, 8), (4, 0, 8, 8), (0, 4, 4, 8), (2, 0, 4, 4),
              (0, 2, 2, 4), (1, 0, 2, 2), (0, 1, 1, 2)) if interlace else ((0, 0, 1, 1),)
    regions = [(range(x, width, dx), range(y, height, dy)) for x, y, dx, dy in passes if x < width and y < height]
    expected = sum(len(rows) * (1 + bpp * len(cols)) for cols, rows in regions)
    decoder = zlib.decompressobj()
    raw = decoder.decompress(compressed, expected + 1)
    if len(raw) != expected or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
        raise ValueError("Decompressed PNG data does not match the declared dimensions")
    del compressed
    out = bytearray(height * stride)

    def paeth(a: int, b: int, c: int) -> int:
        p = a + b - c
        pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
        if pa <= pb and pa <= pc:
            return a
        return b if pb <= pc else c

    def unfilter(ftype, row, prev):
        if ftype == 1:
            for i in range(bpp, len(row)):
                row[i] = (row[i] + row[i - bpp]) & 0xFF
        elif ftype == 2:
            for i in range(len(row)):
                row[i] = (row[i] + prev[i]) & 0xFF
        elif ftype == 3:
            for i in range(len(row)):
                a = row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + ((a + prev[i]) >> 1)) & 0xFF
        elif ftype == 4:
            for i in range(len(row)):
                a = row[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + paeth(a, b, c)) & 0xFF
        elif ftype != 0:
            raise ValueError(f"Unrecognized PNG filter type: {ftype}")

    pos = 0
    for cols, rows in regions:
        row_bytes = len(cols) * bpp
        prev = bytearray(row_bytes)
        for y in rows:
            row = bytearray(raw[pos + 1:pos + 1 + row_bytes])
            unfilter(raw[pos], row, prev)
            pos += row_bytes + 1
            if cols.step == 1:
                out[y * stride:(y + 1) * stride] = row
            else:
                for i, x in enumerate(cols):
                    dest = y * stride + x * bpp
                    out[dest:dest + bpp] = row[i * bpp:(i + 1) * bpp]
            prev = row
    return {
        "width": width,
        "height": height,
        "bitDepth": bit_depth,
        "colorType": color_type,
        "channels": channels,
        "pixels": out,
    }


def decode_png_lut_f32(data: bytes, layout: str) -> tuple[int, bytes]:
    """Decode a PNG 3D LUT to N³ little-endian RGBA f32 samples, with r varying fastest."""
    img = decode_png_raw(data, forbid_transparency_chunk=True)
    w, h, bd, ct, ch = img["width"], img["height"], img["bitDepth"], img["colorType"], img["channels"]
    if ct not in (2, 6):
        raise ValueError("PNG 3D LUT must use RGB or RGBA")
    if layout == "horizontalStrip":
        n = h
        if w != n * n or not (2 <= n <= 65):
            raise ValueError(f"Invalid horizontalStrip dimensions: {w}×{h}")
    elif layout == "verticalStrip":
        n = w
        if h != n * n or not (2 <= n <= 65):
            raise ValueError(f"Invalid verticalStrip dimensions: {w}×{h}")
    elif layout in ("hald", "squareTiles"):
        level = round(w ** (1 / 3))
        if w != h or level ** 3 != w or not (2 <= level <= 8):
            raise ValueError(f"Invalid {layout} dimensions: {w}×{h}")
        n = level * level
    else:
        raise ValueError(f"Unrecognized PNG LUT layout: {layout}")

    pix = img["pixels"]
    max_val = (1 << bd) - 1
    scale = 1.0 / max_val
    fmt = ">" + ("H" if bd == 16 else "B") * ch
    step = ch * (bd // 8)
    floats = bytearray(n * n * n * 16)
    out_off = 0
    for b in range(n):
        for g in range(n):
            for r in range(n):
                if layout == "horizontalStrip":
                    x, y = b * n + r, g
                elif layout == "verticalStrip":
                    x, y = r, b * n + g
                elif layout == "hald":
                    idx = r + n * g + n * n * b
                    x, y = idx % w, idx // w
                else:
                    cols = round(n ** 0.5)
                    x, y = (b % cols) * n + r, (b // cols) * n + g
                off = (y * w + x) * step
                vals = struct.unpack_from(fmt, pix, off)
                if ch == 4 and vals[3] != max_val:
                    raise ValueError("RGBA PNG LUT samples must be fully opaque")
                struct.pack_into("<ffff", floats, out_off, vals[0] * scale, vals[1] * scale, vals[2] * scale, 1.0)
                out_off += 16
    return n, bytes(floats)


def decode_lut_f32(data, layout=None):
    """Decode the complete source table before any use-specific resampling."""
    if layout is not None:
        return decode_png_lut_f32(data, layout)
    size = 0
    pixels = bytearray()
    with io.TextIOWrapper(io.BytesIO(data), encoding="utf-8-sig") as source:
        for line_number, raw in enumerate(source, 1):
            fields = raw.partition("#")[0].split(None, 4)
            if not fields:
                continue
            command = fields[0].upper()
            if command == "TITLE":
                continue
            if command == "LUT_3D_SIZE":
                require(not size and len(fields) == 2 and re.fullmatch(r"[+]?[0-9]+", fields[1]),
                        f".cube line {line_number}: expected one LUT_3D_SIZE")
                size = int(fields[1])
                require(2 <= size <= 65 and len(pixels) <= size ** 3 * 16,
                        f".cube line {line_number}: invalid 3D size or too many samples")
                continue
            if command in ("LUT_1D_SIZE", "LUT_1D_INPUT_RANGE", "LUT_3D_INPUT_RANGE"):
                raise Invalid(".cube requires a 3D LUT with the default domain")
            domain = command in ("DOMAIN_MIN", "DOMAIN_MAX")
            components = fields[1:] if domain else fields
            require(len(components) == 3 and all(s.isascii() and "_" not in s for s in components),
                    f".cube line {line_number}: expected three RGB values")
            try:
                rgb = struct.pack("<3f", *map(float, components))
                values = struct.unpack("<3f", rgb)
                if domain:
                    expected = 0 if command == "DOMAIN_MIN" else 1
                    require(values == (expected,) * 3, f".cube line {line_number}: non-default {command}")
                    continue
                require(all(map(math.isfinite, values)), f".cube line {line_number}: non-finite sample")
                struct.pack("<3e", *values)  # Reject overflow after rounding the original Float32 samples to Float16.
            except Invalid:
                raise
            except (ValueError, OverflowError, struct.error) as error:
                raise Invalid(f".cube line {line_number}: expected finite RGB values within Float16 range") from error
            require(len(pixels) < (size or 65) ** 3 * 16, f".cube line {line_number}: too many samples")
            pixels.extend(rgb)
            pixels.extend(b"\x00\x00\x80\x3f")
    require(size and len(pixels) == size ** 3 * 16,
            f".cube requires LUT_3D_SIZE and N³ samples (size {size}, found {len(pixels) // 16})")
    return size, bytes(pixels)


def check_option_thumbnails(parameters, abi, common, label):
    paths = set()
    for parameter in parameters.values():
        options = parameter.get("options", [])
        if not any("thumbnail" in option for option in options):
            continue
        control = parameter.get("control", {})
        require(abi == 2 and effective_control_type(parameter) == "picker" and "adjustment" not in control
                and len(options) <= 64, label + " thumbnails require a G4 Level 2 picker with up to 64 options")
        for option in options:
            path = option.get("thumbnail")
            require("swatch" not in option and isinstance(path, str) and path.startswith("materials/")
                    and path.endswith(".png") and path in common, label + " each option must reference a bundled PNG")
            if path in paths:
                continue
            data = common[path]
            require(33 <= len(data) <= 256 << 10 and data[:16] == b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
                    and all(1 <= n <= 256 for n in struct.unpack(">II", data[16:24])),
                    label + " option thumbnails must be PNG images up to 256px and 256 KiB")
            check_static_png_chunks(data, label + " option thumbnail")
            paths.add(path)
    require(sum(len(common[path]) for path in paths) <= 8 << 20, label + " option thumbnails exceed 8 MiB")
    return paths


def check_adjustment_controls(parameters, abi, label):
    flags = set()
    selectors = []
    for parameter in parameters.values():
        control = parameter.get("control", {})
        if "gradient" in control:
            stops = control["gradient"]
            require(abi == 2 and isinstance(stops, list) and 2 <= len(stops) <= 16
                    and all(isinstance(stop, str) and re.fullmatch(r"#[0-9a-f]{6}", stop) for stop in stops),
                    label + " a slider gradient requires 2–16 lowercase #rrggbb stops in G4 Level 2")
        if "original" in control:
            flag = control["original"]
            require(abi >= 2 and isinstance(flag, str) and flag not in flags
                    and parameters.get(flag, {}).get("type") == "boolean" and "control" not in parameters[flag],
                    f"{label} original must reference a distinct, control-less boolean in G4 Level 2")
            flags.add(flag)
        if "adjustment" in control:
            selectors.append(parameter)
    if not selectors:
        return
    selector = selectors[0]
    kind = selector["control"]["adjustment"]
    require(abi >= 2 and len(selectors) == 1 and kind in ("hsl", "rgbCurve")
            and "visibleWhen" not in selector["control"]
            and len(selector["options"]) == (8 if kind == "hsl" else 4)
            and len(parameters) == (25 if kind == "hsl" else 5),
            label + " invalid adjustment selector or parameter count")
    for option in selector["options"]:
        condition = {"parameter": selector["id"], "values": [option["value"]]}
        group = [p for p in parameters.values() if p.get("control", {}).get("visibleWhen") == condition]
        if kind == "rgbCurve":
            require(len(group) == 1 and group[0]["type"] == effective_control_type(group[0]) == "curve",
                    label + " each RGB channel must own one curve")
        else:
            require(len(group) == 3 and all(p["type"] == "number" and effective_control_type(p) == "slider"
                    and p["min"] == -limit and p["max"] == limit and p.get("step") == 1
                    for p, limit in zip(group, (180, 100, 100))), label + " invalid HSL axis controls")


def check_control_condition(condition, parameters, where, *, allows_boolean=False, allows_nested=False):
    object_fields(condition, {"parameter", "values"}, set(), where)
    selector_id = condition["parameter"]
    selector = parameters.get(selector_id, {}) if isinstance(selector_id, str) else {}
    if allows_boolean and selector.get("type") == "boolean":
        values = condition["values"]
        require("control" in selector and (allows_nested or "visibleWhen" not in selector["control"])
                and isinstance(values, list) and len(values) == 1 and type(values[0]) is bool,
                where + " must reference a toggle with values [true] or [false]")
        return
    require(selector.get("type") == "choice" and "control" in selector
            and (allows_nested or "visibleWhen" not in selector["control"]), where + " must reference a valid choice control")
    values = condition["values"]
    options = {option["value"] for option in selector["options"]}
    require(isinstance(values, list) and values and all(isinstance(value, str) and value in options for value in values)
            and len(set(values)) == len(values), where + " values must be a nonempty array of distinct valid options")


def check_color_domain(declaration, parameters, where):
    """Validate the node manifest's top-level colorDomain declaration."""
    require(isinstance(declaration, dict), where + " must be an object")

    def check_pair(pair, place):
        object_fields(pair, {"input", "output"}, set(), place)
        require(pair["input"] in COLOR_DOMAIN_INPUTS, place + ".input must be scene, display, or any")
        require(pair["output"] in COLOR_DOMAIN_OUTPUTS, place + ".output must be scene, display, or preserve")

    if "byParameter" in declaration:
        object_fields(declaration, {"byParameter", "cases"}, set(), where)
        selector_id = declaration["byParameter"]
        selector = parameters.get(selector_id, {}) if isinstance(selector_id, str) else {}
        require(selector.get("type") == "choice",
                where + ".byParameter must reference a choice parameter")
        cases = declaration["cases"]
        options = {option["value"] for option in selector["options"]}
        require(isinstance(cases, dict) and set(cases) == options,
                where + ".cases must cover exactly the options of that choice parameter")
        for key, pair in cases.items():
            check_pair(pair, f"{where}.cases.{key}")
    else:
        check_pair(declaration, where)


def lut_encoding_domain(encoding, is_output=False):
    if encoding in SCENE_LUT_ENCODINGS:
        return "scene"
    if encoding in DISPLAY_LUT_ENCODINGS:
        return "display"
    return "preserve" if is_output else "any"


CONDITION_TYPES = ("number", "integer", "boolean", "choice")


def check_condition_map(conditions, parameters, place, field):
    """Check a bypassWhen / omitWhen map: valid values of number, integer, boolean, or choice parameters."""
    require(isinstance(conditions, dict) and conditions, f"{place} {field} must be a nonempty object")
    for name, value in conditions.items():
        parameter = parameters.get(name)
        require(parameter is not None and parameter["type"] in CONDITION_TYPES,
                f"{place} {field} may list number, integer, boolean, and choice parameters only")
        check_parameter_value(parameter, value, f"{place} {field}.{name}")


def resolve_node_color_domain(manifest, values):
    """Return the node's input and output reference domains for the supplied parameter values."""
    parameters = {item["id"]: item for item in manifest.get("parameters", [])}
    declaration = manifest.get("colorDomain")
    if declaration is not None:
        if "byParameter" in declaration:
            param_id = declaration["byParameter"]
            choice_val = values.get(param_id, parameters[param_id]["default"])
            pair = declaration["cases"][choice_val]
            return pair["input"], pair["output"]
        return declaration["input"], declaration["output"]
    for parameter in manifest.get("parameters", []):
        encodings = parameter.get("encodings")
        if encodings:
            in_id, out_id = encodings["input"], encodings["output"]
            in_val = values.get(in_id, parameters[in_id]["default"])
            out_val = values.get(out_id, parameters[out_id]["default"])
            return lut_encoding_domain(in_val, False), lut_encoding_domain(out_val, True)
    return "any", "preserve"


def check_lut_encodings_domain_agreement(manifest, parameters, where):
    """When colorDomain is omitted, multiple LUT encodings must agree on input and output domains for all choices."""
    lut_params = [(p["id"], p["encodings"]) for p in manifest.get("parameters", []) if "encodings" in p]
    if len(lut_params) < 2:
        return
    first_id, first_enc = lut_params[0]
    for side, is_output in (("input", False), ("output", True)):
        first_param = first_enc[side]
        first_domains = {lut_encoding_domain(opt["value"], is_output)
                         for opt in parameters[first_param]["options"]}
        for other_id, other_enc in lut_params[1:]:
            other_param = other_enc[side]
            if other_param == first_param:
                continue
            other_domains = {lut_encoding_domain(opt["value"], is_output)
                             for opt in parameters[other_param]["options"]}
            require(len(first_domains) == 1 and first_domains == other_domains,
                    f"{where} omits colorDomain, but LUT encodings on {first_id} and {other_id} "
                    f"disagree on {side} colorDomain across parameter choices")


def initial_source_color_domain(source, raw_development=None, raw_development_enabled=True):
    if source == "system":
        return "display"
    if source == "log":
        return "scene"
    if source in ("raw", "linear-raw"):
        if raw_development_enabled is False or not raw_development:
            return "display"
        group = raw_development.get(source)
        return "scene" if isinstance(group, dict) and group.get("basePolicy") == "custom" else "display"
    return "display"


def check_lut_encodings(parameter, parameters, where):
    """Resolve the choice parameters for the input and output encodings of a LUT."""
    encodings = parameter["encodings"]
    require(parameter["type"] == "material" and parameter["kind"] == "lut3d", where + " is valid only on a lut3d material parameter")
    object_fields(encodings, {"input", "output"}, set(), where)
    names = [encodings["input"], encodings["output"]]
    require(all(isinstance(name, str) for name in names) and names[0] != names[1] and parameter["id"] not in names,
            where + " input and output must reference two distinct other parameters")
    for name in names:
        item = parameters.get(name, {})
        require(item.get("type") == "choice" and "control" in item and "visibleWhen" not in item["control"],
                f"{where} must reference a choice parameter whose control is always visible: {name}")
        unknown = sorted(option["value"] for option in item["options"] if option["value"] not in LUT_ENCODINGS)
        require(not unknown, f"{where} references parameter {name} with unrecognized encoding IDs: {', '.join(unknown)}")


def check_layout_control(parameter, parameters, where, abi):
    """Validate shared geometry and parameter references for layouts and masks."""
    control = parameter["control"]
    if control["type"] not in KNOWN_CONTROLS:
        # An unrecognized point control displays as a single-point layout with no other bindings.
        return {parameter["id"]}
    layout = control[control["type"]]
    require(isinstance(layout, dict), where + " must be an object")
    kind = "mask" if control["type"] == "mask" else layout.get("kind")
    if kind == "point":
        object_fields(layout, {"kind"}, set(), where)
        require(parameter["type"] == "point", where + " requires a point parameter")
    elif kind == "overlay":
        object_fields(layout, {"kind"}, {"scale", "angle", "aspect", "image"}, where)
        require(parameter["type"] == "point" and ("scale" in layout or "angle" in layout),
                where + " must be on a point parameter and reference scale or angle")
        require("aspect" not in layout or is_number(layout["aspect"]) and layout["aspect"] > 0,
                where + " aspect must be positive")
        if "image" in layout:
            name = layout["image"]
            image = parameters.get(name, {}) if isinstance(name, str) else {}
            require("aspect" not in layout and image.get("type") == "material" and image.get("kind") == "image"
                    and indexed_material(image) is None, where + " image must reference a static image material and cannot appear with aspect")
    elif kind == "mask":
        object_fields(layout, {"shape", "transition"}, {"range", "angle", "inverted"}, where)
        shape_id = layout["shape"]
        shape = parameters.get(shape_id, {}) if isinstance(shape_id, str) else {}
        shape_control = shape.get("control", {})
        require(parameter["type"] == "point" and shape.get("type") == "choice"
                and shape_control.get("type") != "backdrop" and "visibleWhen" not in shape_control,
                where + " must be on a point and reference a choice with an optional unconditional picker")
        codes = {option["code"] for option in shape["options"]}
        require(bool(codes) and codes <= {0, 1, 2}, where + " shape codes must be 0 (band), 1 (radial), or 2 (linear)")
        require(len(shape["options"]) == 1 or effective_control_type(shape) == "picker",
                where + " shape with several options must have an unconditional picker")
        require(("range" in layout) == bool(codes & {0, 1}), where + " range is required for band or radial only")
        require("angle" not in layout or bool(codes & {0, 2}), where + " angle is available for band or linear only")
        if "inverted" in layout:
            invert_id = layout["inverted"]
            invert = parameters.get(invert_id, {}) if isinstance(invert_id, str) else {}
            require(invert.get("type") == "boolean" and "visibleWhen" not in invert.get("control", {}),
                    where + " inverted must reference a boolean with an optional unconditional toggle")
    elif kind == "frame":
        object_fields(layout, {"kind"}, set(), where)
        require(parameter["type"] == "number" and parameter.get("unit") == "%" and
                0 < parameter["min"] <= parameter["max"] <= 100, where + " must be on a percent parameter with 0 < min <= max <= 100")
    else:
        raise Invalid(where + " kind must be point, overlay, or frame")

    ids = []
    for field in ("scale", "angle", "range", "transition"):
        if field not in layout:
            continue
        name = layout[field]
        spec = parameters.get(name, {}) if isinstance(name, str) else {}
        control = spec.get("control", {})
        require(spec.get("type") == "number" and name != parameter["id"] and name not in ids
                and control.get("type", "slider") not in {"layout", "crop"} and "visibleWhen" not in control,
                where + f" {field} must reference a distinct numeric parameter whose control is always visible")
        ids.append(name)
        unit = spec.get("unit")
        if field == "scale":
            require(unit in (None, "%") and spec["min"] > 0, where + " scale must be a positive number or percentage")
        elif field == "angle":
            require(unit == "°", where + " angle must use degrees")
        else:
            require(unit == "%" and spec["min"] >= 0, where + f" {field} must be a nonnegative percentage")
    return {parameter["id"], *ids, *(layout[field] for field in ("shape", "inverted") if field in layout)}


class Names:
    """Require unique names across the node's parameters, programs, plans, outputs, resources, and input aliases."""

    def __init__(self):
        self.seen = {}

    def add(self, name, where):
        require(isinstance(name, str) and NAME.fullmatch(name), where + " has an invalid name: " + str(name))
        require(name not in self.seen, f"Duplicate name {name} in the node ({self.seen.get(name)} and {where})")
        self.seen[name] = where


def check_template(template, parameters, where, abi):
    require(isinstance(template, str) and len(template) <= 256, where + " text template must be at most 256 characters")
    index = 0
    while index < len(template):
        char = template[index]
        if template.startswith(("{{", "}}"), index):
            index += 2
            continue
        if char == "}":
            raise Invalid(where + " template has an unmatched }")
        if char == "{":
            end = template.find("}", index)
            require(end > index, where + " template has an unclosed placeholder")
            token = template[index + 1:end]
            if token.startswith("parameter."):
                parameter = parameters.get(token[len("parameter."):])
                require(parameter is not None and parameter["type"] == "text",
                        where + " placeholder {" + token + "} must reference a text parameter of this node")
            elif token.startswith("capture.datetime:"):
                require(len(token) > len("capture.datetime:"), where + " date placeholder is missing its format")
            elif token.startswith("capture.exif."):
                require(token[len("capture.exif."):] in EXIF_FIELDS, where + " has an unrecognized placeholder: " + token)
            else:
                require(token in ("capture.address.city", "capture.address.text", "capture.location.altitude"), where + " has an unrecognized placeholder: " + token)
            index = end + 1
            continue
        index += 1


def check_capabilities(manifest, parameters, names, where):
    capabilities = manifest.get("capabilities", [])
    require(isinstance(capabilities, list) and len(capabilities) <= 16,
            where + ".capabilities must be an array of at most 16 entries")
    declared = {}
    for index, item in enumerate(capabilities):
        place = f"{where}.capabilities[{index}]"
        require(isinstance(item, dict), place + " must be an object")
        semantic = item.get("semantic")
        require(semantic in SEMANTICS, place + " has an unrecognized semantic: " + str(semantic))
        optional = {"omitWhen", "requiredBy", "missing"}
        if semantic in ANALYZED:
            optional.add("maximumAgeMilliseconds")
        if semantic in ("face.landmarks", "face.mesh", "subject.bounds"):
            optional.add("maximumResults")
        if semantic == "depth.map":
            optional.add("depthKind")
        required = {"alias", "semantic"}
        if semantic == "face.mesh":
            required.add("topology")
        if semantic == "text.raster":
            required |= {"text", "font", "fontSize"}
            optional.add("locale")
        object_fields(item, required, optional, place)
        names.add(item["alias"], place)
        missing = item.get("missing", "omit")
        require(missing == "omit" or (missing == "bypass" and semantic not in EVENTS),
                place + " has an invalid missing policy")
        age = item.get("maximumAgeMilliseconds", 0)
        require(is_int(age) and 0 <= age <= 120_000, place + " maximumAgeMilliseconds must be 0…120000")
        results = item.get("maximumResults", 1)
        require(is_int(results) and 1 <= results <= 32, place + " maximumResults must be 1…32")
        if "omitWhen" in item:
            check_condition_map(item["omitWhen"], parameters, place, "omitWhen")
        if "requiredBy" in item:
            required_by = item["requiredBy"]
            require(isinstance(required_by, list) and bool(required_by) and len(set(required_by)) == len(required_by)
                    and set(required_by) <= set(item.get("omitWhen", {})),
                    place + " requiredBy must be a nonempty array of distinct parameters from omitWhen")
        if semantic == "face.mesh":
            require(item["topology"] == "mediapipe-478", place + " topology must be mediapipe-478")
        require(item.get("depthKind", "any") in ("metric", "any"), place + " depthKind must be metric or any")
        if semantic == "text.raster":
            check_template(item["text"], parameters, place, manifest["g4Level"])
        if semantic == "text.raster":
            font = parameters.get(item["font"])
            require(font is not None and font["type"] == "material" and font["kind"] == "font",
                    place + " font must name a font material parameter")
        if "fontSize" in item:
            size = item["fontSize"]
            require(is_number(size) and size > 0 or size in parameters and parameters[size]["type"] in ("number", "integer"),
                    place + " fontSize must be a positive number or name a numeric parameter")
        if semantic == "text.raster":
            require("locale" not in item or isinstance(item["locale"], str) and LANGUAGE.fullmatch(item["locale"]),
                    place + " has an invalid locale")
        declared[item["alias"]] = item
    return declared


def check_programs(manifest, files, parameters, names, where, *, allow_empty=False):
    programs = manifest["programs"]
    require(isinstance(programs, dict) and (programs or allow_empty),
            where + ".programs must be a nonempty object" + (" (or {} for zero-step nodes)" if allow_empty else ""))
    outputs = {}
    for name, program in programs.items():
        place = f"{where}.programs.{name}"
        names.add(name, place)
        require(isinstance(program, dict) and program.get("type") in ("wgsl", "wasm"), place + " type must be wgsl or wasm")
        if program["type"] == "wgsl":
            object_fields(program, {"type", "parameters", "entry", "source"}, set(), place)
            check_wgsl_entry(program["entry"], place)
            require(declared_file(program["source"]) and program["source"]["bytes"] > 0, place + " source must specify bytes and sha256")
            outputs[name] = []
        else:
            object_fields(program, {"type", "parameters", "file"}, {"outputs", "buffers"}, place)
            path = program["file"]
            require(isinstance(path, str) and path.endswith(".wasm") and path in files
                    and files[path].startswith(b"\x00asm\x01\x00\x00\x00"), place + " WASM file is missing or invalid: " + str(path))
            require(len(files[path]) <= 16 << 20, place + " WASM file exceeds 16 MiB: " + str(path))
            outputs[name] = program.get("outputs", [])
            require(isinstance(outputs[name], list) and len(outputs[name]) <= 64,
                    place + ".outputs must be an array of at most 64 entries")
            for output in outputs[name]:
                names.add(output, place + ".outputs")
            buffers = program.get("buffers", [])
            require(isinstance(buffers, list) and len(buffers) <= 6, place + ".buffers must have at most 6 entries")
            total = 0
            for buffer in buffers:
                object_fields(buffer, {"id", "maximumBytes"}, set(), place + ".buffers[]")
                names.add(buffer["id"], place + ".buffers")
                size = buffer["maximumBytes"]
                require(is_int(size) and size >= 16 and size % 16 == 0, place + " maximumBytes must be a positive multiple of 16")
                total += size
            require(total <= 16 << 20, place + " buffers exceed 16 MiB in total")
        require(isinstance(program["parameters"], list) and len(program["parameters"]) <= 64,
                place + ".parameters must be an array of at most 64 entries")
        for value in program["parameters"]:
            parameter = parameters.get(value)
            if parameter is not None:
                require(parameter["type"] != "text", place + " must not read text parameters")
                require(not (parameter["type"] == "material" and parameter.get("kind") == "audio"),
                        place + " must not list audio material parameters")
                require(program["type"] == "wgsl" or parameter["type"] != "material"
                        or parameter.get("runWhenUnselected") is True,
                        place + " WASM may only read the selection flag of user photo parameters with runWhenUnselected")
    return outputs


def resource_names(plan):
    return {"temp." + name for name in plan.get("temp", {})} | {"history." + name for name in plan.get("history", {})}


def check_plan(name, plan, manifest, parameters, capabilities, outputs, where, *, allow_zero_steps=False,
               conversion_inputs=None, sampled_stream=False):
    place = f"{where}.execution.{name}"
    object_fields(plan, {"steps"}, {"geometry", "outputSize", "content", "rotation", "mirror", "tileable", "prepare", "advance",
                                    "temp", "history"}, place)
    programs = manifest["programs"]
    geometry = plan.get("geometry", "preserve")
    require(geometry in ("preserve", "affine", "warp"), place + " has invalid geometry")
    require(("content" in plan) == (geometry == "affine"), place + " content is required for affine plans and forbidden otherwise")
    require(("outputSize" in plan) == (geometry == "affine"), place + " outputSize is required for affine plans and forbidden otherwise")
    require(geometry == "affine" or not {"rotation", "mirror"} & set(plan), place + " rotation and mirror are valid only on affine plans")
    card_plan = name == manifest.get("cards", {}).get("plan")
    if allow_zero_steps and not card_plan and plan.get("steps") == []:
        require(geometry == "preserve" and not ({"prepare", "advance", "temp", "history"} & set(plan)),
                place + " zero-step plan must use preserve geometry and omit prepare, advance, temp, and history")
        return {"geometry": "preserve", "wasmSteps": False, "stateful": False, "state": "[]",
                "writesHistory": False, "layouts": [], "resources": set(), "advanceInputs": [], "zeroSteps": True}
    authored = set(parameters)

    def readable_parameters(program, available, here):
        for value in programs[program]["parameters"]:
            require(value in authored or value in available, f"{here} program {program} reads an unavailable value: {value}")

    used_wasm = []
    prepared = set()
    if "prepare" in plan:
        object_fields(plan["prepare"], {"program"}, set(), place + ".prepare")
        program = plan["prepare"]["program"]
        require(programs.get(program, {}).get("type") == "wasm", place + ".prepare must use a WASM program")
        require(not programs[program].get("buffers"), place + ".prepare program must not declare buffers")
        readable_parameters(program, set(), place + ".prepare")
        used_wasm.append(program)
        prepared = set(outputs[program])
    advanced = set()
    buffers = set()
    advance_inputs = []
    state_bytes = 0
    if "advance" in plan:
        stage = plan["advance"]
        object_fields(stage, {"program"}, {"stateBytes", "inputs"}, place + ".advance")
        program = stage["program"]
        require(programs.get(program, {}).get("type") == "wasm", place + ".advance must use a WASM program")
        state_bytes = stage.get("stateBytes", 0)
        require(is_int(state_bytes) and 0 <= state_bytes <= 16 << 20, place + " stateBytes must be 0 to 16 MiB")
        advance_inputs = stage.get("inputs", [])
        require(isinstance(advance_inputs, list), place + ".advance.inputs must be an array")
        for item in advance_inputs:
            require(isinstance(item, str) and (item.startswith("history.") or item.startswith("data.")
                    and item[5:] in capabilities and capabilities[item[5:]]["semantic"] not in TEXTURED | EVENTS),
                    place + ".advance.inputs may list declared texture-free data or this plan's history only: " + str(item))
        require(len(advance_inputs) == len(set(advance_inputs)), place + ".advance.inputs must have distinct entries")
        readable_parameters(program, prepared, place + ".advance")
        used_wasm.append(program)
        advanced = set(outputs[program])
        buffers = {buffer["id"] for buffer in programs[program].get("buffers", [])}

    def count(value, label, low, high, extra=()):
        require(is_int(value) and low <= value <= high or isinstance(value, str) and value in extra,
                f"{place} {label} must be an integer in {low}…{high} or name an output of the corresponding phase")

    if "outputSize" in plan:
        size = plan["outputSize"]
        require(isinstance(size, list) and len(size) == 2, place + ".outputSize must be [width, height]")
        for value in size:
            count(value, "outputSize", 1, 16_384, prepared)
    if "content" in plan:
        content = plan["content"]
        require(isinstance(content, list) and len(content) == 4 and all(
            is_number(value) or isinstance(value, str) and value in prepared for value in content),
            place + ".content must contain four numbers or prepare output names")
    if "rotation" in plan:
        value = plan["rotation"]
        require(is_number(value) or isinstance(value, str) and value in prepared, place + ".rotation must be a number or the name of a prepare output")
    if "mirror" in plan:
        value = plan["mirror"]
        require(value in (0, 1) and is_int(value) or isinstance(value, str) and value in prepared,
                place + ".mirror must be 0, 1, or the name of a prepare output")
    temp = plan.get("temp", {})
    history = plan.get("history", {})
    require(isinstance(temp, dict) and isinstance(history, dict), place + " temp and history must be objects")
    require(len(temp) <= 32, place + " temp may have at most 32 entries")
    require(len(history) <= 8, place + " history may have at most 8 entries")
    require(not set(temp) & set(history), place + " temp and history share names: " + ", ".join(sorted(set(temp) & set(history))))
    for label, table in (("temp", temp), ("history", history)):
        for key, value in table.items():
            require(isinstance(key, str) and NAME.fullmatch(key), f"{place}.{label} contains an invalid name: {key}")
            object_fields(value, set() if label == "temp" or conversion_inputs is not None else {"size"}, {"size", "downscale", "format"},
                          f"{place}.{label}.{key}")
            require(value.get("format", "rgba16float") in FORMATS, f"{place}.{label}.{key} has an invalid format")
            require(not ("size" in value and "downscale" in value), f"{place}.{label}.{key} cannot declare size and downscale together")
            if "size" in value:
                require(isinstance(value["size"], list) and len(value["size"]) == 2, f"{place}.{label}.{key}.size must be [width, height]")
                for item in value["size"]:
                    count(item, label + ".size", 1, 16_384, prepared if label == "temp" else ())
            if "downscale" in value:
                require(label == "temp", f"{place}.history.{key} cannot declare downscale")
                count(value["downscale"], "downscale", 1, 64)
    advance_history = [item[8:] for item in advance_inputs if item.startswith("history.")]
    for key in advance_history:
        require(key in history and "size" in history[key], f"{place}.advance.inputs requires fixed-size history: {key}")
    require(sum(math.prod(history[key]["size"]) for key in advance_history) <= 131_072,
            place + ".advance.inputs reads more than 131,072 history pixels")

    def format_of(resource):
        if resource == "output":
            return "rgba16float"
        table = temp if resource.startswith("temp.") else history
        return table[resource.split(".", 1)[1]].get("format", "rgba16float")

    readable = {"input"} | resource_names(plan) | {"advance." + name for name in buffers} | {
        "data." + alias for alias in capabilities}
    readable |= conversion_inputs or set()
    steps = plan["steps"]
    require(isinstance(steps, list) and (1 <= len(steps) <= 64 or card_plan and not steps), place + " must have 1 to 64 steps")
    analyzed = set()
    wasm_steps = False
    writes_history = False
    sample_dependent = set(conversion_inputs or ()) if sampled_stream else set()
    layouts = []
    for index, step in enumerate(steps):
        here = f"{place}.steps[{index}]"
        require(isinstance(step, dict) and isinstance(step.get("program"), str) and step["program"] in programs,
                here + " references an unknown program")
        program = programs[step["program"]]
        last = index == len(steps) - 1
        available = prepared | advanced | analyzed
        if program["type"] == "wasm":
            require(conversion_inputs is None, here + " conversion plans cannot run WASM image-analysis steps")
            object_fields(step, {"program", "inputs"}, set(), here)
            require(not last, here + " must end with a GPU step that writes output")
            require(isinstance(step["inputs"], list), here + ".inputs must be an array")
            for item in step["inputs"]:
                require(isinstance(item, str) and item.startswith("temp.") and "size" in temp.get(item[5:], {}) and all(
                    is_int(value) for value in temp[item[5:]]["size"]), here + " WASM steps can read only temp resources with numeric size")
            require(sum(math.prod(temp[item[5:]]["size"]) for item in step["inputs"]) <= 1_048_576,
                    here + " WASM step reads more than 1,048,576 pixels")
            readable_parameters(step["program"], available, here)
            used_wasm.append(step["program"])
            analyzed |= set(outputs[step["program"]])
            readable |= {"analyze." + buffer["id"] for buffer in program.get("buffers", [])}
            wasm_steps = True
            continue
        object_fields(step, {"program", "inputs", "output", "reads"}, {"dispatch", "repeat"}, here)
        require(isinstance(step["inputs"], list) and all(isinstance(item, str) and item in readable for item in step["inputs"]),
                here + " inputs references an unknown resource")
        for item in step["inputs"]:
            if item.startswith("data.") and capabilities[item[5:]]["semantic"] in EVENTS:
                raise Invalid(here + " can deliver events only to advance")
        readable_parameters(step["program"], available, here)
        for param_id in program["parameters"]:
            selection = indexed_material(parameters.get(param_id, {}))
            if selection is None:
                continue
            index = selection["index"]
            if index in prepared or index in advanced:
                continue
            selector = parameters.get(index, {})
            count_items = len(selection["items"])
            if selector.get("type") == "choice":
                require(all(option["code"] < count_items for option in selector["options"]),
                        f"{here} {param_id} material items do not cover every option code of {index}")
            elif selector.get("type") == "integer":
                require(0 <= selector["min"] and selector["max"] < count_items,
                        f"{here} {param_id} material items do not cover the integer range of {index}")
            else:
                raise Invalid(f"{here} {param_id} material index must come from a choice, integer, or numeric prepare or advance result of this plan")
        output = step["output"]
        require(isinstance(output, str) and (output == "output" if last else output in resource_names(plan)),
                here + (" final step must write output" if last else " output must name this plan's temp or history"))
        if sample_dependent.intersection(step["inputs"]):
            require(not output.startswith("history."),
                    here + " timeline history cannot depend on selected samples, including via temp")
            sample_dependent.add(output)
        writes_history = writes_history or output.startswith("history.")
        reads = step["reads"]
        radius = reads.get("radius") if isinstance(reads, dict) and set(reads) == {"radius"} else None

        def radius_value(value):
            return is_int(value) and 0 <= value <= 1024 or isinstance(value, str) and value in prepared

        radius_ok = radius is not None and (
            isinstance(radius, list) and len(radius) == 2 and all(map(radius_value, radius)) or radius_value(radius))
        require(reads in ("pixel", "whole") or radius_ok, here + " has an invalid reads declaration")
        dispatch = step.get("dispatch", "pixel")
        require(dispatch in ("pixel", "row"), here + " has an invalid dispatch")
        require(dispatch != "row" or reads == "whole", here + " row dispatch requires reads: \"whole\"")
        require(not output.startswith("history.") or reads == "whole", here + " steps writing history require reads: \"whole\"")
        if "repeat" in step:
            require(output != "output", here + " cannot repeat the step that writes output")
            count(step["repeat"], "repeat", 0, 64, prepared | advanced)
        images = [item for item in step["inputs"] if item == "input" or item.startswith(("temp.", "history.", "conversion."))]
        require(not any(item.startswith("conversion.") for item in images) or step["reads"] == "whole",
                here + " conversion inputs require whole-image reads")
        data_items = [item for item in step["inputs"] if item.startswith(("data.", "advance.", "analyze."))]
        textured = ["tex" if item.startswith("data.") and capabilities[item[5:]]["semantic"] in TEXTURED else "buf"
                    for item in data_items]
        bound = tuple(capabilities[item[5:]]["semantic"] if item.startswith("data.") else "advance" for item in data_items)
        regional = [item for item in step["inputs"] if item == "input"
                    or item.startswith("temp.") and "size" not in temp[item[5:]]]
        unmapped = output.startswith("history.") or output.startswith("temp.") and "size" in temp[output[5:]]
        require(reads == "whole" or not (regional and unmapped),
                here + " requires whole-image reads because output and regional input do not have an identity, scaled, or affine mapping. Set reads: \"whole\"")
        materials = [parameters[value]["kind"] for value in program["parameters"]
                     if value in parameters and parameters[value]["type"] == "material"]
        storage = 2 + materials.count("buffer") + len(data_items)
        sampled = len(images) + sum(kind in ("image", "numericImage", "lut3d") for kind in materials) + textured.count("tex")
        require(storage <= 8, here + f" uses {storage} storage buffers, exceeding the limit of 8")
        require(sampled <= 16, here + f" uses {sampled} sampled textures, exceeding the limit of 16")
        layouts.append((step["program"], (len(images), bound, format_of(output)), dispatch, here))
    require(len(used_wasm) == len(set(used_wasm)), place + " may use each WASM program in only one phase or step")
    advance = plan.get("advance")
    stateful = state_bytes > 0 or bool(history)
    state = json.dumps([advance and [advance["program"], state_bytes, advance_inputs],
                        {key: [value.get("size"), value.get("format", "rgba16float")] for key, value in history.items()}],
                       sort_keys=True)
    return {"geometry": geometry, "wasmSteps": wasm_steps, "stateful": stateful, "state": state,
            "writesHistory": writes_history, "layouts": layouts, "resources": set(temp) | set(history),
            "advanceInputs": advance_inputs, "zeroSteps": False}


def check_audio(manifest, parameters, names, common, where):
    audio_params = {pid: param for pid, param in parameters.items()
                    if param["type"] == "material" and param["kind"] == "audio"}
    for pid, param in audio_params.items():
        require(manifest["g4Level"] >= 2, f"{where} audio material parameter {pid} requires G4 Level 2")
        selection = indexed_material(param)
        if selection is not None:
            idx = selection["index"]
            selector = parameters.get(idx)
            count_items = len(selection["items"])
            require(selector is not None and selector["type"] in ("choice", "integer"),
                    f"{where} audio indexed material {pid} index must name a choice or integer parameter")
            if selector["type"] == "choice":
                require(all(option["code"] < count_items for option in selector["options"]),
                        f"{where} {pid} audio items do not cover every option code of {idx}")
            else:
                require(0 <= selector["min"] and selector["max"] < count_items,
                        f"{where} {pid} audio items do not cover the integer range of {idx}")
    entries = manifest.get("audio")
    if entries is None:
        require(not audio_params, where + " declares audio material parameters without a top-level audio array")
        return
    require(manifest["g4Level"] >= 2, where + ".audio requires G4 Level 2")
    require(isinstance(entries, list) and 1 <= len(entries) <= AUDIO_MAX_ENTRIES,
            f"{where}.audio must be an array of 1 to {AUDIO_MAX_ENTRIES} entries")
    referenced_audio_materials = set()
    for i, entry in enumerate(entries):
        place = f"{where}.audio[{i}]"
        require(isinstance(entry, dict), place + " must be an object")
        kind = entry.get("kind")
        require(kind in ("event", "track"), place + ".kind must be event or track")
        if kind == "event":
            object_fields(entry, {"id", "kind", "material", "on"}, {"gain", "when", "pick"}, place)
            on = entry["on"]
            require(isinstance(on, list) and on and len(set(on)) == len(on) and set(on) <= AUDIO_EVENTS,
                    place + ".on must be a nonempty array of distinct values from control, capture, recordStop")
        else:
            object_fields(entry, {"id", "kind", "material"}, {"loop", "gain", "original", "when", "pick"}, place)
            require(type(entry.get("loop", True)) is bool,
                    place + " requires a boolean loop when present")
        entry_id = entry["id"]
        require(isinstance(entry_id, str) and NAME.fullmatch(entry_id), place + ".id is invalid")
        names.add(entry_id, place)
        mat_id = entry["material"]
        require(isinstance(mat_id, str) and mat_id in audio_params,
                place + ".material must reference a kind: \"audio\" parameter in the same node")
        referenced_audio_materials.add(mat_id)
        if "pick" in entry:
            pick = entry["pick"]
            require(isinstance(pick, str) and pick in AUDIO_PICKS, place + ".pick must be selected, cycle, or random")
            require(pick == "selected" or (kind == "event" and material_list(audio_params[mat_id]) is not None),
                    place + ".pick cycle and random require kind event and a material list parameter")
        if is_audio_timeline(audio_params[mat_id]):
            require(kind == "track" and "pick" not in entry and "loop" not in entry,
                    place + " referencing an audio timeline must be kind track without pick or loop")
        for field in ("gain", "original"):
            if field in entry:
                check_audio_gain(entry[field], parameters, f"{place}.{field}")
        if "when" in entry:
            check_control_condition(entry["when"], parameters, place + ".when")
    missing_audio_refs = set(audio_params) - referenced_audio_materials
    require(not missing_audio_refs,
            where + " audio material parameters are unused by audio[]: " + ", ".join(sorted(missing_audio_refs)))
    # Validate every audio file under materials/. Total duration is bounded only by the package size limit.
    for path in sorted(common):
        if not path.startswith("materials/"):
            continue
        lower = path.lower()
        if not any(lower.endswith(ext) for ext in AUDIO_EXTENSIONS):
            continue
        inspect_audio_bytes(path, common[path], f"{where} {path}")


def check_audio_gain(gain, parameters, where):
    """gain and original share one syntax: a constant in 0…1 or a binding to a number parameter."""
    if is_number(gain):
        require(0 <= gain <= 1, where + " constant must be in 0…1")
    elif isinstance(gain, dict):
        object_fields(gain, {"parameter"}, {"scale"}, where)
        gparam_id = gain["parameter"]
        gparam = parameters.get(gparam_id)
        require(isinstance(gparam_id, str) and gparam is not None and gparam["type"] == "number",
                where + ".parameter must reference a number parameter in the same node")
        unit = gparam.get("unit")
        if unit is None:
            require(0 <= gparam["min"] <= gparam["max"] <= 1,
                    where + ".parameter without unit must have range within 0…1")
        elif unit == "%":
            require(0 <= gparam["min"] <= gparam["max"] <= 100,
                    where + ".parameter with unit % must have range within 0…100")
        else:
            raise Invalid(where + ".parameter must omit unit or use unit %")
        if "scale" in gain:
            require(is_number(gain["scale"]) and 0 <= gain["scale"] <= 1,
                    where + ".scale must be a finite number in 0…1")
    else:
        raise Invalid(where + " must be a number in 0…1 or a parameter binding object")


def check_temp_flow(plan, place):
    """Share the static producer/consumer checks with the draft preview. Dynamic skips depend on frame outputs."""
    written, read, skipped = set(), set(), set()
    for index, step in enumerate(plan["steps"]):
        here = f"{place}.steps[{index}]"
        repeat = step.get("repeat", 1)
        inputs = step.get("inputs")
        require(isinstance(inputs, list) and all(isinstance(item, str) for item in inputs),
                here + ".inputs must be a list of resource names")
        for item in inputs:
            if item.startswith("temp."):
                require(item in written, here + f" reads {item} before it is written")
                # A dynamic reader may be skipped too. Check that case at execution time.
                require(item not in skipped or not is_int(repeat) or repeat == 0,
                        here + f" reads {item} but its only writer has repeat 0")
                read.add(item)
        output = step.get("output", "")
        require(isinstance(output, str), here + ".output must be a resource name")
        if output.startswith("temp."):
            require(output not in written, here + f" writes {output} again. A temp resource has one writer")
            written.add(output)
            if repeat == 0:
                skipped.add(output)
    declared = {"temp." + key for key in plan.get("temp", {})}
    require(not declared - written, place + " declares temp resources with no writer: " + ", ".join(sorted(declared - written)))
    require(not written - read, place + " writes temp resources with no later reader: " + ", ".join(sorted(written - read)))


def check_unused(manifest, parameters, capabilities, outputs, common, material_paths, label, warnings, *, variants):
    """Check manifest-level reachability of programs, plans, intermediate resources, outputs, parameters, and inputs."""
    programs, execution = manifest["programs"], manifest["execution"]
    used_programs, history_written, history_read, numeric_uses, buffer_reads = set(), set(), set(), set(), set()
    for name, plan in execution.items():
        place = f"{label}.execution.{name}"
        for stage in ("prepare", "advance"):
            if stage in plan:
                used_programs.add(plan[stage]["program"])
        plan_history_written, plan_history_read = set(), set()
        for item in plan.get("advance", {}).get("inputs", []):
            if item.startswith("history."):
                history_read.add(item)
                plan_history_read.add(item)
        numeric_uses |= {value for value in plan.get("outputSize", []) + plan.get("content", [])
                         + [plan.get("rotation"), plan.get("mirror")] if isinstance(value, str)}
        for value in plan.get("temp", {}).values():
            numeric_uses |= {item for item in value.get("size", []) if isinstance(item, str)}
        check_temp_flow(plan, place)
        for step in plan["steps"]:
            used_programs.add(step["program"])
            for item in step["inputs"]:
                if item.startswith("history."):
                    history_read.add(item)
                    plan_history_read.add(item)
                elif item.startswith("advance."):
                    buffer_reads.add(item[8:])
                elif item.startswith("analyze."):
                    buffer_reads.add(item[8:])
            output = step.get("output", "")
            if output.startswith("history."):
                history_written.add(output)
                plan_history_written.add(output)
            radius = step.get("reads", {}).get("radius") if isinstance(step.get("reads"), dict) else None
            for value in radius if isinstance(radius, list) else [radius]:
                if isinstance(value, str):
                    numeric_uses.add(value)
            if isinstance(step.get("repeat"), str):
                numeric_uses.add(step["repeat"])
        if "conversion" in manifest:
            plan_histories = {"history." + key for key in plan.get("history", {})}
            require(not plan_histories - plan_history_written,
                    place + " declares history with no writer in this plan: " + ", ".join(sorted(plan_histories - plan_history_written)))
            require(not plan_histories - plan_history_read,
                    place + " declares history with no reader in this plan: " + ", ".join(sorted(plan_histories - plan_history_read)))
    histories = {"history." + key for plan in execution.values() for key in plan.get("history", {})}
    require(not histories - history_written, label + " declares history with no writer: " + ", ".join(sorted(histories - history_written)))
    require(not histories - history_read, label + " declares history with no reader: " + ", ".join(sorted(histories - history_read)))
    phased_files = {programs[name].get("file") for name in used_programs}
    for name in timeline_programs(manifest):
        require(name not in used_programs and programs[name]["file"] not in phased_files,
                label + " timeline program cannot also run in an image phase")
        used_programs.add(name)
    require(not programs.keys() - used_programs, label + " declares programs that no plan uses: " + ", ".join(sorted(programs.keys() - used_programs)))
    used_plans = {variant["plan"] for variant in variants.values()}
    require(not execution.keys() - used_plans, label + " declares plans that no use references: " + ", ".join(sorted(execution.keys() - used_plans)))
    read_values = {value for program in programs.values() for value in program["parameters"]}
    read_values.update(selection["index"] for parameter in parameters.values()
                       if (selection := indexed_material(parameter)) is not None)
    produced = {value for values in outputs.values() for value in values}
    numeric_uses.update(manifest.get("cards", {}).get("items", {}))
    require(not produced - read_values - numeric_uses,
            label + " declares unused numeric outputs: " + ", ".join(sorted(produced - read_values - numeric_uses)))
    buffers = {buffer["id"] for program in programs.values() for buffer in program.get("buffers", [])}
    require(not buffers - buffer_reads, label + " declares advance or analyze buffers with no reader: " + ", ".join(sorted(buffers - buffer_reads)))
    used_parameters = set(read_values)
    used_parameters.update(parameter["control"]["visibleWhen"]["parameter"] for parameter in parameters.values()
                           if "visibleWhen" in parameter.get("control", {}))
    used_parameters.update(layout["circleWhen"]["parameter"] for parameter in parameters.values()
                           if "circleWhen" in (layout := parameter.get("control", {}).get("layout", {})))
    if "byParameter" in manifest.get("colorDomain", {}):
        used_parameters.add(manifest["colorDomain"]["byParameter"])
    for parameter in parameters.values():
        if "encodings" in parameter:
            used_parameters.add(parameter["encodings"]["input"])
            used_parameters.add(parameter["encodings"]["output"])
        if "collage" in parameter:
            collage = parameter["collage"]
            used_parameters.add(collage["template"])
            used_parameters.update(collage.get("photos", []))
            for slot in collage.get("slots", []):
                for field in ("source", "offset", "zoom"):
                    if field in slot:
                        used_parameters.add(slot[field])
            for field in ("aspect", "margin", "gap", "cornerRadius", "innerShadow", "angle", "background"):
                if field in collage:
                    used_parameters.add(collage[field])
    for entry in manifest.get("conversion", {}).get("inputs", {}).values():
        for output in entry.get("outputs", {}).values():
            sparse = output.get("alignment", {}).get("sparseRecoveryWhen")
            if isinstance(sparse, dict) and "parameter" in sparse:
                used_parameters.add(sparse["parameter"])
    for item in manifest.get("audio", []):
        used_parameters.add(item["material"])
        for field in ("gain", "original"):
            if isinstance(item.get(field), dict) and "parameter" in item[field]:
                used_parameters.add(item[field]["parameter"])
        if isinstance(item.get("when"), dict) and "parameter" in item["when"]:
            used_parameters.add(item["when"]["parameter"])
    for item in capabilities.values():
        used_parameters |= set(item.get("omitWhen", {}))
        if item["semantic"] == "text.raster":
            used_parameters.add(item["font"])
            if isinstance(item.get("fontSize"), str):
                used_parameters.add(item["fontSize"])
        if item["semantic"] == "text.raster":
            used_parameters |= set(re.findall(r"\{parameter\.([a-z][a-z0-9_]*)\}", item["text"].replace("{{", "")))
    require(not parameters.keys() - used_parameters,
            label + " declares parameters unused by programs, text, runtime input conditions, or controls: " + ", ".join(sorted(parameters.keys() - used_parameters)))
    enabled = {alias for variant in variants.values() for alias in variant["capabilities"]}
    require(not capabilities.keys() - enabled, label + " declares runtime inputs that no use enables: " + ", ".join(sorted(capabilities.keys() - enabled)))
    for use, variant in variants.items():
        plan = execution[variant["plan"]]
        referenced = {item[5:] for step in plan["steps"] for item in step["inputs"] if item.startswith("data.")}
        referenced |= {item[5:] for item in plan.get("advance", {}).get("inputs", []) if item.startswith("data.")}
        for alias in variant["capabilities"]:
            semantic = capabilities[alias]["semantic"]
            if semantic in EVENTS:
                require("advance" in plan, f"{label}.variants.{use} enables {alias} without an advance phase to receive events")
                if semantic in {"device.shake", "audio.onset"}:
                    require(use in {"preview", "video"} and (plan["advance"].get("stateBytes", 0) > 0 or plan.get("history")),
                            f"{label}.variants.{use} may enable {alias} only in a stateful viewfinder or video plan")
            else:
                require(alias in referenced, f"{label}.variants.{use} enables {alias} but its plan never reads it")
    seen = {}
    for path in sorted(common):
        if path.startswith("localizations/"):
            continue
        digest = sha(common[path])
        require(digest not in seen, f"{label} {path} duplicates the contents of {seen.get(digest)}")
        seen[digest] = path
    wasm_files = {program["file"] for program in programs.values() if program["type"] == "wasm"}
    stray = {path for path in common if path.startswith("programs/")} - wasm_files
    require(not stray, label + " programs/ contains files that no program references: " + ", ".join(sorted(stray)[:5]))
    referenced_paths = material_paths | wasm_files
    loose = sorted(path for path in common if path.startswith("materials/") and path not in referenced_paths)
    if loose:
        warnings.append(label + " material entries have no default parameter reference. Confirm they are for recipe selection: " + ", ".join(loose[:5])
                        + ("…" if len(loose) > 5 else ""))


def check_variant_fields(variant, use, where):
    optional = {"hdr"} if use == "photo" else set()
    object_fields(variant, {"plan", "capabilities"}, optional, where)
    if "hdr" in variant:
        highlights = variant["hdr"]
        require(isinstance(highlights, str) and highlights in ("preserve", "discard"),
                where + ".hdr must be preserve or discard")


MEDIA_KINDS = {"photo", "video", "motionPhoto"}
PORT_ID = re.compile(r"[a-z][a-zA-Z0-9_]{0,63}")


def timeline_programs(manifest):
    return {output["timeline"] for entry in manifest.get("conversion", {}).get("inputs", {}).values()
            for output in entry["outputs"].values() if "timeline" in output}


def conversion_sources(manifest, label):
    conversion = manifest["conversion"]
    object_fields(conversion, {"inputs"}, set(), label)
    sources = conversion["inputs"]
    object_fields(sources, set(), MEDIA_KINDS, label + ".inputs")
    require(sources, label + ".inputs must declare a source")
    resolved = {}
    for source, entry in sources.items():
        object_fields(entry, {"outputs"}, set(), label + "." + source)
        outputs = entry["outputs"]
        require(isinstance(outputs, dict) and outputs and all(PORT_ID.fullmatch(key) for key in outputs),
                label + "." + source + " requires named output ports")
        resolved[source] = outputs
    return resolved


def conversion_plans(manifest, label, parameters=None):
    slots_by_plan, variants, tracks = {}, {}, set()
    sampled_stream_plans = set()
    timeline_tracks = set()
    if parameters is not None:
        timeline_tracks = {
            entry["id"]
            for entry in manifest.get("audio", [])
            if entry.get("material") in parameters and is_audio_timeline(parameters[entry["material"]])
        }
    for source, outputs in conversion_sources(manifest, label).items():
        for port, output in outputs.items():
            place = f"{label}.definition.inputs.{source}.outputs.{port}"
            require(isinstance(output, dict), place + " must be an object")
            media = output.get("media")
            require(isinstance(media, str) and media in MEDIA_KINDS and isinstance(output.get("title"), str)
                    and output["title"].strip(), place + " requires a media type and localized title")
            if "from" in output:
                object_fields(output, {"title", "media", "from"}, set(), place)
                require(output["from"] == "input" and source == media, place + " requires a same-media input")
                continue
            optional = {"runtimeInputs", "secondary"}
            if media == "photo":
                optional.add("stillSeconds" if source == "photo" else "samples")
                if source != "photo":
                    optional.add("alignment")
            else:
                optional.add("audioTracks")
                if media == "video" and source != "photo":
                    optional.add("timeline")
                if source == "photo":
                    optional.update(("durationSeconds", "fps"))
                elif media == "motionPhoto":
                    optional.add("durationSeconds")
                if media == "motionPhoto":
                    optional.add("keyFrameSeconds")
            object_fields(output, {"title", "media", "plan"}, optional, place)
            plan = output["plan"]
            require(isinstance(plan, str) and plan in manifest["execution"], place + " references an unknown plan")
            execution = manifest["execution"][plan]
            require(isinstance(execution, dict), place + " requires an execution plan object")
            carries_timeline = "advance" in execution or bool(execution.get("history"))
            if "timeline" in output:
                name = output["timeline"]
                require(isinstance(name, str) and not carries_timeline, place + " requires a stateless timeline plan")
                program = manifest["programs"].get(name)
                require(isinstance(program, dict) and program.get("type") == "wasm"
                        and "outputs" not in program and "buffers" not in program
                        and isinstance(program.get("parameters"), list)
                        and all(isinstance(p, str) and p in {v["id"] for v in manifest["parameters"]} for p in program["parameters"]),
                        place + " requires a dedicated timeline WASM program with author parameters only")
            sampled_stream = "samples" in output and carries_timeline
            if sampled_stream:
                sampled_stream_plans.add(plan)
            if "secondary" in output:
                require(output["secondary"] == "reference" and "samples" not in output,
                        place + " requires a single same-source reference")
            if "alignment" in output:
                alignment = output["alignment"]
                object_fields(alignment, {"reference"}, {"sparseRecoveryWhen"}, place + ".alignment")
                require(alignment["reference"] == "first" and ("samples" not in output or sampled_stream), place + " alignment requires a continuous stream")
                if "sparseRecoveryWhen" in alignment:
                    check_control_condition(alignment["sparseRecoveryWhen"], {p["id"]: p for p in manifest["parameters"]}, place + ".alignment.sparseRecoveryWhen")
            count = output.get("samples", 2 if "secondary" in output else 1)
            if "samples" in output:
                require(is_int(count) and 2 <= count <= 9, place + ".samples must be an integer in 2…9")
            duration = output.get("durationSeconds")
            if "durationSeconds" in output or source == "photo" and media != "photo":
                require(is_number(duration) and 0.5 <= duration <= 60, place + " requires a duration in 0.5…60 seconds")
            if "fps" in output:
                require(is_int(output["fps"]) and 1 <= output["fps"] <= 60, place + ".fps must be an integer in 1…60")
            for time in ("stillSeconds", "keyFrameSeconds"):
                if time in output:
                    require(is_number(output[time]) and 0 <= output[time] <= (duration or 60), place + " invalid " + time)
            for name in ("audioTracks", "runtimeInputs"):
                if name in output:
                    items = output[name]
                    require(isinstance(items, list) and all(isinstance(i, str) for i in items)
                            and len(items) == len(set(items)), place + "." + name + " requires distinct names")
            tracks.update(output.get("audioTracks", []))
            if media == "motionPhoto" and timeline_tracks:
                bad_timeline = sorted(set(output.get("audioTracks", [])) & timeline_tracks)
                require(not bad_timeline,
                        place + ".audioTracks cannot reference an audio timeline track on a motionPhoto output: "
                        + ", ".join(bad_timeline))
            if source == "photo":
                require(not {"advance", "history"}.intersection(execution),
                        place + " a still input cannot carry timeline state")
            if source != "photo" and media != "photo" and "secondary" in output:
                require(manifest["execution"][plan].get("geometry", "preserve") != "affine",
                        place + " a comparison requires a matching output canvas")
            last_slot = count if sampled_stream else count - 1
            slots = {f"conversion.{i}" for i in range(1, last_slot + 1)}
            slots_by_plan[plan] = slots_by_plan.get(plan, slots) & slots
            variants[f"conversion.{source}.{port}"] = {"plan": plan, "capabilities": output.get("runtimeInputs", [])}
    require(all(entry["kind"] == "track" for entry in manifest.get("audio", []))
            and tracks == {entry["id"] for entry in manifest.get("audio", [])},
            label + " conversion audio must contain the tracks selected by outputs")
    require(set(slots_by_plan) == set(manifest["execution"]), label + " has an unused conversion plan")
    return slots_by_plan, variants, sampled_stream_plans


def imaging_manifest(manifest, label):
    """Validate author fields before resolving image routes for the execution checker."""
    required = {"type", "g4Level", "id", "version", "kind", "definition", "category", "author",
                "defaultLanguage", "title", "description", "localizations", "parameters", "cover", "license", "files"}
    optional = {"derivedFrom", "runtimeInputs", "execution", "programs", "inputPlane", "colorDomain", "bypassWhen"}
    object_fields(manifest, required, optional, label)
    require(is_int(manifest["g4Level"]) and manifest["g4Level"] == 2, label + " requires G4 Level 2")
    role = manifest["kind"]
    definition = manifest["definition"]
    result = {key: value for key, value in manifest.items() if key not in {"kind", "definition", "runtimeInputs"}}
    if "runtimeInputs" in manifest:
        result["capabilities"] = manifest["runtimeInputs"]
    require(isinstance(definition, dict) and definition, label + ".definition must be a nonempty object")
    # Link the layout to its first offset for execution, independently of the optional editor.
    require(isinstance(manifest["parameters"], list) and all(isinstance(p, dict) and "collage" not in p
            for p in manifest["parameters"]), label + " invalid parameters")
    result["parameters"] = [dict(p) for p in manifest["parameters"]]
    if "collage" in definition:
        layout = definition["collage"]
        require(isinstance(layout, dict) and "settings" not in layout and isinstance(layout.get("slots"), list)
                and layout["slots"] and isinstance(layout["slots"][0], dict), label + " invalid definition.collage")
        owners = [p for p in result["parameters"] if p.get("id") == layout["slots"][0].get("offset")]
        require(len(owners) == 1 and owners[0].get("type") == "point", label + " invalid first collage offset")
        owners[0]["collage"] = dict(layout)
    for p in result["parameters"]:
        control = p.get("control", {})
        require(isinstance(control, dict) and control.get("type") != "audioTimeline", label + " invalid control")
        if control.get("type") == "collage":
            require("collage" in p, label + " collage control must edit the first offset")
            if "settings" in control:
                p["collage"]["settings"] = control["settings"]
    if role == "processing":
        object_fields(definition, set(), {"variants", "audio", "collage"}, label + ".definition")
        require("variants" in definition or "audio" in definition,
                label + ".definition must declare variants or audio")
        require("collage" not in definition or "variants" in definition,
                label + ".definition.collage requires variants on a processing node")
    elif role == "conversion":
        object_fields(definition, {"inputs"}, {"audio", "collage"}, label + ".definition")
        require(not ({"inputPlane", "bypassWhen"} & manifest.keys()), label + " invalid conversion field")
        result["conversion"] = {"inputs": definition["inputs"]}
        declarations = manifest.get("runtimeInputs", [])
        require(isinstance(declarations, list) and all(isinstance(item, dict)
                and item.get("semantic") == "capture.datetime" and item.get("missing", "omit") == "omit"
                and "omitWhen" not in item for item in declarations),
                label + " conversion inputs require capture.datetime with missing: omit and no omitWhen")
    elif role == "assist":
        object_fields(definition, set(), {"overlay", "audio"}, label + ".definition")
        require(not ({"inputPlane", "colorDomain", "bypassWhen"} & manifest.keys()),
                label + " assist cannot declare image processing fields")
        if "overlay" in definition:
            result["captureAssist"] = "poseGuide"
            result["poseGuide"] = definition["overlay"]
    else:
        raise Invalid(label + " has an unsupported node kind")
    if "audio" in definition:
        audio = definition["audio"]
        require(isinstance(audio, list) and audio and all(isinstance(entry, dict) for entry in audio),
                label + ".definition.audio must contain audio entries")
        if role == "assist":
            require(all(item.get("kind") == "event" for item in audio), label + " assist audio must use events")
        elif "variants" not in definition:
            require(any(item.get("kind") == "track" for item in audio), label + " audio processing requires a track")
        result["audio"] = audio
    if role == "conversion":
        if "programs" in manifest or "execution" in manifest:
            require(isinstance(manifest.get("programs"), dict) and bool(manifest.get("programs"))
                    and isinstance(manifest.get("execution"), dict) and bool(manifest.get("execution")),
                    label + " conversion node with programs or execution must declare both as nonempty objects")
        else:
            require(not ({"runtimeInputs", "colorDomain"} & manifest.keys()),
                    label + " pass-through conversion node must omit programs, execution, runtimeInputs, and colorDomain")
        result.setdefault("execution", {})
        result.setdefault("programs", {})
        return result
    if "variants" in definition:
        variants = definition["variants"]
        object_fields(variants, {"preview", "photo", "video"}, set(), label + ".definition.variants")
        result["variants"] = {}
        for use, variant in variants.items():
            place = f"{label}.definition.variants.{use}"
            object_fields(variant, {"plan"}, {"runtimeInputs"} | ({"hdr"} if use == "photo" else set()), place)
            result["variants"][use] = {"plan": variant["plan"], "capabilities": variant.get("runtimeInputs", []),
                                       **({"hdr": variant["hdr"]} if "hdr" in variant else {})}
        require("programs" in manifest and "execution" in manifest, label + " image variants require programs and execution")
    else:
        require(not ({"programs", "execution", "runtimeInputs"} & manifest.keys()),
                label + " a host-presented node must omit unused program, plan and input declarations")
        result["programs"] = {}
        result["execution"] = {"passthrough": {"steps": []}}
        result["variants"] = {use: {"plan": "passthrough", "capabilities": []} for use in ("preview", "photo", "video")}
    return result


def check_node(files, where="Node", label="manifest.json", *, official=False, third_party=False):
    """Validate a node directory with the path prefix removed. Return its report and parameter definitions.

        External nodes use their own IDs and ship WGSL under shaders/. Warn that the app ignores their builds/.
        The built-in node workflow validates the platform builds."""
    for path in files:
        check_path(path, PATH_LIMITS["node"])
    require(MANIFEST in files, where + " is missing manifest.json")
    raw_manifest = files[MANIFEST]
    manifest = read_json(raw_manifest, label)
    check_level(manifest, label)
    role = manifest.get("kind")
    manifest = imaging_manifest(manifest, label)
    required = {"type", "g4Level", "id", "version", "category", "author", "defaultLanguage", "title",
                "description", "localizations", "parameters", "programs", "execution", "cover",
                "license", "files"}
    object_fields(manifest, required, {"derivedFrom", "capabilities", "bypassWhen", "inputPlane",
                                       "colorDomain", "audio", "cards", "captureAssist", "poseGuide", "variants", "conversion"}, label)
    require(manifest["type"] == TYPES["node"], label + " type must be ai.oude.node")
    require(not third_party or manifest["g4Level"] == 2, label + " importing a node requires G4 Level 2")
    check_identity("node", manifest["id"], manifest["version"], label)
    require(not third_party or not (manifest["id"] + ".").startswith(OFFICIAL_PREFIX),
            f"{label} ID {manifest['id']} uses the built-in node prefix {OFFICIAL_PREFIX}. The app rejects the package. "
            "Use your own node ID")
    check_author(manifest["author"], label)
    if "derivedFrom" in manifest:
        check_derived(manifest["derivedFrom"], "node", label, manifest["id"])
    warnings = []
    category = manifest["category"]
    require(isinstance(category, str), label + " category must be a string")
    require(category != "optics", f"{label} uses the retired category optics. Choose an active node category")
    if category == "audio":
        warnings.append(f"{label} uses the legacy category audio. Use info for new soundtracks and sound effects")
    elif category not in NODE_CATEGORIES:
        warnings.append(f"{label} uses an unrecognized category {category}. The app displays it as other")

    common = {path: data for path, data in files.items()
              if path != MANIFEST and not path.startswith("builds/")}
    check_file_table(manifest["files"], common, label)
    allowed = ("programs/", "shaders/", "materials/", "localizations/", "licenses/")
    require(all(path == COVER or path.startswith(allowed) for path in common),
            label + " contains files outside the release directories: " + ", ".join(sorted(
                path for path in common if path != COVER and not path.startswith(allowed))[:5]))
    # Each GPU program ships its complete WGSL in shaders/<program>.wgsl. Keep other source files outside the package.
    wgsl_programs = {name: program for name, program in manifest["programs"].items()
                     if isinstance(program, dict) and program.get("type") == "wgsl"}
    shaders = {path for path in common if path.startswith("shaders/")}
    expected_shaders = {f"shaders/{name}.wgsl" for name in wgsl_programs}
    require(shaders <= expected_shaders, label + " shaders/ may contain only <program>.wgsl for declared GPU programs: "
            + ", ".join(sorted(shaders - expected_shaders)[:5]))
    require((not shaders and not third_party) or shaders == expected_shaders,
            label + " shaders/ must include all GPU programs for compilation on import: "
            + ", ".join(sorted(expected_shaders - shaders)[:5]))
    for name, program in wgsl_programs.items():
        path = f"shaders/{name}.wgsl"
        if path in common:
            require(len(common[path]) == program["source"]["bytes"] and sha(common[path]) == program["source"]["sha256"],
                    f"{label} {path} byte count or SHA-256 disagrees with programs.{name}.source")
    require(not any(path.endswith((".metal", ".c", ".cpp", ".rs", ".swift"))
                    or (path.endswith(".wgsl") and path not in shaders) for path in common),
            label + " must have no source files outside shaders/")
    require(manifest["cover"] == COVER, label + " cover must be media/cover.jpg")
    check_cover(common, label, (640, 480), warnings)
    require(isinstance(manifest["license"], str) and manifest["license"].startswith("licenses/")
            and manifest["license"] in common, label + " license must name a file in the package's licenses/")

    names = Names()
    require(isinstance(manifest["parameters"], list) and len(manifest["parameters"]) <= 64,
            label + ".parameters must be an array of at most 64 entries")
    parameters = {}
    material_paths = set()
    references = MaterialReferences()
    for index, parameter in enumerate(manifest["parameters"]):
        paths = check_parameter(parameter, f"{label}.parameters[{index}]", names)
        missing = paths - common.keys()
        require(not missing, f"{label}.parameters[{index}] references materials absent from the package: " + ", ".join(sorted(missing)[:5]))
        material_paths.update(paths)
        if parameter["type"] == "material" and parameter["kind"] == "lut3d":
            for value in (parameter["default"], *parameter.get("included", ())):
                references.add("lut3d", value, node_default=True)
        parameters[parameter["id"]] = parameter
        require(not is_system_font(parameter.get("default")) or manifest["g4Level"] >= 2,
                f"{label}.parameters[{index}] system font default requires G4 Level 2")
        require(material_list(parameter) is None or manifest["g4Level"] >= 2,
                f"{label}.parameters[{index}] material list requires G4 Level 2")
        require("sources" not in parameter or manifest["g4Level"] == 2,
                f"{label}.parameters[{index}] material sources require G4 Level 2")
        media = parameter.get("media")
        require(media is None or manifest["g4Level"] == 2, f"{label}.parameters[{index}] media requires G4 Level 2")
        require(role == "processing" or media not in ("motionPhoto", "video"),
                f"{label}.parameters[{index}] dynamic materials require an imaging node")
    references.check_luts(common)
    keys = {manifest["title"], manifest["description"]}
    for item in manifest.get("cards", {}).get("items", {}).values():
        keys.update(item.values())
    if "conversion" in manifest:
        for outputs in conversion_sources(manifest, label).values():
            for output in outputs.values():
                require(isinstance(output, dict) and isinstance(output.get("title"), str), label + " invalid output title")
                keys.add(output["title"])
    require(("captureAssist" in manifest) == ("poseGuide" in manifest),
            label + " poseGuide and captureAssist must appear together")
    if "poseGuide" in manifest:
        guide = manifest["poseGuide"]
        object_fields(guide, {"items"}, {"opacity"}, label + ".poseGuide")
        require(type(guide.get("opacity", 65)) is int and 0 <= guide.get("opacity", 65) <= 100
                and isinstance(guide["items"], list) and 1 <= len(guide["items"]) <= 64,
                label + " poseGuide needs 1–64 images and an integer opacity from 0 to 100")
        paths = set()
        for item in guide["items"]:
            object_fields(item, {"title", "image"}, set(), label + ".poseGuide.items")
            path = item["image"]
            require(isinstance(item["title"], str) and item["title"].strip() and isinstance(path, str)
                    and path.startswith("materials/") and path.endswith(".png") and path in common and path not in paths,
                    label + " each pose must reference a distinct bundled PNG and a title key")
            data = common[path]
            require(33 <= len(data) <= 4 << 20 and data[:16] == b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
                    and all(1 <= n <= 2048 for n in struct.unpack(">II", data[16:24]))
                    and data[24:26] == b"\x08\x06", label + " pose images must be 8-bit RGBA PNGs up to 2048px and 4 MiB")
            check_static_png_chunks(data, label + " pose image")
            paths.add(path)
            keys.add(item["title"])
        require(sum(len(common[p]) for p in paths) <= 16 << 20, label + " pose images exceed 16 MiB")
        material_paths.update(paths)
    check_adjustment_controls(parameters, manifest["g4Level"], label)
    material_paths.update(check_option_thumbnails(parameters, manifest["g4Level"], common, label))
    collage_managed = set()
    backdrop_managed = set()
    layout_managed = set()
    crop_managed = set()
    for parameter in manifest["parameters"]:
        control = parameter.get("control", {})
        keys.update(control[field] for field in ("title", "description", "group") if field in control)
        keys.update(control.get("unselectedPhoto", {}).values())
        keys.update(option["title"] for option in parameter.get("options", []))
        keys.update(item["title"] for item in parameter.get("included", []))
        if material_list(parameter) is not None:
            keys.update(item["title"] for item in parameter["default"]["items"])
        if "control" in parameter and control["type"] not in KNOWN_CONTROLS:
            warnings.append(f"{label} parameter {parameter['id']} uses an unrecognized control {control['type']}. The app uses the default control for its type")
        if control.get("type") == "crop":
            own = check_crop_control(parameter, parameters, f"{label} crop control for {parameter['id']}")
            require(crop_managed.isdisjoint(own) and layout_managed.isdisjoint(own),
                    f"{label} crop and layout controls cannot share parameters")
            crop_managed |= own
        if effective_control_type(parameter) in ("layout", "mask"):
            own = check_layout_control(parameter, parameters, f"{label} {control['type']} control for {parameter['id']}", manifest["g4Level"])
            require(crop_managed.isdisjoint(own) and layout_managed.isdisjoint(own),
                    f"{label} crop and layout controls cannot share parameters")
            layout_managed |= own
        if "collage" in parameter:
            require(manifest["g4Level"] >= 2, f"{label} collage control for {parameter['id']} requires G4 Level 2")
            require(isinstance(parameter["collage"], dict)
                    and ("photos" not in parameter["collage"]) == ("conversion" in manifest),
                    f"{label} collage control for {parameter['id']} omits photos exactly on conversion nodes")
            own = check_collage_control(parameter, parameters, f"{label} collage control for {parameter['id']}")
            require(collage_managed.isdisjoint(own), f"{label} multiple collage controls cannot share managed parameters")
            collage_managed |= own
        if control.get("type") == "backdrop":
            require(manifest["g4Level"] >= 2, f"{label} backdrop control for {parameter['id']} requires G4 Level 2")
            own = check_backdrop_control(parameter, parameters, f"{label} backdrop control for {parameter['id']}")
            require(backdrop_managed.isdisjoint(own), f"{label} multiple backdrop controls cannot share managed parameters")
            backdrop_managed |= own
        if "visibleWhen" in control:
            condition = control["visibleWhen"]
            require(isinstance(condition, dict), label + " visibleWhen must be an object")
            path = {parameter["id"]}
            while condition is not None:
                where = f"{label} visibility condition for {parameter['id']}"
                check_control_condition(condition, parameters, where, allows_boolean=manifest["g4Level"] >= 2,
                                        allows_nested=manifest["g4Level"] >= 2)
                parent = condition["parameter"]
                require(parent not in path and len(path) < 3, where + " must be acyclic and at most three levels deep")
                path.add(parent)
                condition = parameters[parent]["control"].get("visibleWhen")
        if "encodings" in parameter:
            check_lut_encodings(parameter, parameters, f"{label} LUT encoding for {parameter['id']}")
    layout_images = {parameter["control"]["layout"].get("image") for parameter in manifest["parameters"]
                     if parameter.get("control", {}).get("type") == "layout"
                     and isinstance(parameter["control"].get("layout"), dict)}
    # 拼图可引用背景控件；裁剪、布局与二者之间不得共享参数，否则两个编辑页互相覆盖。
    require((crop_managed | layout_managed).isdisjoint(collage_managed | backdrop_managed),
            f"{label} crop and layout controls cannot share parameters with collage or backdrop controls")
    require(manifest.get("inputPlane") != "sensor" or not (crop_managed or layout_managed or collage_managed),
            f"{label} nodes with inputPlane: sensor cannot use crop, layout, or collage controls")
    composite_managed = collage_managed | backdrop_managed | layout_managed | layout_images
    listed = sorted(name for name in composite_managed if name in parameters and material_list(parameters[name]) is not None)
    require(not listed, f"{label} material lists cannot be managed by collage, backdrop, or layout controls: " + ", ".join(listed))
    check_localizations(manifest, common, keys, label, official=official)
    capabilities = check_capabilities(manifest, parameters, names, label)
    check_audio(manifest, parameters, names, common, label)
    execution = manifest["execution"]
    require(isinstance(execution, dict) and (execution or "conversion" in manifest), label + ".execution must declare plans")
    is_conversion = "conversion" in manifest
    if is_conversion:
        conversion_inputs, variants, sampled_stream_plans = conversion_plans(manifest, label, parameters)
        for parameter in parameters.values():
            if "collage" in parameter:
                count = len(parameter["collage"]["slots"])
                has_samples_output = False
                for source, outputs in conversion_sources(manifest, label).items():
                    for port, output in outputs.items():
                        if "samples" in output:
                            has_samples_output = True
                            require(output["samples"] == count,
                                    f"{label} conversion output {source}.{port} samples must equal the collage slot count")
                require(has_samples_output,
                        f"{label} conversion node with collage definition must declare at least one samples output")
        for parameter in parameters.values():
            if parameter["type"] == "material" and parameter["kind"] == "image" and "control" in parameter:
                require(parameter.get("runWhenUnselected") is True,
                        f"{label} conversion photo material {parameter['id']} requires runWhenUnselected: true")
    else:
        conversion_inputs, variants, sampled_stream_plans = {}, manifest.get("variants"), set()
        object_fields(variants, {"preview", "photo", "video"}, set(), label + ".variants")
    zero_step_flags = [isinstance(p, dict) and p.get("steps") == [] for p in execution.values()]
    if "captureAssist" in manifest:
        require(manifest["g4Level"] == 2 and manifest["captureAssist"] == "poseGuide"
                and all(zero_step_flags) and "conversion" not in manifest and ("cards" in manifest or "capabilities" not in manifest)
                and all(item["kind"] == "event" for item in manifest.get("audio", [])),
                label + " captureAssist requires a standalone G4 Level 2 poseGuide node with no parameters or image steps")
    is_zero_step = "cards" not in manifest and not is_conversion and (bool(manifest.get("audio")) or "captureAssist" in manifest) and all(zero_step_flags)
    is_card = "cards" in manifest
    if any(zero_step_flags) and not is_card:
        require(is_zero_step, label + " zero-step plans require audio or captureAssist and cannot be mixed with image-step plans")
        require(manifest.get("programs") == {}, label + " zero-step node must set programs to {}")
    outputs = check_programs(manifest, common, parameters, names, label, allow_empty=is_zero_step or (is_conversion and not execution))
    produced = {value for values in outputs.values() for value in values}
    for name, program in manifest["programs"].items():
        for value in program["parameters"]:
            require(value in parameters or value in produced, f"{label}.programs.{name} reads an unknown parameter or output: {value}")

    plans = {}
    for name, plan in execution.items():
        names.add(name, f"{label}.execution.{name}")
        plans[name] = check_plan(name, plan, manifest, parameters, capabilities, outputs, label,
                                 allow_zero_steps=is_zero_step or is_card, conversion_inputs=conversion_inputs.get(name),
                                 sampled_stream=name in sampled_stream_plans)
        if "tileable" in plan:
            require(isinstance(plan["tileable"], bool), f"{label}.execution.{name}.tileable must be a boolean")
            require(manifest["g4Level"] == 2 and role == "processing" and isinstance(variants["photo"], dict)
                    and variants["photo"].get("plan") == name and plans[name]["geometry"] == "preserve"
                    and "advance" not in plan and "history" not in plan and plan["steps"] and not plans[name]["wasmSteps"],
                    f"{label}.execution.{name}.tileable requires a preserve processing photo plan with GPU steps only "
                    "and no advance or history")
    for use, variant in variants.items():
        place = f"{label}.variants.{use}"
        check_variant_fields(variant, use, place)
        require(variant["plan"] in execution, place + " references an unknown plan")
        enabled = variant["capabilities"]
        require(isinstance(enabled, list) and set(enabled) <= capabilities.keys() and len(set(enabled)) == len(enabled),
                place + " capabilities must contain declared aliases")
        plan = execution[variant["plan"]]
        referenced = {item[5:] for step in plan["steps"] for item in step.get("inputs", []) if item.startswith("data.")}
        referenced |= {item[5:] for item in plan.get("advance", {}).get("inputs", []) if item.startswith("data.")}
        require(referenced <= set(enabled), place + " does not enable runtime inputs referenced by the plan: " + ", ".join(sorted(referenced - set(enabled))))
        require(use == "photo" or not plans[variant["plan"]]["wasmSteps"], place + " uses a WASM step outside the photo plan")
        for alias in enabled:
            require(capabilities[alias].get("missing", "omit") != "bypass" or plans[variant["plan"]]["geometry"] == "preserve",
                    place + f" enables {alias} with bypass, which requires a preserve plan")
        if use == "photo" and any(capabilities[alias]["semantic"] == "image.headroom" for alias in enabled) \
                and variant.get("hdr") != "preserve":
            warnings.append(place + " enables image.headroom without hdr: preserve. The HDR photo candidate pass will not run")
        if use == "photo" and variant.get("hdr") == "preserve" and (plan.get("history") or "advance" in plan):
            warnings.append(place + " declares hdr: preserve on a plan with history or advance. The app delivers such photos as SDR")
    require(is_conversion or not plans[variants["photo"]["plan"]]["writesHistory"], label + " photo plan must not write history")
    for resource in set().union(*(plan["resources"] for plan in plans.values())):
        require(resource not in names.seen, f"{label} temp or history name duplicates another name in the node: {resource}")
    layouts, dispatches = {}, {}
    for plan in plans.values():
        for program, layout, dispatch, here in plan["layouts"]:
            require(layouts.setdefault(program, layout) == layout,
                    f"{here} program {program} has a different binding layout in another step (image count, data or advance bindings, or output format)")
            dispatches.setdefault(program, set()).add(dispatch)
    for name, program in wgsl_programs.items():
        path = f"shaders/{name}.wgsl"
        if path in common:
            expected_format = layouts[name][2] if name in layouts else None
            check_wgsl_source(common[path], program["entry"], expected_format,
                              dispatches.get(name, set()), f"{label}: {path}")
    used = [plans[variant["plan"]] for variant in variants.values()]
    require(is_conversion or len({plan["geometry"] for plan in used}) == 1,
            label + " ordinary imaging plans for each use must share the same geometry")
    # A sensor-plane plan retains input dimensions and cannot use affine geometry.
    plane = manifest.get("inputPlane", "upright")
    require(plane in ("upright", "sensor"), label + " inputPlane must be upright or sensor")
    require(plane == "upright" or all(plan["geometry"] != "affine" for plan in used),
            label + " cannot use affine geometry with inputPlane: sensor")
    if not is_card and not is_conversion and any(plan["stateful"] for plan in used):
        require(len({plan["state"] for plan in used}) == 1,
                label + " stateful node plans must share advance and history declarations")
    if is_zero_step:
        require(plane == "upright", label + " zero-step node cannot use inputPlane: sensor")
        require("bypassWhen" not in manifest, label + " zero-step node must omit bypassWhen")
        require(variants["photo"].get("hdr") in (None, "preserve"),
                label + " zero-step node variants.photo.hdr must be omitted or preserve")
        if "colorDomain" in manifest:
            require(manifest["colorDomain"] == {"input": "any", "output": "preserve"},
                    label + " zero-step node colorDomain must be omitted or {input: any, output: preserve}")
    if "bypassWhen" in manifest:
        # Pass-through promises that the listed values leave the image unchanged.
        check_condition_map(manifest["bypassWhen"], parameters, label, "bypassWhen")
        require(not any(plan["stateful"] for plan in plans.values()),
                label + " bypassWhen is valid only on stateless nodes")
        bypass = manifest["bypassWhen"]
        for index, item in enumerate(manifest.get("capabilities", [])):
            omitted = item.get("omitWhen", {})
            require(all(omitted[name] == value and isinstance(omitted[name], bool) == isinstance(value, bool)
                        for name, value in bypass.items() if name in omitted),
                    f"{label}.capabilities[{index}] omitWhen must use the same values as bypassWhen")
    if "colorDomain" in manifest:
        require(not (is_conversion and not execution),
                label + " pass-through conversion node must omit colorDomain")
        check_color_domain(manifest["colorDomain"], parameters, label + ".colorDomain")
    else:
        check_lut_encodings_domain_agreement(manifest, parameters, label)
    check_unused(manifest, parameters, capabilities, outputs, common, material_paths, label, warnings, variants=variants)
    required = {}
    for plan_name, plan in execution.items():
        plan_has_events = any(
            capabilities[alias]["semantic"] in EVENTS
            for variant in variants.values()
            if variant["plan"] == plan_name
            for alias in variant["capabilities"]
        )
        stages = [("prepare", plan.get("prepare", {}).get("program"))]
        if "advance" in plan:
            stages.append(("advance", plan["advance"]["program"]))
        stages += [("analyze", step["program"]) for step in plan["steps"]
                   if manifest["programs"][step["program"]]["type"] == "wasm"]
        for stage, program in stages:
            if program is None:
                continue
            definition = manifest["programs"][program]
            names_needed = required.setdefault(program, set())
            names_needed |= {stage, "frame_ptr", "params_ptr"} | ({"output_ptr"} if definition.get("outputs") else set())
            if stage == "advance":
                names_needed |= {"state_ptr"} if plan["advance"].get("stateBytes", 0) > 0 else set()
                names_needed |= {"data_ptr"} if plan["advance"].get("inputs") else set()
                names_needed |= {"events_ptr"} if plan_has_events else set()
                names_needed |= {"buffer_ptr"} if definition.get("buffers") else set()
            if stage == "analyze":
                names_needed.add("input_ptr")
                names_needed |= {"buffer_ptr"} if definition.get("buffers") else set()
    for program in timeline_programs(manifest):
        required[program] = {"params_ptr", "timeline_ptr", "map_timeline"}
    for program, names_needed in required.items():
        check_wasm(common[manifest["programs"][program]["file"]], names_needed, f"{label}.programs.{program}")

    package = sha(raw_manifest)
    builds = {}
    gpu = {name for name, program in manifest["programs"].items() if program["type"] == "wgsl"}
    targets = sorted({path.split("/")[1] for path in files if path.startswith("builds/")})
    require(not targets or bool(gpu), label + " must omit builds/ when it declares no GPU programs")
    for target in targets:
        builds[target] = check_build(files, target, package, gpu, label, dispatches, warnings, manifest["g4Level"])
    if third_party and targets:
        warnings.append(f"{label} includes builds/ ({', '.join(targets)}). The app validates platform builds, then "
                        "compiles shaders/ at import. Remove builds/ to reduce package size")
    if not third_party and gpu and not shaders and not builds:
        warnings.append(f"{label} has neither shaders/ nor a supported platform build. The app cannot run it")
    return {"kind": "node", "nodeKind": role, "id": manifest["id"], "version": manifest["version"], "g4Level": manifest["g4Level"],
            "digest": package, "shaders": bool(shaders), "builds": builds, "hasGpuPrograms": bool(gpu),
            "warnings": warnings}, manifest, parameters


def listed_build_files(files, root, build, place):
    """For unrecognized targets or newer build.json versions, check the file inventory only."""
    programs = build.get("programs") if isinstance(build, dict) else None
    require(isinstance(programs, dict) and all(isinstance(entry, dict) and isinstance(entry.get("file"), str)
                                               for entry in programs.values()), place + " build.json has no readable file inventory")
    listed = {entry["file"] for entry in programs.values()} | {root + "build.json"}
    present = {path for path in files if path.startswith(root)}
    require(listed == present and len(listed) == len(programs) + 1,
            place + " build.json inventory disagrees with the directory contents")
    for entry in programs.values():
        data = files[entry["file"]]
        require(is_int(entry.get("bytes")) and entry["bytes"] == len(data) and entry.get("sha256") == sha(data),
                place + " compiled file size or digest does not match: " + entry["file"])


def check_build(files, target, package, gpu, label, dispatches, warnings, abi):
    root = f"builds/{target}/"
    place = f"{label} platform build {target}"
    require(root + "build.json" in files, place + " is missing build.json")
    raw = files[root + "build.json"]
    build = read_json(raw, root + "build.json")
    if target not in PLATFORMS:
        listed_build_files(files, root, build, place)
        warnings.append(place + ": unrecognized target. Only the inventory was checked. The app ignores this build")
        return {"build": sha(raw), "checked": "file-list-only"}
    object_fields(build, {"node", "target", "requirements", "toolchain", "programs"}, set(), place)
    require(build["node"] == package, place + " node does not match the package identity")
    require(build["target"] == target, place + " target differs from the directory name")
    toolchain = build["toolchain"]
    object_fields(toolchain, {"compiler", "abi"}, set(), place + ".toolchain")
    require(isinstance(toolchain["compiler"], str) and toolchain["compiler"].strip()
            and isinstance(toolchain["abi"], str) and SHA256.fullmatch(toolchain["abi"]), place + " has invalid toolchain metadata")
    require(toolchain["abi"] == abi_layout_sha256(abi),
            f"{place} toolchain.abi must match the normalized digest of g4-abi-{abi}.wgsl")
    requirements = build["requirements"]
    if target.startswith("metal-"):
        object_fields(requirements, {"os"}, set(), place + ".requirements")
        require(isinstance(requirements["os"], str) and re.fullmatch(r"[0-9]+\.[0-9]+(\.[0-9]+)?", requirements["os"]),
                place + " has invalid requirements.os")
    else:
        object_fields(requirements, {"api", "androidApi"}, set(), place + ".requirements")
        require(isinstance(requirements["api"], str) and re.fullmatch(r"[0-9]+\.[0-9]+", requirements["api"])
                and is_int(requirements["androidApi"]) and requirements["androidApi"] > 0, place + " has invalid requirements")
    programs = build["programs"]
    require(isinstance(programs, dict) and programs.keys() == gpu, place + " programs must match the manifest's GPU programs")
    extension, magic = PLATFORMS[target]
    used = {root + "build.json"}
    for name, entry in programs.items():
        fields = {"file", "bytes", "sha256", "workgroupSize"} | ({"storageLengthSlots"} if target.startswith("metal-") else set())
        optional = {"threadgroupMemoryLengths"} if target.startswith("metal-") else set()
        object_fields(entry, fields, optional, f"{place}.programs.{name}")
        path = entry["file"]
        require(isinstance(path, str) and path.startswith(root) and path.endswith(extension) and path in files
                and path not in used, f"{place} has a missing or duplicate compiled file: {path}")
        data = files[path]
        require(is_int(entry["bytes"]) and (entry["bytes"], entry["sha256"]) == (len(data), sha(data)), f"{place} compiled file size or digest does not match: {path}")
        require(data.startswith(magic), f"{place} has an incorrect compiled file type: {path}")
        size = entry["workgroupSize"]
        require(isinstance(size, list) and len(size) == 3 and all(
            is_int(value) and 0 < value <= limit for value, limit in zip(size, (256, 256, 64)))
            and math.prod(size) <= 256, f"{place} has invalid workgroupSize: {name}")
        modes = dispatches.get(name, set())
        require("pixel" not in modes or size[2] == 1, f"{place} {name} uses pixel dispatch and requires workgroupSize z = 1")
        require("row" not in modes or size[1:] == [1, 1], f"{place} {name} uses row dispatch and requires workgroupSize (N, 1, 1)")
        if "storageLengthSlots" in entry:
            slots = entry["storageLengthSlots"]
            require(isinstance(slots, list) and len(slots) <= 8 and len(set(slots)) == len(slots)
                    and all(is_int(slot) and 0 <= slot < 30 for slot in slots), f"{place} has invalid storageLengthSlots: {name}")
        if "threadgroupMemoryLengths" in entry:
            lengths = entry["threadgroupMemoryLengths"]
            require(isinstance(lengths, list) and 1 <= len(lengths) <= 31
                    and all(is_int(length) and 16 <= length <= 16_384 and length % 16 == 0 for length in lengths)
                    and sum(lengths) <= 16_384, f"{place} has invalid threadgroupMemoryLengths: {name}")
        used.add(path)
    stray = {path for path in files if path.startswith(root)} - used
    require(not stray, place + " contains files not listed in build.json: " + ", ".join(sorted(stray)[:5]))
    return {"build": sha(raw), "checked": "full"}


# Recipes


def check_instance_position(instance, where):
    if "position" in instance:
        position = instance["position"]
        require(isinstance(position, list) and len(position) == 2
                and all(is_number(value) and abs(value) <= 100_000 for value in position),
                where + ".position must be [x, y] with finite coordinates in ±100000")


def check_raw_development(groups, sources):
    where = "uses.photo.rawDevelopment"
    require(isinstance(groups, dict) and groups, where + " must be a nonempty object")
    require(groups.keys() <= ({"raw", "linear-raw"} & set(sources)),
            where + " accepts only raw and linear-raw sources enabled on this input")
    for source, group in groups.items():
        path = f"{where}.{source}"
        object_fields(group, {"basePolicy", "overrides"}, set(), path)
        policy = group["basePolicy"]
        require(policy in ("system", "custom"), path + ".basePolicy must be system or custom")
        minimum = -1 if policy == "system" else 0
        ranges = {"exposure": (-2, 2), "tone": (0, 1), "shadow": (-1, 1),
                  "localTone": (minimum, 1), "sharpness": (minimum, 1), "noiseReduction": (minimum, 1)}
        overrides = group["overrides"]
        object_fields(overrides, set(), set(ranges), path + ".overrides")
        for key, value in overrides.items():
            low, high = ranges[key]
            require(is_number(value) and low <= value <= high,
                    f"{path}.overrides.{key} must be a number in {low}…{high}")


def check_video_acquisition(value, where):
    object_fields(value, {"durationSeconds"}, set(), where)
    duration = value["durationSeconds"]
    require(type(duration) in (float, int) and 3 <= duration <= 15 and duration * 2 == int(duration * 2),
            where + ".durationSeconds must be 3 to 15 seconds in half-second increments")


def check_photo_acquisition(acquisition, where="uses.photo.acquisition"):
    object_fields(acquisition, {"mode"}, {"shots"}, where)
    mode = acquisition["mode"]
    if mode == "single":
        object_fields(acquisition, {"mode"}, set(), where)
    else:
        require(mode == "focus-bracket", where + ".mode is unrecognized")
        object_fields(acquisition, {"mode", "shots"}, set(), where)
        shots = acquisition["shots"]
        require(is_int(shots) and shots in (3, 5), where + ".shots must be 3 or 5")


def check_capture_backdrop(backdrop, files, where):
    object_fields(backdrop, set(), {"kind", "pattern", "color", "colorMode", "image", "blurMood"}, where)
    require(backdrop.get("kind", "solid") in ("solid", "pattern", "image"),
            where + ".kind must be solid, pattern or image")
    pattern = backdrop.get("pattern", "cotton")
    require(isinstance(pattern, str) and pattern in BACKDROP_PATTERNS, where + ".pattern is unknown")
    color = backdrop.get("color", [1, 1, 1])
    require(isinstance(color, list) and len(color) == 3
            and all(is_number(channel) and 0 <= channel <= 1 for channel in color),
            where + ".color must have three sRGB components in 0–1")
    require(backdrop.get("colorMode", "fixed") == "fixed", where + ".colorMode must be fixed")
    mood = backdrop.get("blurMood", "natural")
    require(isinstance(mood, str) and mood in BACKDROP_BLUR_MOODS, where + ".blurMood is unknown")
    image = backdrop.get("image")
    if image is not None:
        object_fields(image, {"package", "path"}, set(), where + ".image")
        path = image["path"]
        require(image["package"] == "recipe" and isinstance(path, str)
                and path.startswith("materials/") and ".." not in path and path in files
                and Path(path).suffix.lower() in MATERIALS["image"],
                where + ".image must reference a bundled recipe image material")


def check_host_capture(manifest, acquisition, files):
    modes = manifest.keys() & {"segmentedCapture", "dualCamera"}
    if acquisition is not None and acquisition["mode"] == "focus-bracket":
        modes.add("focus-bracket")
    if not modes:
        return None
    require(len(modes) == 1, "focus-bracket, segmentedCapture and dualCamera are mutually exclusive")
    mode = next(iter(modes))
    require(manifest["g4Level"] >= 2, mode + " requires G4 Level 2")
    photo = manifest["uses"]["photo"]
    require(all(set(manifest["uses"][key].get("sources", ["system"])) & SOURCES == {"system"}
                for key in ("photo", "video", "motionPhoto"))
            and not {"rawDevelopment", "rawDevelopmentEnabled"} & photo.keys()
            and all("bySource" not in route for route in manifest["routes"]),
            mode + " requires only the system source and disallows RAW development and source-specific routes")
    if mode == "focus-bracket":
        return None

    config = manifest[mode]
    if mode == "segmentedCapture":
        object_fields(config, {"template"},
                      {"margin", "gap", "cornerRadius", "innerShadow", "slantAngle", "backdrop", "videoPlayback"}, mode)
        if "backdrop" in config:
            check_capture_backdrop(config["backdrop"], files, mode + ".backdrop")
        require(config["template"] in (
            "2-vertical", "2-horizontal", "3-strip", "4-grid", "4-strip",
            "slant-duo", "slant-v-trio", "slant-strip-trio", "slant-manga-quad", "slant-cross-quad"
        ), mode + ".template is not a supported layout")
        require(config.get("videoPlayback") in (None, "parallel", "sequential"),
                mode + ".videoPlayback must be parallel or sequential")
        shadow = config.get("innerShadow")
        require(shadow is None or (is_number(shadow) and 0 <= shadow <= 1),
                mode + ".innerShadow must be in 0–1")
        margin = config.get("margin")
        require(margin is None or (is_number(margin) and 0 <= margin <= 0.16), mode + ".margin must be in 0–0.16")
        gap = config.get("gap")
        require(gap is None or (is_number(gap) and 0 <= gap <= 0.16), mode + ".gap must be in 0–0.16")
        corner = config.get("cornerRadius")
        require(corner is None or (is_number(corner) and 0 <= corner <= 0.25),
                mode + ".cornerRadius must be in 0–0.25")
        slant_angle = config.get("slantAngle")
        require(slant_angle is None or (is_number(slant_angle) and -60 <= slant_angle <= 60),
                mode + ".slantAngle must be in -60–60")
        return mode

    object_fields(config, {"cameras"}, {"layout", "primary", "pip", "split", "doubleExposure", "framing"}, mode)
    require(config["cameras"] == "front-back", mode + ".cameras must be front-back")
    require(config.get("layout") in (None, "pip", "split-vertical", "split-vertical-reversed",
                                     "split-horizontal", "split-horizontal-reversed",
                                     "split-diagonal", "split-diagonal-reversed", "double-exposure"),
            mode + ".layout is not supported")
    require(config.get("framing") in (None, "4:3", "16:9", "1:1"),
            mode + ".framing must be 4:3, 16:9 or 1:1")
    require(config.get("primary") in (None, "back", "front"), mode + ".primary must be back or front")
    stroke_styles = (None, "none", "white", "black")
    pip = config.get("pip", {})
    object_fields(pip, set(), {"center", "size", "aspect", "cornerRadius", "border"}, mode + ".pip")
    center = pip.get("center")
    require(center is None or (isinstance(center, list) and len(center) == 2
            and all(is_number(coord) and 0 <= coord <= 1 for coord in center)),
            mode + ".pip.center must have two coordinates in 0–1")
    size = pip.get("size")
    require(size is None or (is_number(size) and 0.22 <= size <= 0.50), mode + ".pip.size must be in 0.22–0.50")
    require(pip.get("aspect") in (None, "follow", "3:4", "4:3", "1:1", "9:16", "16:9"),
            mode + ".pip.aspect is not supported")
    corner = pip.get("cornerRadius")
    require(corner is None or (is_number(corner) and 0 <= corner <= 0.25),
            mode + ".pip.cornerRadius must be in 0–0.25")
    require(pip.get("border") in stroke_styles, mode + ".pip.border must be none, white or black")
    split = config.get("split", {})
    object_fields(split, set(), {"margin", "gap", "cornerRadius", "innerShadow", "slantAngle", "backdrop"}, mode + ".split")
    if "backdrop" in split:
        check_capture_backdrop(split["backdrop"], files, mode + ".split.backdrop")
    s_shadow = split.get("innerShadow")
    require(s_shadow is None or (is_number(s_shadow) and 0 <= s_shadow <= 1),
            mode + ".split.innerShadow must be in 0–1")
    s_margin = split.get("margin")
    require(s_margin is None or (is_number(s_margin) and 0 <= s_margin <= 0.16), mode + ".split.margin must be in 0–0.16")
    s_gap = split.get("gap")
    require(s_gap is None or (is_number(s_gap) and 0 <= s_gap <= 0.16), mode + ".split.gap must be in 0–0.16")
    s_corner = split.get("cornerRadius")
    require(s_corner is None or (is_number(s_corner) and 0 <= s_corner <= 0.25), mode + ".split.cornerRadius must be in 0–0.25")
    s_angle = split.get("slantAngle")
    require(s_angle is None or (is_number(s_angle) and -60 <= s_angle <= 60), mode + ".split.slantAngle must be in -60–60")
    double_exposure = config.get("doubleExposure", {})
    object_fields(double_exposure, set(), {"blend"}, mode + ".doubleExposure")
    require(double_exposure.get("blend") in (None, "screen", "average", "lighten", "darken"),
            mode + ".doubleExposure.blend must be screen, average, lighten or darken")
    return mode


def check_instance_keys(values, expected, where):
    require(isinstance(values, dict), where + " must be an object")
    missing, extra = expected - values.keys(), values.keys() - expected
    if missing or extra:
        issues = []
        if missing:
            issues.append("missing " + ", ".join(sorted(missing)))
        if extra:
            issues.append("unexpected " + ", ".join(sorted(extra)))
        raise Invalid(where + " must match the exact node version (" + "; ".join(issues)
                      + "). Include defaults and omit node-selected indexed materials")


class MaterialReferences:
    """Collect validated references, including alternatives not currently selected."""
    def __init__(self):
        self.used = set()
        self.photos = set()
        self.audio = set()
        self.luts = set()

    def add(self, kind, value, *, node_root=None, node_default=False):
        items = value.get("items", [value]) if isinstance(value, dict) else [value]
        for ref in items:
            if node_default and isinstance(ref, str):
                ref = {"path": ref}
            if not isinstance(ref, dict) or "path" not in ref:
                continue
            path = ref["path"]
            if not node_default and ref.get("package") == "node":
                if node_root is None:  # The built-in asset lives in the app.
                    continue
                path = f"{node_root}/{path}"
            self.used.add(path)
            if kind == "lut3d" or (kind is None and ("layout" in ref or path.endswith(".cube"))):
                if "layout" in ref:
                    require(path.endswith(".png") and isinstance(ref["layout"], str) and ref["layout"] in LUT_LAYOUTS,
                            f"{path}: expected a supported PNG LUT layout")
                self.luts.add((path, ref.get("layout")))
            if not node_default and ref.get("package") == "recipe":
                if is_audio_file_reference(ref):
                    self.audio.add(path)
                if kind == "image" or (kind is None and "layout" not in ref and Path(path).suffix in MATERIALS["image"]):
                    self.photos.add(path)
                if "clip" in ref:
                    # check_collage_clip already checked the MOV, including location metadata.
                    self.used.add(ref["clip"]["path"])

    def check_luts(self, files):
        for path, layout in sorted(self.luts):
            try:
                decode_lut_f32(files[path], layout)
            except (ValueError, zlib.error, OverflowError, struct.error) as error:
                raise Invalid(f"{path}: {error}") from error

    def recipe_issues(self, manifest, files):
        issues = []
        for config in (manifest.get("segmentedCapture", {}), manifest.get("dualCamera", {}).get("split", {})):
            self.add("image", config.get("backdrop", {}).get("image"))
        self.check_luts(files)
        for path in sorted(self.audio):
            inspect_audio_bytes(path, files[path], path)
        unused = sorted(path for path in files if path.startswith("materials/") and path not in self.used)
        if unused:
            issues.append(f"Remove {len(unused)} unreferenced recipe material(s) before sharing: "
                          + ", ".join(unused[:10]))
        for path in sorted(self.photos):
            issues.extend(scan_original_privacy(path, files[path], kind="image"))
        return issues


def require_shareable_materials(report):
    issues = report.get("materialIssues", ())
    require(not issues, "Check recipe materials before sharing: " + "; ".join(issues))


def check_recipe(files, *, official=False, catalog=None):
    """Resolve references to built-in nodes by ID and compatible major/minor series in the app.
        When a catalog is available, also check that it contains a compatible version.
        External recipes may embed third-party nodes only."""
    for path in files:
        check_path(path, PATH_LIMITS["recipe"])
    third_party = not official
    manifest_raw = files[MANIFEST]
    manifest = read_json(manifest_raw, MANIFEST)
    check_level(manifest, MANIFEST)
    required = {"type", "g4Level", "id", "version", "category", "defaultLanguage", "title", "description",
                "localizations", "seed", "nodes", "routes", "uses", "cover", "license", "files"}
    object_fields(manifest, required, {
        "derivedFrom", "tags", "author", "firstUseHint", "quickSettings", "segmentedCapture", "dualCamera"
    }, MANIFEST)
    require(manifest["type"] == TYPES["recipe"], "type must be ai.oude.recipe")
    check_identity("recipe", manifest["id"], manifest["version"], MANIFEST)
    require(manifest["g4Level"] == 2, "Recipe packages require G4 Level 2")
    if "author" in manifest:
        check_author(manifest["author"], MANIFEST)
    if "derivedFrom" in manifest:
        check_derived(manifest["derivedFrom"], "recipe", MANIFEST, manifest["id"])
    require("tags" not in manifest or isinstance(manifest["tags"], list) and all(
        isinstance(tag, str) and tag.strip() for tag in manifest["tags"]), "tags must be an array of strings")
    require(is_int(manifest["seed"]) and 0 <= manifest["seed"] <= 0xffffffff, "seed must be an integer from 0 to 4,294,967,295")
    warnings = []
    require(isinstance(manifest["category"], str), "category must be a string")
    require(manifest["category"] != "optics", "The category optics is retired. Choose an active recipe category")
    if manifest["category"] not in RECIPE_CATEGORIES:
        warnings.append(f"Unrecognized category {manifest['category']}. The app lists it as Uncategorized")

    builds = {path for path in files if re.fullmatch(r"nodes/[^/]+/[^/]+/builds/.*", path)}
    common = {path: data for path, data in files.items() if path != MANIFEST and path not in builds}
    if isinstance(manifest["files"], dict):
        listed_builds = builds.intersection(manifest["files"])
        require(not listed_builds, "Recipe files must omit embedded platform builds recorded by build.json: "
                + ", ".join(sorted(listed_builds)[:5]))
    check_file_table(manifest["files"], common, MANIFEST)
    allowed = ("nodes/", "materials/", "localizations/", "licenses/")
    require(all(path == COVER or path.startswith(allowed) for path in common),
            "Files outside the recipe directories: " + ", ".join(sorted(
                path for path in common if path != COVER and not path.startswith(allowed))[:5]))
    require(manifest["cover"] == COVER, "cover must be media/cover.jpg")
    check_cover(common, "Recipe", (1280, 960), warnings)
    require(isinstance(manifest["license"], str) and manifest["license"].startswith("licenses/")
            and manifest["license"] in common, "license must name a file in the package's licenses/")
    text_keys = {manifest["title"], manifest["description"]}
    first_use_hint = manifest.get("firstUseHint")
    if "firstUseHint" in manifest:
        require(isinstance(first_use_hint, str) and first_use_hint.strip(HINT_WHITESPACE), "firstUseHint must be a nonempty localization key")
        text_keys.add(first_use_hint)
    quick_settings = manifest.get("quickSettings", [])
    if "quickSettings" in manifest:
        require(manifest["g4Level"] >= 2, "quickSettings requires G4 Level 2")
    require(isinstance(quick_settings, list) and len(quick_settings) <= 16, "quickSettings must be an array of at most sixteen shortcuts")
    quick_titles = set()
    for index, setting in enumerate(quick_settings):
        where = f"quickSettings[{index}]"
        object_fields(setting, set(), {"title", "input", "instance", "parameter", "property", "instancesByUse"}, where)
        if "title" in setting:
            require(isinstance(setting["title"], str) and setting["title"].strip(HINT_WHITESPACE), where + " title must be a localization key")
            quick_titles.add(setting["title"])
    check_localizations(manifest, common, text_keys | quick_titles, "Recipe", official=official,
                        first_use_hint=first_use_hint, shortcut_title_keys=quick_titles)

    identifiers = set()

    def unique_id(value, where):
        require(isinstance(value, str) and RECIPE_NAME.fullmatch(value), where + " has an invalid id")
        require(value not in identifiers, where + " id duplicates an endpoint or instance ID: " + value)
        identifiers.add(value)

    node_dirs = {"/".join(path.split("/")[:3]) for path in files if path.startswith("nodes/")}
    if third_party:
        bundled = sorted(root for root in node_dirs if root.split("/")[1].startswith(OFFICIAL_PREFIX))
        require(not bundled, "The app rejects packages that embed a node with a reserved ID. Reference built-in nodes in "
                "nodes[].node by id and version only, with no digest or embedded definition: " + ", ".join(bundled[:5]))
    embedded, reports, node_digests, builtin = {}, [], {}, {}
    references = MaterialReferences()

    def builtin_material(package, path, place):
        require(package in ("recipe", "node") and isinstance(path, str), place + " requires a material reference")
        check_path(path, PATH_LIMITS[package])
        require(package == "node" or (path.startswith("materials/") and path in common),
                place + " references a material absent from the package: " + path)

    instances = manifest["nodes"]
    require(isinstance(instances, list), "nodes must be an array")
    require(len(instances) <= 256, f"nodes allows up to 256 instances, found {len(instances)}")
    for index, instance in enumerate(instances):
        where = f"nodes[{index}]"
        object_fields(instance, {"id", "node", "parameters"}, {"enabled", "position"}, where)
        unique_id(instance["id"], where)
        reference = instance["node"]
        object_fields(reference, {"id", "version"}, {"digest"}, where + ".node")
        check_identity("node", reference["id"], reference["version"], where + ".node")
        root = f"nodes/{reference['id']}/{reference['version']}"
        if reference["id"].startswith(OFFICIAL_PREFIX) and root not in node_dirs:
            # Check the declared version. A compatible replacement can have different inputs.
            require("digest" not in reference, where + ".node must reference built-in nodes by id and version only")
            resolved = None
            declared = None
            if catalog is None:
                warnings.append(f"{where} cannot verify g4Level for {reference['id']} {reference['version']}. "
                                "Use GUGU Creator with matching built-in validation rules")
            else:
                declared = catalog.get(reference["id"], {}).get(reference["version"])
                if declared is None:
                    warnings.append(f"{where} cannot verify g4Level for the declared built-in version")
                else:
                    require(declared["g4Level"] <= manifest["g4Level"], where + " requires a higher recipe g4Level")
                resolved = builtin_version(catalog, reference["id"], reference["version"])
                if resolved is None:
                    warnings.append(f"{where} references {reference['id']} {reference['version']}, which is absent from the built-in node catalog. "
                                    "Use a GUGU version with a compatible built-in node")
            builtin[root] = {"id": reference["id"], "version": reference["version"], "builtin": resolved}
            if declared and "levelSource" in declared:
                builtin[root]["levelSource"] = declared["levelSource"]
            require(type(instance.get("enabled", True)) is bool, where + ".enabled must be a boolean")
            check_instance_position(instance, where)
            require(isinstance(instance["parameters"], dict), where + ".parameters must be an object")
            specs = (declared or {}).get("instanceParameters")
            if declared is not None and specs is None:
                warnings.append(f"{where} cannot verify parameter values for {reference['id']} {reference['version']}. "
                                "Update the built-in node catalog with exact instance declarations")
            label = f"{where}.parameters ({instance['id']}, {reference['id']} {reference['version']})"
            if specs is not None:
                check_instance_keys(instance["parameters"], specs.keys(), label)
            builtin[root]["parameterCheck"] = "values" if specs is not None else "unverified"

            def declared_material(package, path, place):
                builtin_material(package, path, place)
                require(package != "node" or path in declared["nodeMaterials"],
                        place + " references a material absent from the declared node: " + path)

            playback = None
            metadata = declared or {}
            require(metadata.get("mediaControls", {}).keys() <= instance["parameters"].keys(),
                    where + ".parameters must include declared media controls")
            for key, value in instance["parameters"].items():
                place = f"{label}.{key}"
                if specs is not None:
                    check_parameter_value(specs[key], value, place, declared_material)
                media = metadata.get("mediaControls", {}).get(key)
                has_clip = isinstance(value, dict) and "clip" in value
                check_media_result(media, value, place)
                if has_clip:
                    hold = isinstance(value["clip"], dict) and value["clip"].get("playback") == "hold"
                    if hold:
                        if declared is not None:
                            require(media in ("motionPhoto", "video"),
                                    place + " requires a motion media control")
                    else:
                        require(instance["node"]["id"] == "ai.oude.node.collage" and re.fullmatch(r"photo_[2-9]", key),
                                place + " clip requires a collage photo parameter")
                    check_collage_clip(value, place, manifest["g4Level"], common, hold=hold,
                                       allows_full_live_photo=hold and (declared is None or media == "motionPhoto"))
                    require(value["path"].lower().endswith((".jpg", ".jpeg", ".png", ".webp")),
                            place + " invalid clip poster format")
                    if not hold:
                        require(playback is None or playback == value["clip"]["playback"],
                                place + " inconsistent collage playback")
                        playback = value["clip"]["playback"]
                elif is_material_list_value(value):
                    require(manifest["g4Level"] >= 2, place + " material list requires G4 Level 2")
                    # Declared lists were already validated with their timeline and selection rules.
                    if specs is None:
                        check_material_list_value(None, value, place, builtin_material)
                elif is_system_font(value):
                    object_fields(value, {"system"}, set(), place)
                    require(isinstance(value["system"], str) and value["system"] in SYSTEM_FONT_WEIGHTS,
                            place + " system font weight must be regular, medium, semibold, or bold")
                    require(manifest["g4Level"] >= 2, place + " system font requires G4 Level 2")
                elif isinstance(value, dict):
                    object_fields(value, {"package", "path"}, {"layout"}, place)
                    path = value["path"]
                    builtin_material(value["package"], path, place)
                    if "layout" in value:
                        require(path.endswith(".png") and isinstance(value["layout"], str) and value["layout"] in LUT_LAYOUTS,
                                place + " layout requires a PNG LUT")
                    if is_audio_file_reference(value):
                        require(manifest["g4Level"] >= 2, place + " audio material value requires G4 Level 2")
                references.add(specs[key].get("kind") if specs is not None else None, value)
            continue
        require("digest" in reference, where + ".node requires digest for an embedded node")
        require(isinstance(reference["digest"], str) and SHA256.fullmatch(reference["digest"]),
                where + ".node.digest must be a lowercase 64-digit hexadecimal SHA-256")
        require(node_digests.setdefault(root, reference["digest"]) == reference["digest"],
                f"{where} references different contents for {reference['id']} {reference['version']}")
        require(root in node_dirs, where + " references a missing node directory: " + root)
        if root not in embedded:
            prefix = root + "/"
            node_files = {path[len(prefix):]: data for path, data in files.items() if path.startswith(prefix)}
            report, definition, parameters = check_node(node_files, root, prefix + MANIFEST, third_party=third_party)
            embedded[root] = (report, definition, parameters)
            reports.append(report)
        report, _definition, parameters = embedded[root]
        require((report["id"], report["version"]) == (reference["id"], reference["version"]),
                where + " references a node ID or version that differs from the embedded manifest")
        require(third_party or not report.get("hasGpuPrograms", True) or report["builds"] or report["shaders"],
                root + " requires shaders/ or a platform build")
        require(report["digest"] == reference["digest"], where + " digest does not match the embedded node's package identity")
        require(manifest["g4Level"] >= report["g4Level"], f"{where} references node ABI {report['g4Level']}, higher than the recipe ABI")
        require(type(instance.get("enabled", True)) is bool, where + ".enabled must be a boolean")
        check_instance_position(instance, where)
        values = instance["parameters"]
        instance_keys = {name for name, spec in parameters.items() if indexed_material(spec) is None}
        check_instance_keys(values, instance_keys, where + ".parameters")

        def material(package, path, place, root=root):
            target = f"{root}/{path}" if package == "node" else path
            require(target in common and (package == "node" or path.startswith("materials/")),
                    place + " references a material absent from the package: " + target)

        playback_by_layout = {}
        for key, value in values.items():
            if isinstance(value, dict) and "clip" in value:
                place = f"{where}.parameters.{key}"
                layouts = [name for name, spec in parameters.items()
                           if key in spec.get("collage", {}).get("photos", [])]
                media = parameters[key].get("media")
                hold = media in ("motionPhoto", "video")
                require((layouts and media is None and "sources" not in parameters[key]) or hold,
                        place + " clip requires the collage media picker or a motion media control")
                check_collage_clip(value, place, manifest["g4Level"], common, hold=hold, allows_full_live_photo=media == "motionPhoto")
                for layout in layouts:
                    mode = value["clip"]["playback"]
                    require(playback_by_layout.setdefault(layout, mode) == mode, place + " inconsistent collage playback")
            check_parameter_value(parameters[key], value, f"{where}.parameters.{key}", material)
            if parameters[key]["type"] == "material":
                references.add(parameters[key]["kind"], value, node_root=root)
            require(not is_system_font(value) or manifest["g4Level"] >= 2, f"{where}.parameters.{key} system font requires G4 Level 2")
            listed = material_list(parameters[key]) is not None
            require(not listed or manifest["g4Level"] >= 2, f"{where}.parameters.{key} material list requires G4 Level 2")
            if parameters[key]["type"] == "material" and parameters[key]["kind"] == "audio":
                require(manifest["g4Level"] >= 2, f"{where}.parameters.{key} audio material requires G4 Level 2")
    require(node_dirs == set(embedded), "nodes/ contains unreferenced nodes: " + ", ".join(sorted(node_dirs - set(embedded))))

    unchecked_parallel_geometry, unchecked_tail = check_recipe_graph(manifest, common, embedded, builtin, catalog, warnings)
    material_issues = references.recipe_issues(manifest, common)
    warnings.extend(material_issues)
    for report in reports:
        warnings.extend(report.pop("warnings"))
    return {"kind": "recipe", "id": manifest["id"], "version": manifest["version"], "g4Level": manifest["g4Level"],
            "digest": sha(manifest_raw),
            "nodes": reports, "officialNodes": list(builtin.values()), "warnings": warnings,
            "materialIssues": material_issues,
            "uncheckedParallelGeometry": unchecked_parallel_geometry,
            "uncheckedConversionTailRuntime": unchecked_tail}


def check_recipe_uses(manifest, common, warnings):
    """Check use declarations and route references before following any source-specific paths."""
    routes = manifest["routes"]
    require(isinstance(routes, list), "routes must be an array")
    require(1 <= len(routes) <= 8, f"routes must contain 1 to 8 routes, found {len(routes)}")
    routes_by_id = {}
    for index, route in enumerate(routes):
        where = f"routes[{index}]"
        object_fields(route, {"id", "nodes"}, {"bySource", "assist"}, where)
        require(isinstance(route["id"], str) and RECIPE_NAME.fullmatch(route["id"]) and route["id"] not in routes_by_id,
                where + " id is invalid or duplicated")
        routes_by_id[route["id"]] = route
        require(isinstance(route.get("bySource", {}), dict), where + ".bySource must be an object")
    declared_uses = manifest["uses"]
    require(isinstance(declared_uses, dict), "uses must be an object")
    shapes = {"photo": ({"route"}, {"preview", "acquisition", "conversion", "sources", "rawDevelopment", "rawDevelopmentEnabled"}),
              "motionPhoto": ({"route"}, {"preview", "conversion", "sources"}),
              "video": ({"route"}, {"preview", "acquisition", "conversion", "sources"})}
    unknown_uses = declared_uses.keys() - shapes.keys()
    object_fields(declared_uses, set(shapes), unknown_uses, "uses")
    for use in unknown_uses:
        entry = declared_uses[use]
        object_fields(entry, {"route", "enabled"}, {"preview", "conversion", "sources"}, f"uses.{use}")
        require(isinstance(entry["enabled"], bool)
                and all(isinstance(entry[k], str) and entry[k] in routes_by_id for k in ("route", "preview") if k in entry)
                and isinstance(entry.get("sources", []), list)
                and all(isinstance(item, str) for item in entry.get("sources", [])),
                f"uses.{use} must preserve the known reference structure")
    uses = {use: declared_uses[use] for use in shapes}
    for use, (needed, optional) in shapes.items():
        object_fields(uses[use], needed | {"enabled"}, optional, f"uses.{use}")
        require(isinstance(uses[use]["enabled"], bool),
                f"uses.{use} requires boolean enabled")
        require(all(isinstance(value, str) and value in routes_by_id
                    for key, value in uses[use].items() if key in {"route", "preview"}),
                f"uses.{use} references an unknown route")
        if "sources" in uses[use]:
            enabled = uses[use]["sources"]
            forbidden = {"log"} if use == "photo" else {"raw", "linear-raw"}
            require(isinstance(enabled, list) and all(isinstance(value, str) for value in enabled)
                    and "system" in enabled and not forbidden.intersection(enabled) and len(set(enabled)) == len(enabled),
                    f"uses.{use}.sources must include system, contain distinct sources and match the use")
            for source in set(enabled) - SOURCES:
                warnings.append(f"The app ignores unrecognized source {source} in uses.{use}")
    photo = uses["photo"]
    if "rawDevelopment" in photo:
        check_raw_development(photo["rawDevelopment"], {"raw", "linear-raw"})
    if "rawDevelopmentEnabled" in photo:
        require(photo["rawDevelopmentEnabled"] is False and "rawDevelopment" in photo,
                "uses.photo.rawDevelopmentEnabled may only be false, and requires rawDevelopment")
    if "acquisition" in uses["video"]:
        check_video_acquisition(uses["video"]["acquisition"], "uses.video.acquisition")
    require(any(use["enabled"] for use in uses.values()),
            "At least one output route must be enabled")
    acquisition = uses["photo"].get("acquisition")
    if "acquisition" in uses["photo"]:
        check_photo_acquisition(acquisition)
    check_host_capture(manifest, acquisition, common)
    used_routes = {entry[key] for entry in declared_uses.values() for key in ("route", "preview") if key in entry}
    require(used_routes == routes_by_id.keys(), "Recipe contains unreferenced routes")
    return routes_by_id, uses, unknown_uses


def recipe_graph_nodes(instances, embedded, builtin, catalog, warnings):
    """Resolve each instance once. Embedded nodes and built-ins share the same routing fields."""
    nodes, packages = {}, {}
    missing_counts = set()
    for item, instance in instances.items():
        ref = instance["node"]
        root = f"nodes/{ref['id']}/{ref['version']}"
        if root in embedded:
            report, node, _ = embedded[root]
            packages[item] = node
            rule = {"kind": report["nodeKind"]}
            if "conversion" in node:
                rule["conversion"] = node["conversion"]
            else:
                rule["audioEntryCount"] = len(node.get("audio", []))
        else:
            resolved = builtin[root]["builtin"]
            rule = (catalog or {}).get(ref["id"], {}).get(resolved, {})
            if rule and "conversion" not in rule and "audioEntryCount" not in rule:
                missing_counts.add(f"{ref['id']} {resolved}")
        nodes[item] = rule
    if missing_counts:
        warnings.append("The built-in catalog lacks audio declaration counts for " + ", ".join(sorted(missing_counts))
                        + ". Update the built-in validation rules to verify route limits")
    return nodes, packages


def check_recipe_graph(manifest, common, embedded, builtin, catalog, warnings):
    """Check routes, conversions and shortcuts after validating individual instance values."""
    routes, uses, unknown_uses = check_recipe_uses(manifest, common, warnings)
    declared_uses = manifest["uses"]
    instance_by_id = {instance["id"]: instance for instance in manifest["nodes"]}
    nodes, packages = recipe_graph_nodes(instance_by_id, embedded, builtin, catalog, warnings)
    conversions = {item: conversion_sources(rule, "node conversion") for item, rule in nodes.items()
                   if "conversion" in rule}
    builtin_conversion_candidates = {item for item, rule in nodes.items() if not rule}

    def check_route_path(path, place, *, assist=(), conversion_tracks=0):
        require(len(path) <= MAX_RECIPE_ROUTE_NODES,
                f"{place} allows up to {MAX_RECIPE_ROUTE_NODES} node instances, excluding input and output")
        require(len(path) == len(set(path)),
                place + " node sequence references an unknown or duplicate instance")
        # Disabled instances still count. Assistance is preview-only, and each conversion adds only its port's tracks.
        count = conversion_tracks + sum(nodes[item].get("audioEntryCount", 0) for item in (*path, *assist))
        require(count <= AUDIO_MAX_ROUTE_ENTRIES,
                f"{place} declares {count} audio entries, exceeding the static limit of {AUDIO_MAX_ROUTE_ENTRIES}")

    preview_routes = {use.get("preview", use["route"]) for use in declared_uses.values()}
    motion_routes = {uses["motionPhoto"]["route"], uses["video"]["route"]}
    frame_routes = motion_routes | {use.get("preview", use["route"]) for use in uses.values()}
    photo_route = uses["photo"]["route"]
    routed_instances, assist_instances = set(), set()
    for index, (route_id, route) in enumerate(routes.items()):
        where = f"routes[{index}]"
        assist = route_assist(route)
        for item in assist:
            require(manifest["g4Level"] >= 2 and isinstance(item, str) and item in nodes,
                    where + ".assist must name one instance and requires G4 Level 2")
            require(route_id in preview_routes, where + ".assist requires a preview route")
            require(nodes[item].get("kind") in ("assist", None), where + ".assist must name a capture assistance instance")
            assist_instances.add(item)
        branches = route.get("bySource", {})
        for source, sequence in [(None, route["nodes"]), *branches.items()]:
            place = f"{where}.nodes" if source is None else f"{where}.bySource.{source}"
            # iOS applies source support to the union of known uses, even when a source is disabled.
            if route_id == photo_route or route_id in frame_routes:
                if source in ("raw", "linear-raw") and route_id != photo_route:
                    warnings.append(f"GUGU iOS supports {place} only on the photo output route")
                if source == "log" and route_id not in frame_routes:
                    warnings.append(f"GUGU iOS supports {place} only on preview, video or motionPhoto routes")
            require(isinstance(sequence, list) and all(isinstance(item, str) and item in nodes for item in sequence),
                    place + " must be an array of known node instances")
            require(all(nodes[item].get("kind") != "assist" for item in sequence),
                    place + " capture assistance belongs in assist, not in the node sequence")
            # check_binding counts conversions separately for each use and its valid sources.
            check_route_path(sequence, place, assist=assist)
            routed_instances.update(sequence)
            if route_id in motion_routes:
                held = {value["clip"]["path"] for name in sequence if instance_by_id[name].get("enabled", True)
                        for value in instance_by_id[name]["parameters"].values()
                        if isinstance(value, dict) and isinstance(value.get("clip"), dict)
                        and value["clip"].get("playback") == "hold"}
                require(len(held) <= 8, place + " may use at most eight distinct hold clips")

    routed_instances.update(assist_instances)
    tail_instances = set()
    bound_conversions = set()
    unchecked_parallel_geometry = False

    def check_segment(sequence, media, place, *, tail=False, preserve=False):
        nonlocal unchecked_parallel_geometry
        purpose = "photo" if media == "photo" else "video"
        for item in sequence:
            effect = instance_by_id[item]
            node = packages.get(item)
            if tail:
                require(nodes[item].get("kind") not in ("assist", "conversion") and item not in conversions,
                        place + f" requires an ordinary processing instance ({item})")
                if media is not None and purpose == "video" and effect.get("enabled", True):
                    require(not any(isinstance(v, dict) and "clip" in v for v in effect["parameters"].values()),
                            place + " requires still materials")
            if media is None:
                continue
            if node is not None:
                variant = node.get("definition", node).get("variants", {}).get(purpose)
                plan = node["execution"].get(variant["plan"]) if variant else None
                if tail:
                    require(plan is not None and "captureAssist" not in node and "cards" not in node
                            and not any(entry.get("kind") == "event" for entry in node.get("audio", []) if not node.get("programs"))
                            and (plan.get("advance") or {}).get("stateBytes", 0) == 0 and not plan.get("history"),
                            place + f" requires a stateless {purpose} effect ({item})")
                geometry = plan.get("geometry", "preserve") if plan else None
            else:
                geometry = nodes[item].get(purpose + "Geometry")
            if preserve and effect.get("enabled", True):
                if geometry is None and node is None:
                    unchecked_parallel_geometry = True
                else:
                    require(geometry == "preserve", place + f" requires matching upstream geometry ({item})")

    def check_binding(binding, source, prefix, upstream, conversion_tracks, active, place, counts):
        require(isinstance(binding, dict), place + " must be an object")
        object_fields(binding, {"instance", "outputs"}, {"after", "next"}, place)
        instance = binding["instance"]
        require(isinstance(instance, str) and (instance in conversions or instance in builtin_conversion_candidates)
                and instance_by_id[instance].get("enabled", True) and instance not in prefix,
                place + ".instance requires an enabled conversion absent from the upstream path")
        bound_conversions.add(instance)
        targets = binding["outputs"]
        require(isinstance(targets, list) and targets and all(isinstance(t, str) and PORT_ID.fullmatch(t) for t in targets)
                and len(set(targets)) == len(targets), place + ".outputs requires distinct output IDs")
        for field in ("after", "next"):
            if field in binding:
                require(isinstance(binding[field], dict) and binding[field], place + "." + field + " cannot be empty")
        after, children = binding.get("after", {}), binding.get("next", {})
        available = conversions[instance].get(source, {}) if instance in conversions and source else None
        if available is None:
            pending.add(instance)
        for port in dict.fromkeys([*targets, *after, *children]):
            here = f"{place}.outputs.{port}"
            require(PORT_ID.fullmatch(port) and (available is None or port in available), here + " is unavailable for this input")
            output = available[port] if available else {}
            media = output.get("media")
            if output.get("requiresMatchingGeometry") or output.get("secondary") == "reference" or "alignment" in output:
                check_segment(upstream, source, here, preserve=True)
            tail = after.get(port, [])
            require(isinstance(tail, list) and (port not in after or tail)
                    and all(isinstance(item, str) and item in instance_by_id for item in tail),
                    f"{place}.after.{port} requires a nonempty processing sequence")
            path = [*prefix, instance, *tail]
            track_count = conversion_tracks + output.get("audioTrackCount", len(output.get("audioTracks", [])))
            check_route_path(path, here, conversion_tracks=track_count)
            tail_instances.update(tail)
            check_segment(tail, media, f"{place}.after.{port}", tail=True)
            selected = active and port in targets
            if port in children:
                check_binding(children[port], media, path, tail, track_count, selected, f"{place}.next.{port}", counts)
            else:
                counts[0] += 1
                counts[1] += int(selected)
                require(counts[0] <= 32 and counts[1] <= 8, here + " exceeds 32 paths or eight selected products")

    pending = set()
    for name in (*uses, *sorted(unknown_uses)):
        use = declared_uses[name]
        if "conversion" not in use:
            continue
        route = routes[use["route"]]
        by_source = route.get("bySource", {})
        if name in unknown_uses:
            sequences = [route["nodes"], *by_source.values()]
        else:
            sources = ("system", "raw", "linear-raw") if name == "photo" else ("system", "log")
            sequences = [by_source.get(key, route["nodes"]) for key in sources]
        for sequence in sequences:
            check_binding(use["conversion"], name if name in uses else None, sequence, sequence, 0, True,
                          f"uses.{name}.conversion", [0, 0])
    for item in sorted(pending):
        warnings.append(f"Conversion input and outputs for {item} require resolution by the host")
    require(set(conversions) <= bound_conversions and bound_conversions.isdisjoint(routed_instances | tail_instances),
            "Each conversion node instance must be bound and excluded from regular imaging node sequences")
    require(not (bound_conversions and {"segmentedCapture", "dualCamera"} & manifest.keys()),
            "Conversion node bindings cannot use segmented or dual-camera capture")
    referenced = routed_instances | bound_conversions | tail_instances
    require(nodes.keys() == referenced, "Recipe contains unreferenced node instances")

    def declared_metadata(ref):
        # Validate shortcuts before adapting a compatible replacement. A later version can remove a control.
        return (catalog or {}).get(ref["id"], {}).get(ref["version"], {})

    check_quick_settings(manifest.get("quickSettings", []), manifest["nodes"], embedded, routed_instances=referenced,
                         timed_video="acquisition" in uses["video"],
                         layout_property=("dualCameraLayout" if "dualCamera" in manifest
                                          else "segmentTemplate" if "segmentedCapture" in manifest else None),
                         builtin_metadata=declared_metadata, conversion_instances=bound_conversions,
                         assist_instances=assist_instances)
    for use in sorted(unknown_uses):
        warnings.append(f"The app ignores unrecognized use {use}")

    return unchecked_parallel_geometry, bool(tail_instances)


def _quick_setting_managed_params(node_params, where):
    layout_hidden = {
        ref
        for p in node_params.values()
        if (lay := p.get("control", {}).get("layout") or p.get("control", {}).get("mask")) is not None
        for key in ("scale", "angle", "range", "transition")
        if (ref := lay.get(key)) is not None and ref != p["id"]
    }
    crop_hidden = {
        ref
        for p in node_params.values()
        if (cr := p.get("control", {}).get("crop")) is not None
        for ref in (
            [p["id"]]
            + (cr.get("size") if isinstance(cr.get("size"), list) else ([cr["size"]] if isinstance(cr.get("size"), str) else []))
            + (cr.get("mirror") if isinstance(cr.get("mirror"), list) else ([cr["mirror"]] if isinstance(cr.get("mirror"), str) else []))
            + [cr[k] for k in ("aspect", "turns", "angle") if isinstance(cr.get(k), str)]
        )
    }
    collage_hidden = {
        ref
        for p in node_params.values()
        if "collage" in p
        for ref in check_collage_control(p, node_params, where + " collage control")
        if ref != p["id"]
    }
    backdrop_hidden = {
        ref
        for p in node_params.values()
        if (bd := p.get("control", {}).get("backdrop")) is not None
        for ref in bd.values()
        if ref != p["id"]
    }
    adjustment_hidden = {p["id"] for p in node_params.values()
                         if (condition := p.get("control", {}).get("visibleWhen"))
                         and node_params[condition["parameter"]].get("control", {}).get("adjustment")}
    return layout_hidden | crop_hidden | collage_hidden | backdrop_hidden | adjustment_hidden


def quick_setting_restrictions(node_params, where):
    """Apply the same binding rules to embedded nodes and exact built-in declarations."""
    managed = _quick_setting_managed_params(node_params, where)
    restrictions = {}
    for key, spec in node_params.items():
        if key in managed:
            restrictions[key] = "parameter is managed by a composite control and cannot be bound directly as a quick setting"
        elif spec.get("media") in ("motionPhoto", "video"):
            restrictions[key] = "motion selection requires node settings"
        elif effective_control_type(spec) not in KNOWN_CONTROLS - {"crop"}:
            restrictions[key] = "parameter has no corresponding viewfinder control"
    return restrictions


def check_quick_settings(settings, instances, embedded, routed_instances=None, *, timed_video=False,
                         layout_property=None, builtin_metadata=None, conversion_instances=(), assist_instances=()):
    by_id = {instance["id"]: instance for instance in instances}
    modes = {"photo", "motionPhoto", "video"}
    defaults = set()
    used = set()

    def register_target(instance_id, overrides, binding, where):
        default = (instance_id, *binding)
        require(default not in defaults, where + " repeats the default target of another shortcut")
        defaults.add(default)
        for use in modes:
            key = (use, overrides.get(use, instance_id), *binding)
            require(key not in used, where + " repeats the target of another shortcut in " + use)
            used.add(key)

    def check_instance_and_overrides(entry, where):
        instance_id = entry["instance"]
        require(isinstance(instance_id, str) and instance_id in by_id, where + " references an unknown instance")
        if routed_instances is not None:
            require(instance_id in routed_instances, where + " references an instance that is not used on any route")
        instance = by_id[instance_id]
        reference = instance["node"]
        overrides = entry.get("instancesByUse", {})
        if "instancesByUse" in entry:
            require(isinstance(overrides, dict) and overrides and overrides.keys() <= modes,
                    where + ".instancesByUse must contain known capture uses")
        for target in overrides.values():
            require(isinstance(target, str) and target in by_id and by_id[target]["node"] == reference
                    and (routed_instances is None or target in routed_instances),
                    where + ".instancesByUse must reference a routed instance of the same node version")
        return instance_id, instance, reference, overrides

    host_properties = {"durationSeconds", "dualCameraLayout", "segmentTemplate"}
    node_properties = {"enabled", "poseSelect", "poseOpacity", "poseRandom"}
    for index, setting in enumerate(settings):
        where = f"quickSettings[{index}]"
        if "property" in setting:
            prop = setting["property"]
            require(isinstance(prop, str) and prop.strip() and prop not in {"rawTone", "rawLocalTone", "rawSharpness"},
                    where + " requires a nonempty exchange property")
            require(prop not in (host_properties if "instance" in setting else node_properties),
                    where + " property does not match the target")
        if "instance" not in setting:
            object_fields(setting, {"property"}, {"title"}, where)
            if setting["property"] in ("dualCameraLayout", "segmentTemplate"):
                require(layout_property is not None
                        and setting["property"] == layout_property,
                        where + " must match the recipe's dualCamera or segmentedCapture capture")
            elif setting["property"] == "durationSeconds":
                require(timed_video, where + " must reference the configured timed video input")
            target = ("input", setting["property"])
            require(target not in defaults, where + " repeats a capture shortcut")
            defaults.add(target)
            continue
        object_fields(setting, {"instance"}, {"title", "parameter", "property", "instancesByUse"}, where)
        instance_id, instance, reference, overrides = check_instance_and_overrides(setting, where)
        parameter = setting.get("parameter")
        if "parameter" in setting:
            require("property" not in setting and isinstance(parameter, str) and parameter in instance["parameters"],
                    where + " references an unknown parameter or specifies both a parameter and a property")
            require(all(parameter in by_id[target]["parameters"] for target in overrides.values()),
                    where + " references an unknown parameter on a per-use instance")
            root = f"nodes/{reference['id']}/{reference['version']}"
            if root in embedded:
                reason = quick_setting_restrictions(embedded[root][2], where).get(parameter)
                if reason:
                    raise Invalid(f"{where} {reason}")
            elif builtin_metadata is not None:
                metadata = builtin_metadata(reference) or {}
                require(metadata.get("mediaControls", {}).get(parameter) not in ("motionPhoto", "video"),
                        where + " motion selection requires node settings")
                # Older catalogs omit control details. Only an explicit restriction rules out a binding.
                spec = metadata.get("instanceParameters", {}).get(parameter, {})
                require(spec.get("quickSetting") is not False,
                        f"{where} cannot bind {parameter} directly on {reference['id']} {reference['version']}")
            binding = ("parameter", parameter)
        else:
            prop = setting.get("property")
            require(prop is not None, where + " must reference a parameter or a property")
            if prop not in node_properties:
                register_target(instance_id, overrides, ("property", prop), where)
                continue
            root = f"nodes/{reference['id']}/{reference['version']}"
            require(instance_id not in conversion_instances and (root not in embedded or "conversion" not in embedded[root][1]),
                    where + " must link to a supported node property")
            if prop == "enabled":
                require(instance_id not in assist_instances and not any(i in assist_instances for i in overrides.values()),
                        where + " enabled requires a processing node")
            else:
                if root in embedded:
                    definition = embedded[root][1]
                    count = len(definition.get("poseGuide", {}).get("items", []))
                else:
                    metadata = builtin_metadata(reference) if builtin_metadata is not None else {}
                    # The public checker has no built-in catalog. The app validates those definitions at import.
                    count = metadata.get("overlayItemCount", 0) if metadata else None
                if count is not None:
                    require(count >= (2 if prop == "poseRandom" else 1), where + " requires a matching overlay with enough items")
            binding = ("property", prop)
        register_target(instance_id, overrides, binding, where)


# Original media


def check_original(files):
    warnings = []
    manifest_raw = files[MANIFEST]
    manifest = read_json(manifest_raw, MANIFEST)
    object_fields(manifest, {"type", "id", "version", "assets", "license", "files"},
                  {"abi", "title", "author", "cover"}, MANIFEST)
    require(manifest["type"] == TYPES["original"], "type must be ai.oude.original")
    if "abi" in manifest:
        require(is_int(manifest["abi"]) and manifest["abi"] == 1,
                f"{MANIFEST} original media packages do not use abi; only legacy abi 1 is accepted")
    check_identity("original", manifest["id"], manifest["version"], MANIFEST)
    if "author" in manifest:
        check_author(manifest["author"], MANIFEST)
    require("title" not in manifest or isinstance(manifest["title"], str) and manifest["title"].strip(), "title must not be empty")
    common = {path: data for path, data in files.items() if path != MANIFEST}
    check_file_table(manifest["files"], common, MANIFEST)
    require(all(path == COVER or path.startswith(("originals/", "licenses/")) for path in common),
            "Files outside the original media directories")
    if "cover" in manifest or COVER in common:
        require(manifest.get("cover") == COVER, "If a cover is present, cover must be media/cover.jpg")
        check_cover(common, "Original media", (1280, 960), warnings)
    require(isinstance(manifest["license"], str) and manifest["license"].startswith("licenses/")
            and manifest["license"] in common, "license must name a file in the package's licenses/")
    assets = manifest["assets"]
    require(isinstance(assets, list) and 1 <= len(assets) <= 32, "assets must contain 1 to 32 entries")
    groups, listed = {}, set()
    for index, asset in enumerate(assets):
        where = f"assets[{index}]"
        object_fields(asset, {"file", "kind", "source"}, {"inputSource", "group", "width", "height", "orientation",
                                                          "duration"}, where)
        path = asset["file"]
        require(isinstance(path, str) and path.startswith("originals/") and path in common and path not in listed,
                where + " references a duplicate original or a file outside originals/")
        listed.add(path)
        require(asset["kind"] in ASSET_KINDS, where + " has an invalid kind")
        require(isinstance(asset["source"], str) and asset["source"].strip(), where + " source must not be empty")
        require("inputSource" not in asset or isinstance(asset["inputSource"], str), where + ".inputSource must be a string")
        if "inputSource" in asset:
            if asset["inputSource"] not in SOURCES:
                warnings.append(f"{where} has an unrecognized inputSource. The app inspects the original file")
            elif asset["kind"] == "photo":
                require(asset["inputSource"] != "log", where + " photo asset cannot use inputSource log")
            else:
                require(asset["inputSource"] not in ("raw", "linear-raw"),
                        where + f" {asset['kind']} asset cannot use inputSource {asset['inputSource']}")
        for field in ("width", "height"):
            require(field not in asset or is_int(asset[field]) and asset[field] > 0, f"{where}.{field} must be a positive integer")
        if "orientation" in asset:
            allowed = range(1, 9) if asset["kind"] != "video" else (0, 90, 180, 270)
            require(is_int(asset["orientation"]) and asset["orientation"] in allowed, where + ".orientation is invalid")
        if "duration" in asset:
            require(asset["kind"] in ("video", "embeddedMotionPhoto"),
                    where + ".duration is valid only for video and embeddedMotionPhoto")
            require(is_number(asset["duration"]) and asset["duration"] > 0, where + ".duration must be finite positive seconds")
        if "group" in asset:
            require(asset["kind"] != "embeddedMotionPhoto", where + " embedded motion photo must omit group")
            group = asset["group"]
            object_fields(group, {"id", "role"}, set(), where + ".group")
            require(isinstance(group["id"], str) and re.fullmatch(r"[a-z0-9-]+", group["id"])
                    and group["role"] in ("still", "motion"), where + ".group is invalid")
            require((group["role"], asset["kind"]) in (("still", "photo"), ("motion", "video")),
                    where + " group requires photo for still and video for motion")
            groups.setdefault(group["id"], []).append(group["role"])
    for group, roles in groups.items():
        require(sorted(roles) == ["motion", "still"], f"Group {group} requires exactly one still and one motion asset")
    unused = {path for path in common if path.startswith("originals/")} - listed
    require(not unused, "originals/ contains files not referenced by assets: " + ", ".join(sorted(unused)[:5]))
    return {"kind": "original", "id": manifest["id"], "version": manifest["version"], "digest": sha(manifest_raw),
            "warnings": warnings}


# Command line


def _check_tiff_privacy(tiff, depth):
    """Walk the TIFF directory graph, including preview images in DNG and EXIF."""
    require(depth <= 4 and len(tiff) >= 8 and tiff[:2] in (b"II", b"MM"), "Invalid or nested TIFF header")
    order = "<" if tiff[:2] == b"II" else ">"
    version, first = struct.unpack_from(order + "HI", tiff, 2)
    require(version == 42 and first >= 8, "Invalid TIFF version or root")
    pending, visited = [first], set()
    remaining = len(tiff)

    def values(entry, field, count, pointer, *, link=False):
        require(field in ((4, 13) if link else (3, 4)) and 0 < count <= (256 if link else 65536),
                "Invalid TIFF offset or size array")
        size = count * (2 if field == 3 else 4)
        start = entry + 8 if size <= 4 else pointer
        require(8 <= start <= len(tiff) - size, "Truncated TIFF values")
        return struct.unpack_from(order + str(count) + ("H" if field == 3 else "I"), tiff, start)

    while pending:
        offset = pending.pop()
        require(8 <= offset <= len(tiff) - 2 and offset not in visited and len(visited) < 256,
                "Invalid or repeated TIFF directory")
        visited.add(offset)
        count = struct.unpack_from(order + "H", tiff, offset)[0]
        end = offset + 2 + count * 12
        require(end + 4 <= len(tiff), "Truncated TIFF directory")
        preview = {}
        for entry in range(offset + 2, end, 12):
            tag, field, n, pointer = struct.unpack_from(order + "HHII", tiff, entry)
            require(tag not in (0x8825, 0xC62F, 0x013B, 0xA430, 0xA431, 0xA435),
                    f"Sensitive EXIF/TIFF tag 0x{tag:04X}")
            require(tag not in (0x83BB, 0x8649) or not n, "Remove unverified TIFF IPTC or Photoshop metadata")
            if tag in (0x8769, 0xA005, 0x014A):
                require(tag == 0x014A or n == 1, "Invalid TIFF directory link")
                pending.extend(values(entry, field, n, pointer, link=True))
                require(len(pending) <= 256, "Too many linked TIFF directories")
            elif tag in (273, 279, 324, 325, 513, 514):
                require(tag not in preview, "Duplicate TIFF preview field")
                preview[tag] = values(entry, field, n, pointer)
        following = struct.unpack_from(order + "I", tiff, end)[0]
        if following:
            pending.append(following)
        for address, length in ((273, 279), (324, 325), (513, 514)):
            offsets, sizes = preview.get(address, ()), preview.get(length, ())
            require(len(offsets) == len(sizes), "Incomplete TIFF preview")
            for start, size in zip(offsets, sizes):
                require(start + size <= len(tiff), "Truncated TIFF preview")
                if tiff[start:start + 2] == b"\xff\xd8":
                    remaining -= size
                    require(0 < size and remaining >= 0, "Invalid TIFF preview size")
                    _check_jpeg_privacy(bytes(tiff[start:start + size]), depth + 1)
                else:
                    require(address != 513, "Unrecognized TIFF thumbnail")


def _check_jpeg_privacy(data, depth=0, *, motion=False):
    require(depth <= 4, "Too many nested JPEG previews")
    for marker, body, _, end in jpeg_segment_ranges(data, original=True):
        if marker == 0xE0 and body.startswith(b"JFXX"):
            require(body.startswith(b"JFXX\0\x10"), "Unverified JFXX thumbnail")
            _check_jpeg_privacy(body[6:], depth + 1)
        elif marker == 0xE1 and body.startswith(b"Exif"):
            require(body.startswith(b"Exif\0\0"), "Malformed JPEG EXIF")
            _check_tiff_privacy(body[6:], depth)
        elif marker == 0xED:
            check_photoshop_resources(body)
        elif marker == 0xD9:
            if motion:
                _check_iso_original(data, end, photo=False)
            else:
                require(end == len(data) or (depth and not any(memoryview(data)[end:])),
                        "Unverified JPEG trailer")


def _check_heif(data):
    """Resolve local HEIF items. Read EXIF only inside its declared extent."""
    def boxes(start, end):
        result = {}
        last = start
        for index, (tag, a, b) in enumerate(_mp4_boxes(data, start, end)):
            require(index < 4096, "Too many HEIF boxes")
            result.setdefault(tag, []).append((a, b))
            last = b
        require(last == end, "Truncated HEIF box")
        return result

    def one(table, tag, minimum):
        items = table.get(tag, ())
        require(len(items) == 1 and items[0][1] - items[0][0] >= minimum, f"Invalid HEIF {tag!r}")
        return items[0]

    top = boxes(0, len(data))
    require(len(top.get(b"mdat", ())) <= 64, "Too many HEIF media containers")
    a, b = one(top, b"meta", 4)
    meta = boxes(a + 4, b)
    a, _ = one(meta, b"hdlr", 12)
    require(data[a + 8:a + 12] == b"pict", "Expected HEIF image handler")
    a, b = one(meta, b"pitm", 6)
    require(data[a] in (0, 1) and b - a == 6 + 2 * data[a], "Invalid HEIF primary item")
    primary = int.from_bytes(data[a + 4:b], "big")
    a, b = one(meta, b"iinf", 6)
    start = a + (8 if data[a] else 6)
    require(start <= b, "Truncated HEIF item count")
    entries = boxes(start, b).get(b"infe", ())
    require(len(entries) == int.from_bytes(data[a + 4:start], "big"), "Invalid HEIF item count")
    types = {}
    for a, b in entries:
        require(b - a >= 13 and data[a] in (2, 3), "Unsupported HEIF item description")
        pos = a + (6 if data[a] == 2 else 8)
        item = int.from_bytes(data[a + 4:pos], "big")
        require(pos + 7 <= b and item not in types and data[pos:pos + 2] == b"\0\0",
                "Truncated, duplicate or protected HEIF item")
        types[item] = data[pos + 2:pos + 6]
    require(primary and types.get(primary) in (b"hvc1", b"grid", b"jpeg", b"av01", b"iden", b"iovl", b"tmap"),
            "Missing HEIF primary image")

    pos, end = one(meta, b"iloc", 8)
    version = data[pos]
    widths = (data[pos + 4] >> 4, data[pos + 4] & 15, data[pos + 5] >> 4, data[pos + 5] & 15)
    require(version <= 2 and all(w in (0, 4, 8) for w in widths), "Unsupported HEIF location fields")
    offset_size, length_size, base_size, index_size = widths
    pos += 6

    def take(width):
        nonlocal pos
        require(pos + width <= end, "Truncated HEIF item location")
        pos += width
        return int.from_bytes(data[pos - width:pos], "big")

    id_size = 4 if version == 2 else 2
    count = take(id_size)
    require(count == len(types), "Missing HEIF item locations")
    remaining = len(data)
    for _ in range(count):
        kind = types.pop(take(id_size), None)
        method = take(2) if version else 0
        require(kind and method in (0, 1) and take(2) == 0, "Unknown or external HEIF item")
        base = take(base_size)
        area = [one(meta, b"idat", 1)] if method else top.get(b"mdat", ())
        if method:
            base += area[0][0]
        extents = take(2)
        require(1 <= extents <= 256 and (extents == 1 or kind not in (b"Exif", b"jpeg", b"mime")),
                "Unverified HEIF item extents")
        for _ in range(extents):
            if version:
                take(index_size)
            start = base + take(offset_size)
            size = take(length_size)
            stop = start + size
            require(size and any(a <= start and stop <= b for a, b in area), "Invalid HEIF item range")
            if kind in (b"Exif", b"jpeg"):
                remaining -= size
                require(remaining >= 0, "Excessive HEIF metadata")
                if kind == b"Exif":
                    require(size >= 12, "Truncated HEIF EXIF")
                    tiff = start + 4 + int.from_bytes(data[start:start + 4], "big")
                    _check_tiff_privacy(memoryview(data)[tiff:stop], 0)
                else:
                    _check_jpeg_privacy(data[start:stop])
    require(pos == end, "Unexpected HEIF location data")


def _check_iso_original(data, start, *, photo):
    """Distinguish a still HEIF item from a movie using box boundaries and handlers."""
    def children(parent, kind):
        return ((s, e) for tag, s, e in _mp4_boxes(data, *parent) if tag == kind)

    top = (start, len(data))
    tag, pos, end = next(_mp4_boxes(data, *top), (None, 0, 0))
    require(tag == b"ftyp" and 8 <= end - pos <= 4096 and (end - pos) % 4 == 0, "Invalid media file type")
    if photo:
        brands = {data[pos:pos + 4], *(data[i:i + 4] for i in range(pos + 8, end, 4))}
        require(brands & {b"heic", b"heix", b"heim", b"heis", b"mif1", b"miaf"}, "Expected HEIF image brand")
        return _check_heif(data)
    has_data = any(e > s for s, e in children(top, b"mdat"))
    require(has_data and any(e - s >= 12 and data[s + 8:s + 12] == b"vide"
                             for movie in children(top, b"moov") for track in children(movie, b"trak")
                             for media in children(track, b"mdia") for s, e in children(media, b"hdlr")),
            "Missing video track or media data")


def _check_webp_privacy(data):
    require(data[:4] == b"RIFF" and data[8:12] == b"WEBP"
            and int.from_bytes(data[4:8], "little") + 8 == len(data), "Invalid WebP container")

    def check_chunks(cursor, limit, *, frame=False):
        while cursor < limit:
            require(cursor + 8 <= limit, "Truncated WebP metadata")
            tag, size = struct.unpack_from("<4sI", data, cursor)
            start = cursor + 8
            cursor = start + size + (size & 1)
            require(cursor <= limit, "Invalid WebP chunk size")
            require(tag not in (b"EXIF", b"XMP "), "Remove WebP EXIF and XMP before sharing")
            if not frame and tag == b"ANMF":
                # Frame payloads can contain private chunks after the image.
                require(size >= 16, "Truncated WebP frame header")
                check_chunks(start + 16, start + size, frame=True)
            else:
                require(tag in (b"VP8 ", b"VP8L", b"ALPH") or (not frame and tag in (b"VP8X", b"ICCP", b"ANIM")),
                        f"Remove unverified WebP metadata {tag!r} before sharing")

    check_chunks(12, len(data))


def scan_original_privacy(name, data, *, kind=None):
    """Check known binary and textual location markers across the whole original, including motion tails."""
    try:
        return _scan_original(name, data, kind)
    except Invalid as error:
        return [f"{name}: {error}"]


def _scan_original(name, data, kind):
    issues = []
    suffix = Path(name).suffix.lower()
    jpeg = data.startswith(b"\xff\xd8")
    tiff = data.startswith((b"II*\x00", b"MM\x00*"))
    png = data.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
    iso = data[4:8] == b"ftyp"
    if kind == "embeddedMotionPhoto" and not jpeg:
        return [f"{name}: cannot verify the embedded movie"]
    if jpeg and suffix in (".jpg", ".jpeg") and kind == "image":
        _, metadata = inspect_jpeg_cover(data, repository=True)
        if metadata:
            return [f"{name}: {item}" for item in metadata]
    elif jpeg and suffix in (".jpg", ".jpeg") and kind != "video":
        _check_jpeg_privacy(data, motion=kind == "embeddedMotionPhoto")
    elif tiff and suffix in (".dng", ".tif", ".tiff") and kind != "video":
        _check_tiff_privacy(data, 0)
    elif kind == "image" and suffix == ".webp":
        _check_webp_privacy(data)
    elif png and suffix == ".png" and kind != "video":
        check_static_png_chunks(data, name)
        cursor = 8
        while cursor < len(data):
            size, chunk = struct.unpack_from(">I4s", data, cursor)
            if chunk == b"eXIf":
                require(kind != "image", "Remove PNG EXIF before sharing")
                _check_tiff_privacy(data[cursor + 8:cursor + 8 + size], 0)
            elif kind == "image" and chunk == b"iCCP":
                pass  # Preserve the color profile of an imported image.
            elif chunk not in (b"IHDR", b"PLTE", b"IDAT", b"IEND", b"tRNS", b"gAMA", b"cHRM",
                               b"sRGB", b"sBIT", b"pHYs", b"bKGD", b"cICP", b"mDCV", b"cLLI"):
                return [f"{name}: remove unverified PNG metadata {chunk!r} before release"]
            cursor += 12 + size
    elif iso and suffix in (".heic", ".heif") and kind != "video":
        _check_iso_original(data, 0, photo=True)
    elif iso and suffix in (".mov", ".mp4", ".m4v") and kind in (None, "video"):
        _check_iso_original(data, 0, photo=False)
    else:
        return [f"{name}: unsupported or mismatched original for privacy inspection"]
    # Inspect the complete byte stream, including an appended video. Bound temporary
    # storage even for large movies and include markers crossing chunk boundaries.
    step = 1 << 20
    for offset in range(0, len(data), step):
        start = max(0, offset - 8)
        window = data[start:offset + step + 256].lower()
        for marker in (b"latitude", b"longitude", b"locationcreated", b"locationshown",
                       b"cameraserialnumber", b"bodyserialnumber", b"cameraownername", b"lensserialnumber",
                       b"\xa9xyz", b"com.apple.quicktime.location", b"com.android.location", b"iso6709",
                       b"com.apple.quicktime.camera.identifier"):
            if marker in window:
                return [f"{name}: sensitive metadata marker {marker!r}"]
        if re.search(rb"(?:[<\s])(?:[a-z_][\w.-]{0,120}:)?(?:gps[\w.-]*|city|state|country(?:code|name)?|"
                     rb"location(?:name)?|sublocation|provincestate|worldregion|countryprimarylocation(?:name|code)|"
                     rb"contentlocation(?:name|code))(?=[\s=/>])", window):
            return [f"{name}: location metadata in XMP"]
        # 3GPP location box, including zero-sized (to EOF) and extended-size boxes.
        pos = window.find(b"loci")
        while pos >= 0:
            if pos >= 4:
                # Read binary lengths from the original, never from the case-folded text.
                box = start + pos - 4
                size = int.from_bytes(data[box:box + 4], "big")
                if size in (0, 1) or 8 <= size <= len(data) - box:
                    return [f"{name}: 3GPP location metadata"]
            pos = window.find(b"loci", pos + 4)
    return list(dict.fromkeys(issues))


def check_package(path, *, official=False, official_nodes=None, release=False):
    try:
        return inspect_package(path, official=official, official_nodes=official_nodes, release=release)
    except (TypeError, AttributeError, KeyError, IndexError, ValueError, zlib.error, BadZipFile, RecursionError) as error:
        if isinstance(error, Invalid):
            raise
        # Bad field types and structures reject the entire package.
        raise Invalid(f"Invalid manifest field type or package structure ({type(error).__name__}: {error})") from None


TRIAL_RECIPE_LICENSE = "The recipe creator has not specified a license for their contributions."
TRIAL_RECIPE_COVER = "Author-supplied 1280x960 cover image for recipe "


def notice_text(data, key):
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise Invalid(key + ": expected a UTF-8 notice") from None
    require(any(c.isprintable() and not c.isspace() for c in text), key + ": missing or empty notice")
    require(TRIAL_RECIPE_LICENSE not in text, key + ": supply the recipe terms with --license")
    require(TRIAL_RECIPE_COVER not in text, key + ": supply cover credits and terms with --cover-notice")
    return text


def check_release_notices(files, prefix="", *, nodes=(), cover=True):
    """Follow verified package references, including nodes embedded in recipes."""
    record = read_json(files[prefix + MANIFEST], prefix + MANIFEST)
    paths = [record["license"]]
    if cover:
        require(record["license"] != "licenses/cover.txt", prefix + "Provide separate license and cover notices")
        paths.append("licenses/cover.txt")
    for path in paths:
        key = prefix + path
        notice_text(files.get(key, b""), key)
    for node in nodes:
        check_release_notices(files, f"{prefix}nodes/{node['id']}/{node['version']}/")


COMMON_NOT_CHECKED = (
    "Program compilation and execution (including WGSL source and bindings, WASM signatures and instructions)",
    "Image and media decoding",
    "Font contents and the device memory budget for materials",
    "Image quality, performance, and delivery for all four uses",
    "HDR rendering: SDR base versus control at fixed input, and source highlight gain at fixed headroom",
)


def recipe_not_checked(report):
    not_checked = list(COMMON_NOT_CHECKED)
    not_checked.append("Full metadata review and visible private details in recipe photos and movies")
    not_checked.append("Live Photo source alignment, mapped key frame, and state at that frame")
    if report["uncheckedParallelGeometry"]:
        not_checked.append("Main video route geometry for built-in nodes without geometry in the catalog. The app checks at import")
    if report["uncheckedConversionTailRuntime"]:
        not_checked.append("Run-time input availability for effects downstream of conversion nodes and plan compatibility for built-in effects. The app checks at import")
    if report["officialNodes"]:
        for node in report["officialNodes"]:
            if node["parameterCheck"] != "values":
                not_checked.append(f"Built-in parameter keys, values and material availability for {node['id']} {node['version']}")
        not_checked.append("Shortcut behavior and runtime compatibility of built-in nodes")
        if any(node["builtin"] is None for node in report["officialNodes"]):
            not_checked.append("Availability of referenced built-in node versions. The app checks at import")
    return not_checked


def inspect_package(path, *, official=False, official_nodes=None, release=False):
    """The official workflow requires both app languages and permits reserved node IDs."""
    path = Path(path)
    require(not path.is_symlink() and path.is_file(), "Expected a regular G4 file")
    kind = KINDS.get(path.suffix.lower())
    require(kind is not None, "Extension must be .g4n, .g4r, or .g4o")
    require(path.stat().st_size <= LIMITS[kind] + (64 << 20), "File exceeds the size limit")
    data = path.read_bytes()
    files = read_entries(data, kind)
    require(MANIFEST in files, "Missing manifest.json at the package root")
    catalog = official_node_catalog(official_nodes) if kind == "recipe" else None
    notes = []
    not_checked = list(COMMON_NOT_CHECKED)
    if kind == "node":
        report, _, _ = check_node(files, official=official, third_party=not official)
    elif kind == "recipe":
        report = check_recipe(files, official=official, catalog=catalog)
        not_checked = recipe_not_checked(report)
        report.pop("uncheckedParallelGeometry")
        report.pop("uncheckedConversionTailRuntime")
    else:
        report = check_original(files)
        not_checked = [
            "Decoding originals and verifying their actual input sources, orientation, and timing",
            "Live Photo pairing metadata and key time, including embedded motion",
            "Import and recipe support on the target device",
        ]
    report["warnings"] = notes + report["warnings"]
    if release:
        require(not report["warnings"], "Release requires zero warnings: " + "; ".join(report["warnings"]))
        check_release_notices(files, nodes=report.get("nodes", ()), cover=kind != "original")
        covers = [COVER] if COVER in files else []
        if kind == "recipe":
            covers.extend(f"nodes/{node['id']}/{node['version']}/{COVER}" for node in report["nodes"])
        for name in covers:
            _, issues = inspect_jpeg_cover(files[name], repository=True)
            require(not issues, f"{name}: " + "；".join(issues))
        if kind == "original":
            privacy_issues = []
            for asset in read_json(files[MANIFEST], MANIFEST)["assets"]:
                entry = asset["file"]
                privacy_issues.extend(scan_original_privacy(entry, files[entry], kind=asset["kind"]))
            not_checked.append("Full metadata review of each original and embedded stream with ExifTool")
            require(not privacy_issues, "Original media privacy scan failed: " + "; ".join(privacy_issues))
        report["releaseGate"] = "passed"
    report.update({"bytes": len(data), "sha256": sha(data), "files": len(files),
                   "creator": creator_identity(official_nodes),
                   "scope": "g4-structure-manifest-and-file-identity",
                   "notChecked": not_checked})
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("package", nargs="?", help="G4 package to check (.g4n, .g4r, or .g4o)")
    parser.add_argument("--identity", action="store_true", help="Print the Creator release, checker and rules identity")
    parser.add_argument("--release", action="store_true",
                        help="Require notices, clean covers and no warnings. Check recipe materials and originals for privacy risks")
    parser.add_argument("--official", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--official-nodes", type=Path, metavar="JSON", help=argparse.SUPPRESS)
    options = parser.parse_args()
    try:
        if options.identity:
            if options.package or options.release or options.official:
                parser.error("--identity does not accept a package or release options")
            report = creator_identity(options.official_nodes)
        else:
            if not options.package:
                parser.error("provide a package or use --identity")
            report = check_package(options.package, official=options.official,
                                   official_nodes=options.official_nodes, release=options.release)
    except Invalid as error:
        print("Invalid package: " + str(error), file=sys.stderr)
        sys.exit(1)
    except OSError as error:
        print("Could not read: " + str(error), file=sys.stderr)
        sys.exit(2)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
