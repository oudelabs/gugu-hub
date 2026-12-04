#!/usr/bin/env python3
# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Required Notice: Copyright (c) 2026 杭州偶得网络科技有限公司
"""Validate the contents, manifest, and file identities of G4 node, recipe, and original media packages.

Applies the static rules for the G4 package format, node runtime, recipes, and original media.
This check does not compile node programs, execute them, or decode images.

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
import stat
import struct
import sys
import zlib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile

KINDS = {".g4n": "node", ".g4r": "recipe", ".g4o": "original"}
TYPES = {"node": "ai.oude.node", "recipe": "ai.oude.recipe", "original": "ai.oude.original"}
LIMITS = {"node": 256 << 20, "recipe": 256 << 20, "original": 2 << 30}
PATH_LIMITS = {"node": 255, "recipe": 512, "original": 255}
MAX_ENTRIES = 10_000
MAX_RECIPE_ROUTE_NODES = 16
MANIFEST = "manifest.json"
COVER = "media/cover.jpg"
SUPPORTED_ABI = 2

NODE_CATEGORIES = {"adjust", "film", "optics", "portrait", "creative", "info", "other"}
RECIPE_CATEGORIES = {"beauty", "color", "vintage", "optics", "art", "decor"}
SOURCES = {"system", "raw", "linear-raw", "log"}
UNITS = {"%", "°", "EV", "K", "ref px", "×", "s"}
CONTROLS = {"number": "slider", "integer": "slider", "boolean": "toggle", "choice": "picker",
            "color": "color", "point": "point", "curve": "curve", "text": "textField", "material": "file"}
# Additional control types supported for each parameter type.
EXTRA_CONTROLS = {"point": {"crop", "layout"}, "number": {"layout"}}
KNOWN_CONTROLS = set(CONTROLS.values()) | {control for controls in EXTRA_CONTROLS.values() for control in controls}
CURVE_POINTS = 16
CURVE_GAP = 0.01
ASPECT = re.compile(r"free|original|[1-9][0-9]{0,3}-[1-9][0-9]{0,3}")
MATERIALS = {"image": {".png", ".jpg", ".jpeg", ".webp"}, "numericImage": {".png"},
             "lut3d": {".cube", ".png"}, "buffer": {".f32"}, "font": {".ttf", ".otf"}}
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
ANALYZED = {"face.landmarks", "face.mesh", "person.mask", "foreground.mask", "skin.mask", "sky.mask", "depth.map"}
SEMANTICS = {"capture.datetime", "capture.random", "capture.exif", "capture.exposure", "capture.source", "capture.location",
             "camera.state", "image.presentation", "image.inputDomain", "image.headroom", "device.gravity", "device.acceleration",
             "device.rotationRate", "device.attitude", "device.heading", "audio.samples", "audio.levels",
             "face.landmarks", "face.mesh", "recipe.rawExposure"} | TEXTURED | EVENTS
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
ABI_LAYOUTS = {1: "8263fb70edd4bc232e767cb46f9fd0bc942ed6b8a74cb5c20dead99d8972731e"}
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
    """Hash layouts found above this script's directory, falling back to the built-in digests."""
    here = Path(__file__).resolve().parent
    name = f"g4-abi-{abi}.wgsl"
    for candidate in (here.parent / "schemas" / name, here.parent / "references" / name, here / name):
        if candidate.is_file():
            return sha(canonical_wgsl(candidate.read_text(encoding="utf-8")))
    return ABI_LAYOUTS.get(abi)


# WASM modules


def leb(data, offset):
    value = shift = 0
    while True:
        require(offset < len(data) and shift < 35, "Invalid WASM integer encoding")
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
    while offset < len(data):
        section = data[offset]
        size, offset = leb(data, offset + 1)
        end = offset + size
        require(end <= len(data), where + " section extends beyond the module")
        if section == 2:
            imports, _ = leb(data, offset)
        elif section == 5:
            count, cursor = leb(data, offset)
            for _ in range(count):
                flags, cursor = leb(data, cursor)
                minimum, cursor = leb(data, cursor)
                maximum = None
                if flags & 1:
                    maximum, cursor = leb(data, cursor)
                memories.append((flags, minimum, maximum))
        elif section == 7:
            count, cursor = leb(data, offset)
            for _ in range(count):
                length, cursor = leb(data, cursor)
                name = data[cursor:cursor + length].decode("utf-8")
                cursor += length
                kind = data[cursor]
                index, cursor = leb(data, cursor + 1)
                exports[name] = (kind, index)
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
    flags, _, maximum = memories[memory[1]]
    require(flags == 1 and maximum is not None and maximum <= 1024,
            where + " must declare a memory maximum of at most 1024 pages and use neither shared memory nor memory64")
    missing = sorted(name for name in required if exports.get(name, (None,))[0] != 0)
    require(not missing, where + " is missing exports: " + ", ".join(missing))


def require(condition, message):
    if not condition:
        raise Invalid(message)


OFFICIAL_NODES = "official-nodes.json"


def official_node_catalog(path=None):
    """Read the optional official node catalog as {node ID: {version: package digest}}.
        Without a catalog, identify official nodes by their reserved ID prefix and skip version lookup.

        Look in schemas/ and references/ under the script directory's parent."""
    if path is None:
        here = Path(__file__).resolve().parent.parent
        path = next((candidate for candidate in (here / "schemas" / OFFICIAL_NODES, here / "references" / OFFICIAL_NODES)
                     if candidate.is_file()), None)
        if path is None:
            return None
    path = Path(path)
    document = read_json(path.read_bytes(), path.name)
    require(isinstance(document, dict) and isinstance(document.get("nodes"), list), path.name + " must contain a nodes array")
    catalog = {}
    for item in document["nodes"]:
        require(isinstance(item, dict) and isinstance(item.get("id"), str) and NODE_ID.fullmatch(item["id"])
                and item["id"].startswith(OFFICIAL_PREFIX)
                and item["id"] not in catalog and isinstance(item.get("versions"), list) and item["versions"],
                path.name + " contains an invalid node entry")
        versions = {}
        for entry in item["versions"]:
            require(isinstance(entry, dict) and isinstance(entry.get("version"), str)
                    and NODE_VERSION.fullmatch(entry["version"]) and entry["version"] not in versions
                    and isinstance(entry.get("package"), str) and SHA256.fullmatch(entry["package"]),
                    f"{path.name} has an invalid version entry for {item['id']}")
            versions[entry["version"]] = entry["package"]
        catalog[item["id"]] = versions
    return catalog


def builtin_version(catalog, node_id, version):
    """Use the highest patch in the same series, or the nearest higher minor if that series is absent."""
    wanted = tuple(map(int, version.split(".")))
    candidates = [tuple(map(int, item.split("."))) for item in catalog.get(node_id, {})]
    candidates = [item for item in candidates if item[0] == wanted[0] and item[1] >= wanted[1]]
    best = min(candidates, key=lambda item: (item[1], -item[2]), default=None)
    if best is None or best < wanted:
        return None
    return ".".join(map(str, best))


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
            for item in value.values():
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)
        else:
            require(value is not None, where + " must not contain null")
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


def jpeg_segment_ranges(data):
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
    r"\b(?:fn|struct|alias|const|override)\s+([A-Za-z_][A-Za-z0-9_]*)\b"
    r"|\bvar(?:\s*<[^>]+>)?\s+([A-Za-z_][A-Za-z0-9_]*)\b"
)
WGSL_OUT_TEX_RE = re.compile(
    r"(?:@group\s*\(\s*0\s*\)\s*@binding\s*\(\s*2\s*\)|@binding\s*\(\s*2\s*\)\s*@group\s*\(\s*0\s*\))"
    r"\s*var\s+[A-Za-z_][A-Za-z0-9_]*\s*:\s*texture_storage_2d\s*<\s*([a-z0-9_]+)\s*,\s*write\s*>"
)


def check_wgsl_source(source_bytes, entry, expected_format, dispatch_modes, where):
    """Run lightweight WGSL structure checks without invoking a compiler."""
    try:
        text = source_bytes.decode("utf-8")
    except UnicodeDecodeError:
        require(False, where + " is not valid UTF-8 text")
    clean = canonical_wgsl(text).decode("utf-8")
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


def check_cover(files, where, dimensions, warnings):
    require(COVER in files, where + " is missing the cover at media/cover.jpg")
    data = files[COVER]
    width, height = dimensions
    require(len(data) <= 512 << 10 and jpeg_size(data) == dimensions,
            f"{where} cover must be a {width}×{height} JPEG, at most 512 KiB")
    notice = files.get("licenses/cover.txt", b"").decode("utf-8", "replace")
    if sha(data) in PLACEHOLDER_COVER_HASHES or PLACEHOLDER_COVER_RE.search(notice):
        warnings.append(f"{where} uses an autogenerated trial cover. Replace it with a representative rendered cover before release")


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


def check_abi(manifest, where):
    """Check the shared format and interface level for all three G4 package types."""
    require(is_int(manifest["abi"]) and 1 <= manifest["abi"] <= SUPPORTED_ABI,
            f"{where} abi must be 1 to {SUPPORTED_ABI}. Higher levels require newer tools and app")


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


def check_localizations(manifest, files, keys, where, *, official=False, first_use_hint=None, nonempty_default_keys=()):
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
            blank = {key for key in nonempty_default_keys if not strings.get(key, "").strip(HINT_WHITESPACE)}
            require(not blank, where + " has empty shortcut names in the default language: " + ", ".join(sorted(blank)[:5]))
        if official and tag.lower() in {"en", "zh-hans"}:
            missing = {key for key in keys if not strings.get(key, "").strip()}
            require(not missing, where + f" official {tag} localization has missing or blank strings: " + ", ".join(sorted(missing)[:5]))


# Nodes


def indexed_material(parameter):
    default = parameter.get("default")
    if parameter.get("type") == "material" and isinstance(default, dict) and "index" in default:
        return default
    return None


def check_parameter_value(parameter, value, where, materials=None):
    """Check parameter values. The materials resolver is None for node defaults."""
    kind = parameter["type"]
    if kind in ("number", "integer"):
        require(is_number(value) and (kind == "number" or is_int(value))
                and parameter["min"] <= value <= parameter["max"], where + " is out of range or has the wrong type")
    elif kind == "boolean":
        require(type(value) is bool, where + " must be a boolean")
    elif kind == "choice":
        require(value in {option["value"] for option in parameter["options"]}, where + " is not a valid option")
    elif kind == "color":
        require(isinstance(value, list) and len(value) == 4 and all(map(is_number, value)), where + " must be [r, g, b, a]")
    elif kind == "point":
        require(isinstance(value, list) and len(value) == 2 and all(map(is_number, value)), where + " must be [x, y]")
        if parameter.get("control", {}).get("type") == "crop":
            require(all(0 <= coordinate <= 1 for coordinate in value), where + " crop center coordinates must be in 0…1")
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
        is_photo = parameter["kind"] == "image" and "control" in parameter
        if is_photo and value == "unselected":
            return
        is_png_lut = parameter["kind"] == "lut3d"
        if materials is None:
            require(not is_photo, where + " user photo must default to unselected")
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
        object_fields(value, {"package", "path"}, {"layout"}, where)
        require(value["package"] in ("recipe", "node"), where + ".package must be recipe or node")
        require(not is_photo or value["package"] == "recipe", where + " user photo must come from the recipe")
        check_material_path(parameter, value["path"], where)
        png = is_png_lut and value["path"].endswith(".png")
        require(("layout" in value) == png and (not png or value["layout"] in LUT_LAYOUTS),
                where + " layout is required for PNG LUTs and forbidden for other materials")
        materials(value["package"], value["path"], where)


def check_material_path(parameter, path, where):
    require(isinstance(path, str) and "." in path, where + " has an invalid material path")
    require(path[path.rindex("."):] in parameter["accept"], where + " extension is not allowed by accept")


def check_parameter(parameter, where, names):
    require(isinstance(parameter, dict), where + " must be an object")
    kind = parameter.get("type")
    fields = {
        "number": ({"min", "max"}, {"step", "unit"}), "integer": ({"min", "max"}, {"step", "unit"}),
        "boolean": (set(), set()), "choice": ({"options"}, set()), "color": (set(), set()),
        "point": (set(), set()), "curve": (set(), set()), "text": ({"maxLength"}, set()),
        "material": ({"kind", "accept"}, {"runWhenUnselected"}),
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
            object_fields(option, {"value", "code", "title"}, {"swatch"}, where + ".options[]")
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
    if "control" in parameter:
        control = parameter["control"]
        require(isinstance(control, dict), where + ".control must be an object")
        extra = {kind for kind in ("crop", "layout") if control.get("type") == kind}
        optional = {"encodings", "unselectedPhoto"} if control.get("type") == "file" else set()
        if kind == "color" and control.get("type") == "color":
            optional.add("presets")
        object_fields(control, {"type", "title"} | extra, {"description", "group", "visibleWhen"} | optional,
                      where + ".control")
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
    selection = indexed_material(parameter)
    if selection is not None:
        object_fields(selection, {"index", "items"}, set(), where + ".default")
        require("control" not in parameter and "runWhenUnselected" not in parameter and parameter["kind"] != "font",
                where + " indexed material must be a GPU material without a control")
        require(isinstance(selection["index"], str) and NAME.fullmatch(selection["index"]),
                where + ".default.index must name a parameter or numeric output")
        require(isinstance(selection["items"], list) and selection["items"], where + ".default.items must be a nonempty array")
        paths = {check_parameter_value(parameter, item, f"{where}.default.items[{i}]")
                 for i, item in enumerate(selection["items"])}
        require(all(path.startswith("materials/") for path in paths), where + " indexed material must be under the node's materials/")
        return paths
    path = check_parameter_value(parameter, parameter["default"], where + ".default")
    return {path} if path is not None else set()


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


def check_control_condition(condition, parameters, where):
    object_fields(condition, {"parameter", "values"}, set(), where)
    selector_id = condition["parameter"]
    selector = parameters.get(selector_id, {}) if isinstance(selector_id, str) else {}
    require(selector.get("type") == "choice" and "control" in selector
            and "visibleWhen" not in selector["control"], where + " must reference a choice parameter whose control is always visible")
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
        require(selector.get("type") == "choice" and "control" in selector
                and "visibleWhen" not in selector["control"],
                where + ".byParameter must reference a choice parameter whose control is always visible")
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


def is_passthrough_when_zero(manifest, values):
    """Detect zero-parameter pass-through so color-domain inference skips the node as the runtime does."""
    zero = manifest.get("passthroughWhenZero")
    if not zero:
        return False
    parameters = {item["id"]: item for item in manifest.get("parameters", [])}
    for name in zero:
        spec = parameters[name]
        val = values.get(name, spec["default"])
        kind = spec["type"]
        if kind in ("number", "integer"):
            if val != 0:
                return False
        elif kind == "boolean":
            if val is not False:
                return False
        elif kind == "choice":
            option = next((item for item in spec["options"] if item["value"] == val), None)
            if option is None or option["code"] != 0:
                return False
    return True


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
        encodings = parameter.get("control", {}).get("encodings")
        if encodings:
            in_id, out_id = encodings["input"], encodings["output"]
            in_val = values.get(in_id, parameters[in_id]["default"])
            out_val = values.get(out_id, parameters[out_id]["default"])
            return lut_encoding_domain(in_val, False), lut_encoding_domain(out_val, True)
    return "any", "preserve"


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
    encodings = parameter["control"]["encodings"]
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


def check_layout_control(parameter, parameters, where):
    """Validate layout control geometry and parameter references."""
    layout = parameter["control"]["layout"]
    require(isinstance(layout, dict), where + " must be an object")
    kind = layout.get("kind")
    if kind == "overlay":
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
    elif kind == "region":
        object_fields(layout, {"kind", "range"}, {"angle", "transition", "circleWhen"}, where)
        require(parameter["type"] == "point", where + " must be declared on a point parameter")
        if "circleWhen" in layout:
            check_control_condition(layout["circleWhen"], parameters, where + ".circleWhen")
    elif kind == "frame":
        object_fields(layout, {"kind"}, set(), where)
        require(parameter["type"] == "number" and parameter.get("unit") == "%" and
                0 < parameter["min"] <= parameter["max"] <= 100, where + " must be on a percent parameter with 0 < min <= max <= 100")
    else:
        raise Invalid(where + " kind must be overlay, region, or frame")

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


class Names:
    """Require unique names across the node's parameters, programs, plans, outputs, resources, and input aliases."""

    def __init__(self):
        self.seen = {}

    def add(self, name, where):
        require(isinstance(name, str) and NAME.fullmatch(name), where + " has an invalid name: " + str(name))
        require(name not in self.seen, f"Duplicate name {name} in the node ({self.seen.get(name)} and {where})")
        self.seen[name] = where


def check_template(template, parameters, where):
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
    require(isinstance(capabilities, list), where + ".capabilities must be an array")
    declared = {}
    for index, item in enumerate(capabilities):
        place = f"{where}.capabilities[{index}]"
        require(isinstance(item, dict), place + " must be an object")
        semantic = item.get("semantic")
        require(semantic in SEMANTICS, place + " has an unrecognized semantic: " + str(semantic))
        optional = {"whenNonzero", "requiredBy"}
        # Only check empty for inputs with empty results, and maximumAgeMilliseconds for analysis results.
        if semantic in ANALYZED:
            optional |= {"empty", "maximumAgeMilliseconds"}
        if semantic == "text.raster":
            optional.add("empty")
        if semantic in ("face.landmarks", "face.mesh"):
            optional.add("maximumResults")
        if semantic == "depth.map":
            optional.add("depthKind")
        required = {"alias", "semantic", "missing"}
        if semantic == "face.mesh":
            required.add("topology")
        if semantic == "text.raster":
            required |= {"text", "font", "fontSize"}
            optional.add("locale")
        object_fields(item, required, optional, place)
        names.add(item["alias"], place)
        require(item["missing"] in ("reject", "omit", "bypass"), place + " has an invalid missing policy")
        require(item.get("empty", "allow") in ("allow", "reject"), place + " has an invalid empty policy")
        age = item.get("maximumAgeMilliseconds", 0)
        require(is_int(age) and 0 <= age <= 120_000, place + " maximumAgeMilliseconds must be 0…120000")
        results = item.get("maximumResults", 1)
        require(is_int(results) and 1 <= results <= 32, place + " maximumResults must be 1…32")
        for name in item.get("whenNonzero", []):
            require(name in parameters and parameters[name]["type"] in ("number", "integer", "boolean", "choice"),
                    place + " whenNonzero may list number, integer, boolean, and choice parameters only")
        if "requiredBy" in item:
            required_by = item["requiredBy"]
            require(isinstance(required_by, list) and len(set(required_by)) == len(required_by)
                    and set(required_by) <= set(item.get("whenNonzero", [])),
                    place + " requiredBy must be an array of distinct entries from whenNonzero")
        if semantic == "face.mesh":
            require(item["topology"] == "mediapipe-478", place + " topology must be mediapipe-478")
        require(item.get("depthKind", "any") in ("metric", "any"), place + " depthKind must be metric or any")
        if semantic == "text.raster":
            check_template(item["text"], parameters, place)
            font = parameters.get(item["font"])
            require(font is not None and font["type"] == "material" and font["kind"] == "font",
                    place + " font must name a font material parameter")
            size = item["fontSize"]
            require(is_number(size) and size > 0 or size in parameters and parameters[size]["type"] in ("number", "integer"),
                    place + " fontSize must be a positive number or name a numeric parameter")
            require("locale" not in item or isinstance(item["locale"], str) and LANGUAGE.fullmatch(item["locale"]),
                    place + " has an invalid locale")
        declared[item["alias"]] = item
    return declared


def check_programs(manifest, files, parameters, names, where):
    programs = manifest["programs"]
    require(isinstance(programs, dict) and programs, where + ".programs must be a nonempty object")
    outputs = {}
    for name, program in programs.items():
        place = f"{where}.programs.{name}"
        names.add(name, place)
        require(isinstance(program, dict) and program.get("type") in ("wgsl", "wasm"), place + " type must be wgsl or wasm")
        if program["type"] == "wgsl":
            object_fields(program, {"type", "parameters", "entry", "source"}, set(), place)
            require(isinstance(program["entry"], str) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", program["entry"])
                    and not program["entry"].startswith(("G4", "g4_")), place + " entry is invalid or starts with G4 or g4_")
            require(declared_file(program["source"]) and program["source"]["bytes"] > 0, place + " source must specify bytes and sha256")
            outputs[name] = []
        else:
            object_fields(program, {"type", "parameters", "file"}, {"outputs", "buffers"}, place)
            path = program["file"]
            require(isinstance(path, str) and path.endswith(".wasm") and path in files
                    and files[path].startswith(b"\x00asm\x01\x00\x00\x00"), place + " WASM file is missing or invalid: " + str(path))
            outputs[name] = program.get("outputs", [])
            require(isinstance(outputs[name], list), place + ".outputs must be an array")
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
        require(isinstance(program["parameters"], list), place + ".parameters must be an array")
        for value in program["parameters"]:
            parameter = parameters.get(value)
            if parameter is not None:
                require(parameter["type"] != "text", place + " must not read text parameters")
                require(program["type"] == "wgsl" or parameter["type"] != "material"
                        or parameter.get("runWhenUnselected") is True,
                        place + " WASM may only read the selection flag of user photo parameters with runWhenUnselected")
    return outputs


def resource_names(plan):
    return {"temp." + name for name in plan.get("temp", {})} | {"history." + name for name in plan.get("history", {})}


def check_plan(name, plan, manifest, parameters, capabilities, outputs, where):
    place = f"{where}.execution.{name}"
    object_fields(plan, {"steps"}, {"geometry", "outputSize", "content", "rotation", "mirror", "prepare", "advance",
                                    "temp", "history"}, place)
    programs = manifest["programs"]
    geometry = plan.get("geometry", "preserve")
    require(geometry in ("preserve", "affine", "warp"), place + " has invalid geometry")
    require(("content" in plan) == (geometry == "affine"), place + " content is required for affine plans and forbidden otherwise")
    require(("outputSize" in plan) == (geometry == "affine"), place + " outputSize is required for affine plans and forbidden otherwise")
    require(geometry == "affine" or not {"rotation", "mirror"} & set(plan), place + " rotation and mirror are valid only on affine plans")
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
    if "advance" in plan:
        stage = plan["advance"]
        object_fields(stage, {"program", "stateBytes", "inputs"}, set(), place + ".advance")
        program = stage["program"]
        require(programs.get(program, {}).get("type") == "wasm", place + ".advance must use a WASM program")
        require(is_int(stage["stateBytes"]) and 0 <= stage["stateBytes"] <= 16 << 20, place + " stateBytes must be 0 to 16 MiB")
        require(isinstance(stage["inputs"], list), place + ".advance.inputs must be an array")
        for item in stage["inputs"]:
            require(isinstance(item, str) and (item.startswith("history.") or item.startswith("data.")
                    and item[5:] in capabilities and capabilities[item[5:]]["semantic"] not in TEXTURED | EVENTS),
                    place + ".advance.inputs may list declared texture-free data or this plan's history only: " + str(item))
        require(len(stage["inputs"]) == len(set(stage["inputs"])), place + ".advance.inputs must have distinct entries")
        readable_parameters(program, prepared, place + ".advance")
        used_wasm.append(program)
        advanced = set(outputs[program])
        buffers = {buffer["id"] for buffer in programs[program].get("buffers", [])}
        advance_inputs = list(stage["inputs"])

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
    require(len(history) <= 8, place + " history may have at most 8 entries")
    require(not set(temp) & set(history), place + " temp and history share names: " + ", ".join(sorted(set(temp) & set(history))))
    for label, table in (("temp", temp), ("history", history)):
        for key, value in table.items():
            require(isinstance(key, str) and NAME.fullmatch(key), f"{place}.{label} contains an invalid name: {key}")
            object_fields(value, set() if label == "temp" else {"size"}, {"size", "downscale", "format"},
                          f"{place}.{label}.{key}")
            require(value.get("format", "rgba32float") in FORMATS, f"{place}.{label}.{key} has an invalid format")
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
        require(key in history, f"{place}.advance.inputs reads undeclared history: {key}")
    require(sum(math.prod(history[key]["size"]) for key in advance_history) <= 131_072,
            place + ".advance.inputs reads more than 131,072 history pixels")

    def format_of(resource):
        if resource == "output":
            return "rgba32float"
        table = temp if resource.startswith("temp.") else history
        return table[resource.split(".", 1)[1]].get("format", "rgba32float")

    readable = {"input"} | resource_names(plan) | {"advance." + name for name in buffers} | {
        "data." + alias for alias in capabilities}
    steps = plan["steps"]
    require(isinstance(steps, list) and 1 <= len(steps) <= 64, place + " must have 1 to 64 steps")
    analyzed = set()
    wasm_steps = False
    writes_history = False
    layouts = []
    for index, step in enumerate(steps):
        here = f"{place}.steps[{index}]"
        require(isinstance(step, dict) and isinstance(step.get("program"), str) and step["program"] in programs,
                here + " references an unknown program")
        program = programs[step["program"]]
        last = index == len(steps) - 1
        available = prepared | advanced | analyzed
        if program["type"] == "wasm":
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
        images = [item for item in step["inputs"] if item == "input" or item.startswith(("temp.", "history."))]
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
    stateful = bool(advance and advance["stateBytes"] > 0) or bool(history)
    state = json.dumps([advance and [advance["program"], advance["stateBytes"]],
                        {key: [value["size"], value.get("format", "rgba32float")] for key, value in history.items()}],
                       sort_keys=True)
    return {"geometry": geometry, "wasmSteps": wasm_steps, "stateful": stateful, "state": state,
            "writesHistory": writes_history, "layouts": layouts, "resources": set(temp) | set(history),
            "advanceInputs": advance_inputs}


def check_unused(manifest, parameters, capabilities, outputs, common, material_paths, label, warnings):
    """Check manifest-level reachability of programs, plans, intermediate resources, outputs, parameters, and inputs."""
    programs, execution, variants = manifest["programs"], manifest["execution"], manifest["variants"]
    used_programs, history_written, history_read, numeric_uses, buffer_reads = set(), set(), set(), set(), set()
    for name, plan in execution.items():
        place = f"{label}.execution.{name}"
        for stage in ("prepare", "advance"):
            if stage in plan:
                used_programs.add(plan[stage]["program"])
        history_read |= {item for item in plan.get("advance", {}).get("inputs", []) if item.startswith("history.")}
        numeric_uses |= {value for value in plan.get("outputSize", []) + plan.get("content", [])
                         + [plan.get("rotation"), plan.get("mirror")] if isinstance(value, str)}
        for value in plan.get("temp", {}).values():
            numeric_uses |= {item for item in value.get("size", []) if isinstance(item, str)}
        written, read = set(), set()
        for index, step in enumerate(plan["steps"]):
            here = f"{place}.steps[{index}]"
            used_programs.add(step["program"])
            for item in step["inputs"]:
                if item.startswith("temp."):
                    require(item in written, here + f" reads {item} before it is written")
                    read.add(item)
                elif item.startswith("history."):
                    history_read.add(item)
                elif item.startswith("advance."):
                    buffer_reads.add(item[8:])
                elif item.startswith("analyze."):
                    buffer_reads.add(item[8:])
            output = step.get("output", "")
            if output.startswith("temp."):
                require(output not in written, here + f" writes {output} again. A temp resource has one writer")
                written.add(output)
            elif output.startswith("history."):
                history_written.add(output)
            radius = step.get("reads", {}).get("radius") if isinstance(step.get("reads"), dict) else None
            for value in radius if isinstance(radius, list) else [radius]:
                if isinstance(value, str):
                    numeric_uses.add(value)
            if isinstance(step.get("repeat"), str):
                numeric_uses.add(step["repeat"])
        declared = {"temp." + key for key in plan.get("temp", {})}
        require(not declared - written, place + " declares temp resources with no writer: " + ", ".join(sorted(declared - written)))
        require(not written - read, place + " writes temp resources with no later reader: " + ", ".join(sorted(written - read)))
    histories = {"history." + key for plan in execution.values() for key in plan.get("history", {})}
    require(not histories - history_written, label + " declares history with no writer: " + ", ".join(sorted(histories - history_written)))
    require(not histories - history_read, label + " declares history with no reader: " + ", ".join(sorted(histories - history_read)))
    require(not programs.keys() - used_programs, label + " declares programs that no plan uses: " + ", ".join(sorted(programs.keys() - used_programs)))
    used_plans = {variant["plan"] for variant in variants.values()}
    require(not execution.keys() - used_plans, label + " declares plans that no use references: " + ", ".join(sorted(execution.keys() - used_plans)))
    read_values = {value for program in programs.values() for value in program["parameters"]}
    read_values.update(selection["index"] for parameter in parameters.values()
                       if (selection := indexed_material(parameter)) is not None)
    produced = {value for values in outputs.values() for value in values}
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
    for item in capabilities.values():
        used_parameters |= set(item.get("whenNonzero", []))
        if item["semantic"] == "text.raster":
            used_parameters.add(item["font"])
            if isinstance(item["fontSize"], str):
                used_parameters.add(item["fontSize"])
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
                    require(use in {"preview", "video"} and (plan["advance"]["stateBytes"] > 0 or plan.get("history")),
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


def check_node(files, where="Node", label="manifest.json", *, official=False, third_party=False):
    """Validate a node directory with the path prefix removed. Return its report and parameter definitions.

        External nodes use their own IDs and ship WGSL under shaders/. Warn that the app ignores their builds/.
        The built-in node workflow validates the platform builds."""
    require(MANIFEST in files, where + " is missing manifest.json")
    raw_manifest = files[MANIFEST]
    manifest = read_json(raw_manifest, label)
    required = {"type", "abi", "id", "version", "category", "author", "defaultLanguage", "title",
                "description", "localizations", "parameters", "programs", "execution", "variants", "cover",
                "license", "files"}
    object_fields(manifest, required, {"derivedFrom", "capabilities", "passthroughWhenZero", "inputPlane",
                                       "colorDomain", "offlineTrigger"}, label)
    require(manifest["type"] == TYPES["node"], label + " type must be ai.oude.node")
    check_abi(manifest, label)
    check_identity("node", manifest["id"], manifest["version"], label)
    require(not third_party or not (manifest["id"] + ".").startswith(OFFICIAL_PREFIX),
            f"{label} ID {manifest['id']} uses the built-in node prefix {OFFICIAL_PREFIX}. The app rejects the package. "
            "Use your own node ID")
    check_author(manifest["author"], label)
    if "derivedFrom" in manifest:
        check_derived(manifest["derivedFrom"], "node", label, manifest["id"])
    warnings = []
    if manifest["category"] not in NODE_CATEGORIES:
        require(isinstance(manifest["category"], str), label + " category must be a string")
        warnings.append(f"{label} uses an unrecognized category {manifest['category']}. The app displays it as other")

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
    require(isinstance(manifest["parameters"], list), label + ".parameters must be an array")
    parameters = {}
    material_paths = set()
    for index, parameter in enumerate(manifest["parameters"]):
        paths = check_parameter(parameter, f"{label}.parameters[{index}]", names)
        missing = paths - common.keys()
        require(not missing, f"{label}.parameters[{index}] references materials absent from the package: " + ", ".join(sorted(missing)[:5]))
        material_paths.update(paths)
        parameters[parameter["id"]] = parameter
    keys = {manifest["title"], manifest["description"]}
    for parameter in manifest["parameters"]:
        control = parameter.get("control", {})
        keys.update(control[field] for field in ("title", "description", "group") if field in control)
        keys.update(control.get("unselectedPhoto", {}).values())
        keys.update(option["title"] for option in parameter.get("options", []))
        allowed = {CONTROLS[parameter["type"]]} | EXTRA_CONTROLS.get(parameter["type"], set())
        if "control" in parameter and control["type"] not in allowed:
            require(control["type"] not in KNOWN_CONTROLS,
                    f"{label} parameter {parameter['id']} cannot use control {control['type']} with type {parameter['type']}")
            warnings.append(f"{label} parameter {parameter['id']} uses an unrecognized control {control['type']}. The app uses the default control for its type")
        if control.get("type") == "crop":
            check_crop_control(parameter, parameters, f"{label} crop control for {parameter['id']}")
        if control.get("type") == "layout":
            check_layout_control(parameter, parameters, f"{label} layout control for {parameter['id']}")
        if "visibleWhen" in control:
            check_control_condition(control["visibleWhen"], parameters, f"{label} visibility condition for {parameter['id']}")
        if "encodings" in control:
            check_lut_encodings(parameter, parameters, f"{label} LUT encoding for {parameter['id']}")
    check_localizations(manifest, common, keys, label, official=official)
    capabilities = check_capabilities(manifest, parameters, names, label)
    outputs = check_programs(manifest, common, parameters, names, label)
    produced = {value for values in outputs.values() for value in values}
    for name, program in manifest["programs"].items():
        for value in program["parameters"]:
            require(value in parameters or value in produced, f"{label}.programs.{name} reads an unknown parameter or output: {value}")

    execution = manifest["execution"]
    require(isinstance(execution, dict) and execution, label + ".execution must be a nonempty object")
    plans = {}
    for name, plan in execution.items():
        names.add(name, f"{label}.execution.{name}")
        plans[name] = check_plan(name, plan, manifest, parameters, capabilities, outputs, label)
    variants = manifest["variants"]
    object_fields(variants, {"preview", "photo", "video"}, set(), label + ".variants")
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
            require(capabilities[alias]["missing"] != "bypass" or plans[variant["plan"]]["geometry"] == "preserve",
                    place + f" enables {alias} with bypass, which requires a preserve plan")
        if use == "photo" and any(capabilities[alias]["semantic"] == "image.headroom" for alias in enabled) \
                and variant.get("hdr") != "preserve":
            warnings.append(place + " enables image.headroom without hdr: preserve. The HDR photo candidate pass will not run")
    require(not plans[variants["photo"]["plan"]]["writesHistory"], label + " photo plan must not write history")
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
    require(len({plan["geometry"] for plan in used}) == 1, label + " plans for each use must share the same geometry")
    # A sensor-plane plan retains input dimensions and cannot use affine geometry.
    plane = manifest.get("inputPlane", "upright")
    require(plane in ("upright", "sensor"), label + " inputPlane must be upright or sensor")
    require(plane == "upright" or all(plan["geometry"] != "affine" for plan in used),
            label + " cannot use affine geometry with inputPlane: sensor")
    if any(plan["stateful"] for plan in used):
        require(len({plan["state"] for plan in used}) == 1,
                label + " stateful node plans must share advance and history declarations")
    if "passthroughWhenZero" in manifest:
        # Pass-through promises that zero for all listed parameters leaves the image unchanged.
        zero = manifest["passthroughWhenZero"]
        require(isinstance(zero, list) and zero and len(set(zero)) == len(zero)
                and all(name in parameters and parameters[name]["type"] in ("number", "integer", "boolean", "choice")
                        for name in zero),
                label + " passthroughWhenZero must list distinct number, integer, boolean, or choice parameters")
        require(not any(plan["stateful"] for plan in plans.values()),
                label + " passthroughWhenZero is valid only on stateless nodes")
    if "colorDomain" in manifest:
        check_color_domain(manifest["colorDomain"], parameters, label + ".colorDomain")
    if "offlineTrigger" in manifest:
        trigger = manifest["offlineTrigger"]
        place = label + ".offlineTrigger"
        object_fields(trigger, {"kind", "stillSeconds", "videoIntervalSeconds"}, set(), place)
        kind = trigger["kind"]
        require(kind in ("tap", "swipe", "shake"), place + ".kind must be tap, swipe, or shake")
        still = trigger["stillSeconds"]
        interval = trigger["videoIntervalSeconds"]
        require(isinstance(still, list) and len(still) == 2
                and all(is_number(value) for value in still)
                and 0 < still[0] <= still[1] <= 10,
                place + ".stillSeconds must be a pair satisfying 0 < min <= max <= 10")
        require(isinstance(interval, list) and len(interval) == 2
                and all(is_number(value) for value in interval)
                and 0.5 <= interval[0] <= interval[1] <= 30,
                place + ".videoIntervalSeconds must be a pair satisfying 0.5 <= min <= max <= 30")
        require(plans[variants["video"]["plan"]]["stateful"], place + " is valid only on stateful nodes")
        required_semantic = "device.shake" if kind == "shake" else "touch"
        video_caps = [capabilities[alias] for alias in variants["video"]["capabilities"]]
        require(any(cap["semantic"] == required_semantic and cap["missing"] != "reject" for cap in video_caps),
                place + f" requires the video variant to enable {required_semantic} with a non-reject policy")

    check_unused(manifest, parameters, capabilities, outputs, common, material_paths, label, warnings)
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
                names_needed |= {"state_ptr"} if plan["advance"]["stateBytes"] > 0 else set()
                names_needed |= {"data_ptr"} if plan["advance"]["inputs"] else set()
                names_needed |= {"events_ptr"} if plan_has_events else set()
                names_needed |= {"buffer_ptr"} if definition.get("buffers") else set()
            if stage == "analyze":
                names_needed.add("input_ptr")
                names_needed |= {"buffer_ptr"} if definition.get("buffers") else set()
    for program, names_needed in required.items():
        check_wasm(common[manifest["programs"][program]["file"]], names_needed, f"{label}.programs.{program}")

    package = sha(raw_manifest)
    builds = {}
    gpu = {name for name, program in manifest["programs"].items() if program["type"] == "wgsl"}
    targets = sorted({path.split("/")[1] for path in files if path.startswith("builds/")})
    if third_party:
        if targets:
            warnings.append(f"{label} includes builds/ ({', '.join(targets)}). The app ignores platform builds in third-party packages and "
                            "compiles shaders/ at import. Remove builds/ to reduce package size")
    else:
        for target in targets:
            builds[target] = check_build(files, target, package, gpu, label, dispatches, warnings, manifest["abi"])
        if gpu and not shaders and not builds:
            warnings.append(f"{label} has neither shaders/ nor a supported platform build. The app cannot run it")
    return {"kind": "node", "id": manifest["id"], "version": manifest["version"], "abi": manifest["abi"],
            "digest": package, "shaders": bool(shaders), "builds": builds, "warnings": warnings}, manifest, parameters


def listed_build_files(files, root, build, place):
    """For unrecognized targets or newer build.json versions, check the file inventory only."""
    programs = build.get("programs") if isinstance(build, dict) else None
    require(isinstance(programs, dict) and all(isinstance(entry, dict) and isinstance(entry.get("file"), str)
                                               for entry in programs.values()), place + " build.json has no readable file inventory")
    listed = {entry["file"] for entry in programs.values()} | {root + "build.json"}
    present = {path for path in files if path.startswith(root)}
    require(listed == present, place + " build.json inventory disagrees with the directory contents")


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
    expected = abi_layout_sha256(abi)
    require(expected is None or toolchain["abi"] == expected,
            f"{place} toolchain.abi does not match the normalized ABI {abi} layout digest. Recompile with the current layout before importing")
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
        require((entry["bytes"], entry["sha256"]) == (len(data), sha(data)), f"{place} compiled file size or digest does not match: {path}")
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
    where = "inputs[0].rawDevelopment"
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


def check_photo_acquisition(acquisition, where="uses.photo.acquisition"):
    object_fields(acquisition, {"mode"}, {"halfSeconds", "processing", "shots"}, where)
    mode = acquisition["mode"]
    if mode == "single":
        object_fields(acquisition, {"mode"}, set(), where)
    elif mode == "continuous":
        object_fields(acquisition, {"mode", "halfSeconds", "processing"}, set(), where)
        duration = acquisition["halfSeconds"]
        require(is_int(duration) and 6 <= duration <= 30, where + ".halfSeconds must be an integer from 6 through 30")
        require(acquisition["processing"] in ("light-trails", "water-mist"),
                where + ".processing must be light-trails or water-mist")
    else:
        require(mode in ("exposure-bracket", "focus-bracket"), where + ".mode is unrecognized")
        object_fields(acquisition, {"mode", "shots"}, set(), where)
        shots = acquisition["shots"]
        require(is_int(shots) and shots in (3, 5), where + ".shots must be 3 or 5")


def check_recipe(files, *, official=False, catalog=None):
    """Resolve references to built-in nodes by ID and compatible major/minor series in the app.
        When a catalog is available, also check that it contains a compatible version.
        External recipes may embed third-party nodes only."""
    third_party = not official
    manifest_raw = files[MANIFEST]
    manifest = read_json(manifest_raw, MANIFEST)
    required = {"type", "abi", "id", "version", "category", "defaultLanguage", "title", "description",
                "localizations", "seed", "inputs", "outputs", "nodes", "routes", "uses", "cover", "license", "files"}
    object_fields(manifest, required, {"derivedFrom", "tags", "author", "firstUseHint", "quickSettings"}, MANIFEST)
    require(manifest["type"] == TYPES["recipe"], "type must be ai.oude.recipe")
    check_abi(manifest, MANIFEST)
    check_identity("recipe", manifest["id"], manifest["version"], MANIFEST)
    if "author" in manifest:
        check_author(manifest["author"], MANIFEST)
    if "derivedFrom" in manifest:
        check_derived(manifest["derivedFrom"], "recipe", MANIFEST, manifest["id"])
    require("tags" not in manifest or isinstance(manifest["tags"], list) and all(
        isinstance(tag, str) and tag.strip() for tag in manifest["tags"]), "tags must be an array of strings")
    require(is_int(manifest["seed"]) and 0 <= manifest["seed"] <= 0xffffffff, "seed must be an integer from 0 to 4,294,967,295")
    warnings = []
    require(isinstance(manifest["category"], str), "category must be a string")
    if manifest["category"] not in RECIPE_CATEGORIES:
        warnings.append(f"Unrecognized category {manifest['category']}. The app lists it as Uncategorized")

    builds = {path for path in files if re.fullmatch(r"nodes/[^/]+/[^/]+/builds/.*", path)}
    common = {path: data for path, data in files.items() if path != MANIFEST and path not in builds}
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
        require(manifest["abi"] >= 2, "quickSettings requires ABI 2")
    require(isinstance(quick_settings, list) and len(quick_settings) <= 5, "quickSettings must be an array of at most five shortcuts")
    quick_titles = set()
    for index, setting in enumerate(quick_settings):
        where = f"quickSettings[{index}]"
        object_fields(setting, {"title", "targets"}, set(), where)
        require(isinstance(setting["title"], str) and setting["title"].strip(), where + " title must be a localization key")
        quick_titles.add(setting["title"])
    check_localizations(manifest, common, text_keys | quick_titles, "Recipe", official=official,
                        first_use_hint=first_use_hint, nonempty_default_keys=quick_titles)

    identifiers = set()

    def unique_id(value, where):
        require(isinstance(value, str) and RECIPE_NAME.fullmatch(value), where + " has an invalid id")
        require(value not in identifiers, where + " id duplicates an endpoint or instance ID: " + value)
        identifiers.add(value)

    inputs, outputs = manifest["inputs"], manifest["outputs"]
    require(isinstance(inputs, list) and len(inputs) == 1 and isinstance(outputs, list) and len(outputs) == 1,
            "inputs and outputs must contain exactly one item each")
    object_fields(inputs[0], {"id", "sources"}, {"rawDevelopment", "rawDevelopmentEnabled"}, "inputs[0]")
    unique_id(inputs[0]["id"], "inputs[0]")
    sources = inputs[0]["sources"]
    require(isinstance(sources, list) and all(isinstance(source, str) for source in sources)
            and "system" in sources and len(set(sources)) == len(sources), "inputs[0].sources must contain distinct values and include system")
    if "rawDevelopment" in inputs[0]:
        check_raw_development(inputs[0]["rawDevelopment"], sources)
    if "rawDevelopmentEnabled" in inputs[0]:
        require(inputs[0]["rawDevelopmentEnabled"] is False and "rawDevelopment" in inputs[0],
                "inputs[0].rawDevelopmentEnabled may only be false, and requires nonempty rawDevelopment")
    for source in set(sources) - SOURCES:
        warnings.append(f"The app ignores unrecognized input source {source}")
    object_fields(outputs[0], {"id"}, set(), "outputs[0]")
    unique_id(outputs[0]["id"], "outputs[0]")

    node_dirs = {"/".join(path.split("/")[:3]) for path in files if path.startswith("nodes/")}
    if third_party:
        bundled = sorted(root for root in node_dirs if root.split("/")[1].startswith(OFFICIAL_PREFIX))
        require(not bundled, "The app rejects packages that embed a node with a reserved ID. Reference built-in nodes in "
                "nodes[].node by id and version only, with no digest or embedded definition: " + ", ".join(bundled[:5]))
    embedded, reports, node_digests, builtin = {}, [], {}, {}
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
            # Built-in references use ID and version. The app checks parameter declarations.
            require("digest" not in reference, where + ".node must reference built-in nodes by id and version only")
            resolved = None
            if catalog is not None:
                resolved = builtin_version(catalog, reference["id"], reference["version"])
                if resolved is None:
                    warnings.append(f"{where} references {reference['id']} {reference['version']}, which is absent from the built-in node catalog. "
                                    "Use a GUGU version with a compatible built-in node")
            builtin[root] = {"id": reference["id"], "version": reference["version"], "builtin": resolved}
            require(type(instance.get("enabled", True)) is bool, where + ".enabled must be a boolean")
            check_instance_position(instance, where)
            require(isinstance(instance["parameters"], dict), where + ".parameters must be an object")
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
        require(third_party or len(report["builds"]) <= 1 and (report["builds"] or report["shaders"]),
                root + " requires shaders/ or one build for the export platform")
        require(report["digest"] == reference["digest"], where + " digest does not match the embedded node's package identity")
        require(manifest["abi"] >= report["abi"], f"{where} references node ABI {report['abi']}, higher than the recipe ABI")
        require(type(instance.get("enabled", True)) is bool, where + ".enabled must be a boolean")
        check_instance_position(instance, where)
        values = instance["parameters"]
        instance_keys = {name for name, spec in parameters.items() if indexed_material(spec) is None}
        require(isinstance(values, dict) and values.keys() == instance_keys,
                where + ".parameters must include all instance parameters for this node version and omit node-selected indexed materials")

        def material(package, path, place, root=root):
            target = f"{root}/{path}" if package == "node" else path
            require(target in common and (package == "node" or path.startswith("materials/")),
                    place + " references a material absent from the package: " + target)

        for key, value in values.items():
            check_parameter_value(parameters[key], value, f"{where}.parameters.{key}", material)
    require(node_dirs == set(embedded), "nodes/ contains unreferenced nodes: " + ", ".join(sorted(node_dirs - set(embedded))))
    targets = {target for report in reports for target in report["builds"]}
    require(len(targets) <= 1, "Embedded nodes must use the same build target: " + ", ".join(sorted(targets)))

    routes = manifest["routes"]
    require(isinstance(routes, list), "routes must be an array")
    require(1 <= len(routes) <= 8, f"routes must contain 1 to 8 routes, found {len(routes)}")
    route_ids = set()
    instance_ids = {instance["id"] for instance in instances}
    check_quick_setting_targets(quick_settings, instances, embedded)
    for index, route in enumerate(routes):
        where = f"routes[{index}]"
        object_fields(route, {"id", "input", "output", "nodes"}, {"bySource"}, where)
        require(isinstance(route["id"], str) and RECIPE_NAME.fullmatch(route["id"]) and route["id"] not in route_ids,
                where + " id is invalid or duplicated")
        route_ids.add(route["id"])
        require(route["input"] == inputs[0]["id"] and route["output"] == outputs[0]["id"], where + " references an unknown endpoint")
        require(isinstance(route.get("bySource", {}), dict) and set(route.get("bySource", {})) <= set(sources),
                where + ".bySource sources must be declared on the input endpoint")
        for sequence in [route["nodes"], *route.get("bySource", {}).values()]:
            require(isinstance(sequence, list) and set(sequence) <= instance_ids and len(set(sequence)) == len(sequence),
                    where + " node sequence references an unknown or duplicate instance")
            require(len(sequence) + 2 <= MAX_RECIPE_ROUTE_NODES,
                    f"{where} allows up to {MAX_RECIPE_ROUTE_NODES} nodes including input and output")
    uses = manifest["uses"]
    require(isinstance(uses, dict), "uses must be an object")
    shapes = {"photo": ({"route"}, {"preview", "acquisition"}), "motionPhoto": ({"motion"}, {"photo", "preview"}),
              "video": ({"route"}, {"preview"})}
    for use, (needed, optional) in shapes.items():
        require(use in uses, f"uses is missing {use}")
        object_fields(uses[use], needed, optional, f"uses.{use}")
        require(all(isinstance(value, str) and value in route_ids
                    for key, value in uses[use].items() if key != "acquisition"),
                f"uses.{use} references an unknown route")
    if "acquisition" in uses["photo"]:
        check_photo_acquisition(uses["photo"]["acquisition"])
    for use in set(uses) - set(shapes):
        warnings.append(f"The app ignores unrecognized use {use}")

    # The host bridges reference domains according to colorDomain, so cross-domain connections are valid.

    for report in reports:
        warnings.extend(report.pop("warnings"))
    return {"kind": "recipe", "id": manifest["id"], "version": manifest["version"], "digest": sha(manifest_raw),
            "nodes": reports, "officialNodes": list(builtin.values()), "warnings": warnings}



def check_quick_setting_targets(settings, instances, embedded):
    by_id = {instance["id"]: instance for instance in instances}
    used = set()
    for index, setting in enumerate(settings):
        where = f"quickSettings[{index}].targets"
        targets = setting["targets"]
        require(isinstance(targets, list) and targets, where + " must be a nonempty array")
        links, node_ids, values, controls, layout_values = set(), set(), [], [], []
        for target in targets:
            object_fields(target, {"instance"}, {"parameter", "property"}, where)
            instance_id, parameter = target["instance"], target.get("parameter")
            require(isinstance(instance_id, str) and instance_id in by_id, where + " references an unknown instance")
            instance = by_id[instance_id]
            reference = instance["node"]
            node_ids.add(reference["id"])
            if "parameter" in target:
                require("property" not in target and isinstance(parameter, str) and parameter in instance["parameters"],
                        where + " references an unknown parameter or specifies both a parameter and a property")
                root = f"nodes/{reference['id']}/{reference['version']}"
                if root in embedded:
                    spec = embedded[root][2][parameter]
                    control = spec.get("control", {})
                    require(control.get("type") in {"slider", "toggle", "picker", "color", "textField", "file", "layout"},
                            where + " parameter has no corresponding viewfinder control")
                    controls.append(spec)
                    if control.get("type") == "layout":
                        layout = control["layout"]
                        layout_values.append({layout[key]: instance["parameters"][layout[key]]
                                              for key in ("scale", "angle", "range", "transition") if key in layout})
                values.append(instance["parameters"][parameter])
            else:
                require(target.get("property") == "enabled", where + " must link to a node parameter or enabled")
                values.append(instance.get("enabled", True))
            require((instance_id, parameter) not in links, where + " contains duplicate targets")
            links.add((instance_id, parameter))
        require(len(node_ids) == 1, where + " targets must reference the same node ID")
        require(len({parameter for _, parameter in links}) == 1 and all(value == values[0] for value in values),
                where + " targets must reference the same parameter or enabled property and have matching values")
        require(not controls or all(control == controls[0] for control in controls),
                where + " targets must have matching parameter declarations")
        require(not layout_values or all(value == layout_values[0] for value in layout_values),
                where + " targets must have matching values for the linked layout parameters")
        key = frozenset(links)
        require(key not in used, where + " repeats the target set of another shortcut")
        used.add(key)


# Original media


def check_original(files):
    warnings = []
    manifest_raw = files[MANIFEST]
    manifest = read_json(manifest_raw, MANIFEST)
    object_fields(manifest, {"type", "abi", "id", "version", "assets", "license", "files"},
                  {"title", "author", "cover"}, MANIFEST)
    require(manifest["type"] == TYPES["original"], "type must be ai.oude.original")
    check_abi(manifest, MANIFEST)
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
        if "inputSource" in asset and asset["inputSource"] not in SOURCES:
            warnings.append(f"{where} has an unrecognized inputSource. The app inspects the original file")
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


def _scan_tiff_exif(tiff, name):
    issues = []
    if len(tiff) < 8 or tiff[:2] not in (b"II", b"MM"):
        return issues
    endian = "<" if tiff[:2] == b"II" else ">"
    if struct.unpack_from(endian + "H", tiff, 2)[0] != 42:
        return issues
    ifd0_off = struct.unpack_from(endian + "I", tiff, 4)[0]

    def scan_ifd(offset, sensitive, follow_subifd, visited):
        if offset == 0 or offset in visited or offset + 2 > len(tiff):
            return
        visited.add(offset)
        count = struct.unpack_from(endian + "H", tiff, offset)[0]
        if offset + 2 + count * 12 > len(tiff):
            return
        for i in range(count):
            entry = offset + 2 + i * 12
            tag, _ft, _cnt, val_off = struct.unpack_from(endian + "HHII", tiff, entry)
            if tag in sensitive:
                issues.append(f"{name}: Binary EXIF/TIFF contains sensitive tag {sensitive[tag]} (0x{tag:04X})")
            if follow_subifd and tag == 0x8769:
                scan_ifd(val_off, {
                    0xA430: "CameraOwnerName",
                    0xA431: "BodySerialNumber",
                    0xA435: "LensSerialNumber",
                }, False, visited)

    scan_ifd(ifd0_off, {0x8825: "GPSInfo", 0xC62F: "DNG CameraSerialNumber", 0x013B: "Artist"}, True, set())
    return issues


def scan_original_privacy(name, data):
    """Scan original media for location metadata in EXIF/TIFF, XMP, and video location atoms."""
    issues = []
    suffix = Path(name).suffix.lower()
    if suffix in (".jpg", ".jpeg", ".dng", ".tif", ".tiff", ".heic", ".heif"):
        for marker, label in (
            (b"GPSLatitude", "XMP/EXIF GPSLatitude"),
            (b"GPSLongitude", "XMP/EXIF GPSLongitude"),
            (b"LocationCreated", "XMP LocationCreated"),
            (b"LocationShown", "XMP LocationShown"),
            (b"CameraSerialNumber", "DNG CameraSerialNumber"),
            (b"BodySerialNumber", "EXIF BodySerialNumber"),
            (b"CameraOwnerName", "EXIF CameraOwnerName"),
        ):
            if marker in data:
                issues.append(f"{name}: Found sensitive metadata marker {label}")
        if suffix in (".dng", ".tif", ".tiff"):
            issues.extend(_scan_tiff_exif(data, name))
        elif suffix in (".jpg", ".jpeg") and data[:2] == b"\xff\xd8":
            pos = 2
            while pos + 4 <= len(data) and data[pos] == 0xFF:
                while pos < len(data) and data[pos] == 0xFF:
                    pos += 1
                if pos >= len(data):
                    break
                marker = data[pos]
                pos += 1
                if marker in (0xD9, 0xDA):
                    break
                if marker in (0xD0, 0xD1, 0xD2, 0xD3, 0xD4, 0xD5, 0xD6, 0xD7, 0x01):
                    continue
                if pos + 2 > len(data):
                    break
                seg_len = struct.unpack_from(">H", data, pos)[0]
                if seg_len < 2 or pos + seg_len > len(data):
                    break
                body = data[pos + 2:pos + seg_len]
                if marker == 0xE1 and body.startswith(b"Exif\x00\x00"):
                    issues.extend(_scan_tiff_exif(body[6:], name))
                pos += seg_len
        elif suffix in (".heic", ".heif"):
            start = 0
            while True:
                idx = data.find(b"Exif\x00\x00", start)
                if idx == -1:
                    break
                issues.extend(_scan_tiff_exif(data[idx + 6:], name))
                start = idx + 6
    elif suffix in (".mov", ".mp4", ".m4v"):
        for marker, label in (
            (b"\xa9xyz", "QuickTime ©xyz location atom"),
            (b"com.apple.quicktime.location.ISO6709", "QuickTime ISO 6709 location"),
            (b"com.apple.quicktime.location.name", "QuickTime location name"),
            (b"com.apple.quicktime.location.body", "QuickTime location description"),
        ):
            if marker in data:
                issues.append(f"{name}: Found video location metadata {label}")
    return list(dict.fromkeys(issues))


def check_package(path, *, official=False, official_nodes=None, release=False):
    try:
        return inspect_package(path, official=official, official_nodes=official_nodes, release=release)
    except (TypeError, AttributeError, KeyError, IndexError, ValueError, zlib.error, BadZipFile, RecursionError) as error:
        if isinstance(error, Invalid):
            raise
        # Bad field types and structures reject the entire package.
        raise Invalid(f"Invalid manifest field type or package structure ({type(error).__name__}: {error})") from None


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
    not_checked = ["Program compilation and execution (including WGSL source and bindings, WASM signatures and instructions)", "Image and media decoding", "PNG LUT and font contents"]
    if kind == "node":
        report, _, _ = check_node(files, official=official, third_party=not official)
    elif kind == "recipe":
        report = check_recipe(files, official=official, catalog=catalog)
        if report["officialNodes"]:
            not_checked.append("Instance parameters and shortcuts that reference built-in nodes")
            if catalog is None:
                not_checked.append("Availability of referenced built-in node versions. The app checks at import")
    else:
        report = check_original(files)
    report["warnings"] = notes + report["warnings"]
    if release:
        require(not report["warnings"], "Release requires zero warnings: " + "; ".join(report["warnings"]))
        covers = [COVER] if COVER in files else []
        if kind == "recipe":
            covers.extend(f"nodes/{node['id']}/{node['version']}/{COVER}" for node in report["nodes"])
        for name in covers:
            _, issues = inspect_jpeg_cover(files[name], repository=False)
            require(not issues, f"{name}: " + "；".join(issues))
        if kind == "original":
            privacy_issues = []
            for entry, blob in sorted(files.items()):
                if entry.startswith("originals/"):
                    privacy_issues.extend(scan_original_privacy(entry, blob))
            require(not privacy_issues, "Original media privacy scan failed: " + "; ".join(privacy_issues))
        report["releaseGate"] = "passed"
    report.update({"bytes": len(data), "sha256": sha(data), "files": len(files),
                   "scope": "g4-structure-manifest-and-file-identity",
                   "notChecked": not_checked + ["Image quality, performance, and delivery for all four uses"]})
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("package", help="G4 package to check (.g4n, .g4r, or .g4o)")
    parser.add_argument("--release", action="store_true",
                        help="Require no warnings and a single cover JPEG without embedded thumbnails, trailing data, APP11 (including C2PA), EXIF, XMP, or nonempty IPTC or COM. Scan originals in .g4o for location and serial numbers")
    parser.add_argument("--official", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--official-nodes", type=Path, metavar="JSON", help=argparse.SUPPRESS)
    options = parser.parse_args()
    try:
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
