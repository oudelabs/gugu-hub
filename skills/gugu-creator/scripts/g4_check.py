#!/usr/bin/env python3
# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Required Notice: Copyright (c) 2026 杭州偶得网络科技有限公司
"""只读核对 G4 包（.g4n 节点、.g4r 配方、.g4o 原始素材）的结构、清单与文件身份。

按 G4 通用包格式、节点、配方、原始素材及节点运行接口规范的静态规则检查。
不编译、不执行程序，不解码影像。

官方节点是随 GUGU App 内置的节点，`ai.oude.node.` 开头的 ID 保留给官方节点：外部节点与配方随包节点使用这类 ID 时
App 整包拒绝；配方引用官方节点只写 nodes[].node，不随包放节点目录，引用的版本是否内置由 App 导入时核对。
第三方节点须带 shaders/，App 不加载第三方包里的 builds/。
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
# 默认控件之外，参数类型还可用的控件。
EXTRA_CONTROLS = {"point": {"crop", "layout"}, "number": {"layout"}}
KNOWN_CONTROLS = set(CONTROLS.values()) | {control for controls in EXTRA_CONTROLS.values() for control in controls}
CURVE_POINTS = 16
CURVE_GAP = 0.01
ASPECT = re.compile(r"free|original|[1-9][0-9]{0,3}-[1-9][0-9]{0,3}")
MATERIALS = {"image": {".png", ".jpg", ".jpeg", ".webp"}, "numericImage": {".png"},
             "lut3d": {".cube", ".png"}, "buffer": {".f32"}, "font": {".ttf", ".otf"}}
LUT_LAYOUTS = {"horizontalStrip", "verticalStrip", "hald", "squareTiles"}
# LUT 编码声明可引用的编码标识，见 nodes.md#lut-编码声明。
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
# 节点 ID：作者自由命名，`.` 分隔的 1–8 段，每段小写字母或数字开头、只含小写字母、数字与 `-`，全长不超过 128。
NODE_ID = re.compile(r"(?=[a-z0-9.-]{1,128}\Z)[a-z0-9][a-z0-9-]{0,63}(?:\.[a-z0-9][a-z0-9-]{0,63}){0,7}")
# 官方节点的命名空间：外部包不得使用。
OFFICIAL_PREFIX = "ai.oude.node."
# 配方与原始素材的 ID：小写 UUIDv4，见 g4.md 的“ID 格式”。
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


# 各接口级别布局文件规范化文本的 SHA-256；找得到布局文件时以文件计算结果为准。
ABI_LAYOUTS = {1: "8263fb70edd4bc232e767cb46f9fd0bc942ed6b8a74cb5c20dead99d8972731e"}
WGSL_BLANK = frozenset("\t\n\v\f\r \x85\u200e\u200f\u2028\u2029")
WGSL_LINE_BREAK = frozenset("\n\v\f\r\x85\u2028\u2029")


def canonical_wgsl(text):
    """注释换为一个空格，连续空白合并为一个空格并去掉首尾，按 UTF-8 计算 toolchain.abi。"""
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
                require(index < len(text), "布局文件的块注释未闭合")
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
    """按本脚本上一级目录中的布局文件计算；找不到时用内置值。"""
    here = Path(__file__).resolve().parent
    name = f"g4-abi-{abi}.wgsl"
    for candidate in (here.parent / "schemas" / name, here.parent / "references" / name, here / name):
        if candidate.is_file():
            return sha(canonical_wgsl(candidate.read_text(encoding="utf-8")))
    return ABI_LAYOUTS.get(abi)


# ---------------------------------------------------------------- WASM 模块


def leb(data, offset):
    value = shift = 0
    while True:
        require(offset < len(data) and shift < 35, "WASM 整数编码无效")
        byte = data[offset]
        offset += 1
        value |= (byte & 0x7f) << shift
        shift += 7
        if not byte & 0x80:
            return value, offset


def wasm_sections(data, where):
    """读取导入数、start、导出表与已导出内存的上限。只解析段结构，不校验指令。"""
    require(data[:8] == b"\x00asm\x01\x00\x00\x00", where + " 不是 WebAssembly 1 模块")
    offset, imports, start, exports, memories = 8, 0, False, {}, []
    while offset < len(data):
        section = data[offset]
        size, offset = leb(data, offset + 1)
        end = offset + size
        require(end <= len(data), where + " 的段长度越界")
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
    require(imports == 0, where + " 不得有导入")
    require(not start, where + " 不得有 start 函数")
    memory = exports.get("memory")
    require(memory is not None and memory[0] == 2 and memory[1] < len(memories), where + " 须导出 memory")
    flags, _, maximum = memories[memory[1]]
    require(flags == 1 and maximum is not None and maximum <= 1024,
            where + " 的 memory 须声明上限且不超过 1024 页，不使用共享内存或 memory64")
    missing = sorted(name for name in required if exports.get(name, (None,))[0] != 0)
    require(not missing, where + " 缺少导出函数：" + ", ".join(missing))


def require(condition, message):
    if not condition:
        raise Invalid(message)


OFFICIAL_NODES = "official-nodes.json"


def official_node_catalog(path=None):
    """读取可选的官方节点清单，返回 {节点 ID: {版本: 包身份}}；
    未指定且找不到时返回 None，此时官方节点只按 ID 前缀识别，不核对版本。

    默认在本脚本上一级目录的 schemas/ 与 references/ 下查找。"""
    if path is None:
        here = Path(__file__).resolve().parent.parent
        path = next((candidate for candidate in (here / "schemas" / OFFICIAL_NODES, here / "references" / OFFICIAL_NODES)
                     if candidate.is_file()), None)
        if path is None:
            return None
    path = Path(path)
    document = read_json(path.read_bytes(), path.name)
    require(isinstance(document, dict) and isinstance(document.get("nodes"), list), path.name + " 须含 nodes 数组")
    catalog = {}
    for item in document["nodes"]:
        require(isinstance(item, dict) and isinstance(item.get("id"), str) and NODE_ID.fullmatch(item["id"])
                and item["id"].startswith(OFFICIAL_PREFIX)
                and item["id"] not in catalog and isinstance(item.get("versions"), list) and item["versions"],
                path.name + " 的节点条目无效")
        versions = {}
        for entry in item["versions"]:
            require(isinstance(entry, dict) and isinstance(entry.get("version"), str)
                    and NODE_VERSION.fullmatch(entry["version"]) and entry["version"] not in versions
                    and isinstance(entry.get("package"), str) and SHA256.fullmatch(entry["package"]),
                    f"{path.name} 中 {item['id']} 的版本条目无效")
            versions[entry["version"]] = entry["package"]
        catalog[item["id"]] = versions
    return catalog


def builtin_version(catalog, node_id, version):
    """取原系列最高兼容补丁；原系列已移除时，才回退到最近的较高次版本。"""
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


# ---------------------------------------------------------------- ZIP 容器


def directory_record(data):
    require(len(data) >= END.size, "缺少 ZIP 中央目录尾记录")
    directory_end = len(data) - END.size
    magic, *values, comment = END.unpack_from(data, directory_end)
    require(magic == b"PK\x05\x06" and comment == 0, "G4 须为无归档注释的 ZIP")
    locator = directory_end - ZIP64_LOCATOR.size
    if locator >= 0 and data[locator:locator + 4] == b"PK\x06\x07":
        _, disk, directory_end, disks = ZIP64_LOCATOR.unpack_from(data, locator)
        require(disk == 0 and disks == 1 and directory_end + ZIP64_END.size <= locator, "ZIP64 定位记录无效")
        magic, size, _, _, *resolved = ZIP64_END.unpack_from(data, directory_end)
        require(magic == b"PK\x06\x06" and directory_end + 12 + size == locator, "ZIP64 中央目录尾记录无效")
        sentinels = (0xffff,) * 4 + (0xffffffff,) * 2
        require(all(value in (sentinel, actual) for value, sentinel, actual in zip(values, sentinels, resolved)),
                "ZIP64 与普通 ZIP 尾记录不一致")
        values = resolved
    disk, directory_disk, disk_entries, entries, directory_bytes, directory_offset = values
    require(disk == directory_disk == 0 and disk_entries == entries, "G4 不支持多卷 ZIP")
    require(directory_offset + directory_bytes == directory_end, "ZIP 中央目录的位置或大小不符")
    return entries, directory_offset


def local_sizes(extra, plain, compressed):
    original = plain, compressed
    count = original.count(0xffffffff)
    sizes, seen, offset = original, False, 0
    while offset < len(extra):
        require(offset + 4 <= len(extra), "ZIP 本地扩展字段头部缺失")
        marker, size = struct.unpack_from("<HH", extra, offset)
        start, offset = offset + 4, offset + 4 + size
        require(offset <= len(extra), "ZIP 本地扩展字段长度无效")
        if marker == 1:
            require(not seen and size >= 8 * count, "ZIP64 本地大小字段重复或缺失")
            values = iter(struct.unpack_from("<" + "Q" * count, extra, start))
            sizes = tuple(next(values) if value == 0xffffffff else value for value in original)
            seen = True
    require(count == 0 or seen, "ZIP64 本地扩展字段缺失")
    return sizes


def check_path(name, limit):
    require(len(name.encode()) <= limit, "路径过长：" + name)
    parts = name.split("/")
    require(all(part and len(part.encode()) <= 255 and SEGMENT.fullmatch(part) for part in parts),
            "路径不合法（只用小写字母、数字、. _ -，段不以 . 开头）：" + name)


def read_entries(data, kind):
    """按 G4 文件格式核对 ZIP，返回 {路径: 原始字节}。"""
    entries, directory_offset = directory_record(data)
    with ZipFile(io.BytesIO(data)) as archive:
        records = archive.infolist()
        require(entries == len(records) and directory_offset == archive.start_dir, "ZIP 中央目录位置或条目数不符")
        require(0 < len(records) <= MAX_ENTRIES, f"文件数须为 1…{MAX_ENTRIES}")
        require(sum(record.file_size for record in records) <= LIMITS[kind],
                f"解开后合计超过 {LIMITS[kind] >> 20} MiB")
        names = [record.filename for record in records]
        require(len(set(names)) == len(names), "路径重复")
        name_set = set(names)
        for name in names:
            check_path(name, PATH_LIMITS[kind])
            prefix = name
            while "/" in prefix:
                prefix = prefix.rsplit("/", 1)[0]
                require(prefix not in name_set, "路径是另一路径的目录前缀：" + prefix)
        offset, files = 0, {}
        for record in sorted(records, key=lambda item: item.header_offset):
            mode = stat.S_IFMT(record.external_attr >> 16) if record.create_system == 3 else 0
            require(record.filename == record.orig_filename and not record.comment and not record.is_dir()
                    and not record.external_attr & 0x10 and mode in (0, stat.S_IFREG) and record.volume == 0,
                    "只能有无注释的普通文件条目：" + record.filename)
            require(record.compress_type in (ZIP_STORED, ZIP_DEFLATED) and not record.flag_bits & FORBIDDEN_ZIP_FLAGS,
                    "条目使用了加密、data descriptor 或 store／deflate 以外的压缩：" + record.filename)
            require(record.header_offset == offset and offset + LOCAL.size <= archive.start_dir,
                    "文件开头或条目之间存在前缀数据或空隙")
            signature, _, flags, method, _, _, crc, compressed, plain, name_bytes, extra_bytes = (
                LOCAL.unpack_from(data, offset))
            start = offset + LOCAL.size
            extra = start + name_bytes
            contents = extra + extra_bytes
            plain, compressed = local_sizes(data[extra:contents], plain, compressed)
            require(signature == b"PK\x03\x04" and data[start:extra] == record.filename.encode("ascii")
                    and (flags, method, crc, plain, compressed) == (
                        record.flag_bits, record.compress_type, record.CRC, record.file_size, record.compress_size),
                    "本地头与中央目录不一致：" + record.filename)
            offset = contents + compressed
            require(offset <= archive.start_dir, "文件数据越过中央目录：" + record.filename)
            raw = memoryview(data)[contents:offset]
            if method == ZIP_STORED:
                require(compressed == plain, "store 条目的两个大小不同：" + record.filename)
                value = bytes(raw)
            else:
                decoder = zlib.decompressobj(-15)
                value = decoder.decompress(raw, plain + 1)
                require(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail,
                        "deflate 流长度或终止无效：" + record.filename)
            require(len(value) == plain and zlib.crc32(value) == crc, "内容大小或 CRC 不符：" + record.filename)
            files[record.filename] = value
        require(offset == archive.start_dir, "最后一个条目与中央目录之间存在空隙")
        return files


# ---------------------------------------------------------------- JSON 与通用清单


def read_json(data, where):
    require(not data.startswith(b"\xef\xbb\xbf"), where + " 不得带 BOM")

    def unique(pairs):
        value = dict(pairs)
        require(len(value) == len(pairs), where + " 含重复的键")
        return value

    def walk(value):
        if isinstance(value, dict):
            for item in value.values():
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)
        else:
            require(value is not None, where + " 不得使用 null")
            require(not is_int(value) or abs(value) <= (1 << 53) - 1, where + " 整数超过 2^53 − 1")
            require(type(value) is not float or math.isfinite(value), where + " 含非有限数值")

    try:
        value = json.loads(data.decode("utf-8"), object_pairs_hook=unique,
                           parse_constant=lambda token: (_ for _ in ()).throw(Invalid(where + " 含非有限数值")))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise Invalid(where + " 不是有效的 UTF-8 JSON：" + str(error)) from None
    walk(value)
    return value


def object_fields(value, required, optional, where):
    require(isinstance(value, dict), where + " 须为对象")
    missing = required - value.keys()
    extra = value.keys() - required - optional
    require(not missing, where + " 缺少字段：" + ", ".join(sorted(missing)))
    require(not extra, where + " 有不认识的字段：" + ", ".join(sorted(extra)))


def declared_file(value):
    return (isinstance(value, dict) and set(value) == {"bytes", "sha256"} and is_int(value["bytes"])
            and value["bytes"] >= 0 and isinstance(value["sha256"], str) and SHA256.fullmatch(value["sha256"]))


def check_file_table(declared, actual, where):
    require(isinstance(declared, dict) and all(declared_file(value) for value in declared.values()),
            where + " 的 files 须为 {路径: {bytes, sha256}}")
    missing = actual.keys() - declared.keys()
    extra = declared.keys() - actual.keys()
    require(not missing, where + " 的 files 未列出：" + ", ".join(sorted(missing)[:5]))
    require(not extra, where + " 的 files 列出了包内不存在的文件：" + ", ".join(sorted(extra)[:5]))
    for path, data in actual.items():
        require((declared[path]["bytes"], declared[path]["sha256"]) == (len(data), sha(data)),
                "文件大小或摘要不符：" + path)


JPEG_FRAMES = {0xc0, 0xc1, 0xc2, 0xc3, 0xc5, 0xc6, 0xc7, 0xc9, 0xca, 0xcb, 0xcd, 0xce, 0xcf}


def jpeg_segments(data):
    """按 JPEG 标记边界读取段，扫描数据中跳过 FF00 转义和 RST0…RST7。"""
    for marker, body, _, _ in jpeg_segment_ranges(data):
        yield marker, body


def jpeg_segment_ranges(data):
    """同时返回每个段在原文件中的区间，供保留压缩像素的材料封装使用。"""
    require(data.startswith(b"\xff\xd8"), "不是有效的 JPEG 文件")
    pos = 2
    in_scan = False
    saw_frame = saw_scan = False
    while pos < len(data):
        if in_scan:
            pos = data.find(b"\xff", pos)
            if pos == -1:
                break
        require(data[pos] == 0xff, "JPEG 段间出现无效数据")
        start = pos
        while pos < len(data) and data[pos] == 0xff:
            pos += 1
        require(pos < len(data), "JPEG 标记截断")
        marker = data[pos]
        pos += 1
        if marker == 0x00 or 0xd0 <= marker <= 0xd7:
            require(in_scan, "JPEG 转义或重启标记位于扫描数据以外")
            continue
        in_scan = False
        if marker == 0xd9:
            require(saw_scan, "JPEG 缺少图像扫描")
            require(pos == len(data), "JPEG 主图结束标记之后附有数据")
            return
        if marker == 0x01:  # TEM 独立标记
            continue
        require(marker >= 0xc0 and marker != 0xd8, "JPEG 段标记无效")
        require(pos + 2 <= len(data), "JPEG 段头截断")
        length = struct.unpack_from(">H", data, pos)[0]
        require(length >= 2 and pos + length <= len(data), "JPEG 段长度无效或文件截断")
        body = data[pos + 2:pos + length]
        pos += length
        if marker in JPEG_FRAMES:
            require(len(body) >= 6 and body[5] > 0 and len(body) == 6 + 3 * body[5], "JPEG 图像帧头无效")
            saw_frame = True
        elif marker == 0xda:
            require(saw_frame and len(body) >= 4 and 1 <= body[0] <= 4 and len(body) == 4 + 2 * body[0],
                    "JPEG 扫描头无效")
            in_scan = saw_scan = True
        yield marker, body, start, pos
    raise Invalid("JPEG 缺少结束标记")


def frame_size(body):
    height, width = struct.unpack_from(">HH", body, 1)
    return width, height


def jpeg_size(data):
    try:
        return next((frame_size(body) for marker, body in jpeg_segments(data) if marker in JPEG_FRAMES), None)
    except Invalid:
        return None


def check_photoshop_resources(body):
    """读取带偶数字节填充的 Photoshop 图像资源，损坏资源不能判为空 IPTC。"""
    header = b"Photoshop 3.0\x00"
    require(body.startswith(header), "包含无法识别的 APP13 元数据段")
    pos = len(header)
    while pos < len(body):
        require(pos + 7 <= len(body) and body[pos:pos + 4] == b"8BIM", "APP13 资源头无效")
        resource_id = struct.unpack_from(">H", body, pos + 4)[0]
        name_size = 1 + body[pos + 6]
        size_offset = pos + 6 + name_size + name_size % 2
        require(size_offset + 4 <= len(body), "APP13 资源名截断")
        size = struct.unpack_from(">I", body, size_offset)[0]
        pos = size_offset + 4 + size + size % 2
        require(pos <= len(body), "APP13 资源内容截断")
        if size:
            require(resource_id not in (0x0409, 0x040c), "包含 Photoshop 缩略图，公开封面须为单幅图像")
            require(resource_id != 0x0404, "包含非空 APP13 (IPTC) 元数据段")
            require(resource_id not in (0x0422, 0x0423, 0x0424), "APP13 资源包含 EXIF/XMP 元数据")


def check_jpeg_metadata(marker, body, *, repository):
    if marker == 0xe0:
        if body.startswith(b"JFIF\x00"):
            require(len(body) >= 14, "JFIF 头截断")
            require(body[12:14] == b"\x00\x00", "包含 JFIF 缩略图，公开封面须为单幅图像")
            require(len(body) == 14, "JFIF 头后附有未声明的数据")
        elif body.startswith(b"JFXX\x00"):
            raise Invalid("包含 JFXX 缩略图扩展，公开封面须为单幅图像")
        elif repository:
            raise Invalid("包含未知 APP0 元数据段")
    elif marker == 0xe1:
        if body.startswith(b"Exif\x00\x00"):
            raise Invalid("包含 EXIF 元数据段")
        if body.startswith(b"http://ns.adobe.com/xap/"):
            raise Invalid("包含 XMP 元数据段")
        raise Invalid("包含未知 APP1 元数据段")
    elif marker == 0xed:
        check_photoshop_resources(body)
    elif marker == 0xfe:
        require(not body.strip(b"\x00 \t\r\n"), "包含非空 COM 注释段")
    elif marker == 0xe2:
        require(not body.startswith(b"MPF\x00"), "包含 MPF 多图段，公开封面须为单幅图像")
        if repository:
            require(body.startswith(b"ICC_PROFILE\x00"), "包含未知 APP2 段")
    elif marker == 0xeb:
        raise Invalid("包含 APP11 段（可内嵌素材缩略图），请移除后发布")
    elif marker == 0xee:
        require(len(body) == 12 and body.startswith(b"Adobe\x00"), "包含未知 APP14 元数据段")
    elif 0xe0 <= marker <= 0xef:
        raise Invalid(f"包含 APP{marker - 0xe0} 元数据段")


def inspect_jpeg_cover(data, *, repository):
    """读取完整 JPEG 并检查封面元数据。公开仓库另限制未知 APP 段。"""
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
# pack_g4.make_placeholder_jpeg 在节点和配方尺寸下生成的原始 JPEG。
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
    """零依赖轻量 WGSL 静态结构预检，提前拦截最常见的低级错配（不替代完整编译器）。"""
    try:
        text = source_bytes.decode("utf-8")
    except UnicodeDecodeError:
        require(False, where + " 不是有效的 UTF-8 文本")
    clean = canonical_wgsl(text).decode("utf-8")
    function = re.search(rf"\bfn\s+{re.escape(entry)}\s*\(", clean)
    require(function is not None, f"{where} 找不到清单声明的入口函数 fn {entry}(...)")
    # WGSL 模块可以包含多个入口；函数属性从上一个顶层声明的结束符之后开始。
    start = max(clean.rfind("}", 0, function.start()), clean.rfind(";", 0, function.start())) + 1
    attributes = clean[start:function.start()]
    require(bool(re.search(r"@\s*compute\b", attributes)), f"{where} 的 {entry} 不是计算入口")
    workgroup = re.search(r"@\s*workgroup_size\s*\(([^)]*)\)", attributes)
    require(workgroup is not None, f"{where} 的 {entry} 缺少 @workgroup_size(...) 声明")
    raw_args = workgroup[1]
    parts = [part.strip() for part in raw_args.split(",")]
    if parts and parts[-1] == "":
        parts.pop()
    require(1 <= len(parts) <= 3, f"{where} 的 @workgroup_size({raw_args}) 参数个数须为 1…3")
    dims = []
    for part in parts:
        require(bool(WGSL_INT_LITERAL_RE.fullmatch(part)),
                f"{where} 的 @workgroup_size({raw_args}) 须使用正整数字面量，不得使用 override 或标识符")
        dims.append(int(part.rstrip("ui"), 0))
    x, y, z = (dims + [1, 1])[:3]
    require(min(x, y, z) >= 1 and z <= 64 and x * y * z <= 256,
            f"{where} 的 @workgroup_size({raw_args}) 超出尺寸上限")
    if "pixel" in dispatch_modes:
        require(z == 1, f"{where} 用于 pixel 调度时 @workgroup_size 的 z 须为 1")
    if "row" in dispatch_modes:
        require(y == 1 and z == 1, f"{where} 用于 row 调度时 @workgroup_size 须为 (N, 1, 1)")
    for match in WGSL_DECL_NAME_RE.finditer(clean):
        ident = match.group(1) or match.group(2)
        require(not ident.startswith(("G4", "g4_")),
                f"{where} 声明了保留前缀标识符 {ident}（不得以 G4、g4_ 或 G4_ 开头）")
    if expected_format is not None:
        out_matches = WGSL_OUT_TEX_RE.findall(clean)
        if out_matches:
            for fmt in out_matches:
                require(fmt == expected_format,
                        f"{where} 的 @group(0) @binding(2) 输出贴图格式为 {fmt}，与清单步骤输出格式 {expected_format} 不符")


def check_cover(files, where, dimensions, warnings):
    require(COVER in files, where + " 缺少封面 media/cover.jpg")
    data = files[COVER]
    width, height = dimensions
    require(len(data) <= 512 << 10 and jpeg_size(data) == dimensions,
            f"{where} 封面须为 {width}×{height}、不超过 512 KiB 的 JPEG")
    notice = files.get("licenses/cover.txt", b"").decode("utf-8", "replace")
    if sha(data) in PLACEHOLDER_COVER_HASHES or PLACEHOLDER_COVER_RE.search(notice):
        warnings.append(f"{where} 使用了自动生成的过渡封面，公开发布前须替换为真实成片封面")


def check_author(value, where):
    object_fields(value, {"name"}, {"url"}, where + ".author")
    require(isinstance(value["name"], str) and value["name"].strip(), where + ".author.name 为空")
    require("url" not in value or isinstance(value["url"], str) and value["url"].startswith(("https://", "http://")),
            where + ".author.url 须为网址")


def check_derived(value, kind, where, own_id):
    """派生链：数组，最近的来源在前，每项 {id, version, digest}，见 g4.md 的“派生”。"""
    require(isinstance(value, list) and 1 <= len(value) <= DERIVED_LIMIT,
            f"{where}.derivedFrom 须为 1…{DERIVED_LIMIT} 项的数组")
    seen = set()
    for index, item in enumerate(value):
        place = f"{where}.derivedFrom[{index}]"
        object_fields(item, {"id", "version", "digest"}, set(), place)
        require(isinstance(item["digest"], str) and SHA256.fullmatch(item["digest"]), place + ".digest 须为包身份")
        check_identity(kind, item["id"], item["version"], place)
        require(item["id"] != own_id, place + " 不能指向自身 ID")
        require(item["id"] not in seen, place + " 的 id 在派生链中重复")
        seen.add(item["id"])


def check_abi(manifest, where):
    """格式与接口级别，三类包共用，见 g4.md 的“版本与未知内容”。"""
    require(is_int(manifest["abi"]) and 1 <= manifest["abi"] <= SUPPORTED_ABI,
            f"{where} 的 abi 须为 1…{SUPPORTED_ABI}；更高级别需要更新的检查工具与 App")


def check_identity(kind, identifier, version, where):
    pattern = NODE_ID if kind == "node" else RESOURCE_ID
    require(isinstance(identifier, str) and pattern.fullmatch(identifier), where + " 的 id 格式无效")
    if kind == "node":
        require(isinstance(version, str) and NODE_VERSION.fullmatch(version), where + " 的版本须为 主.次.补丁")
    else:
        require(is_int(version) and version >= 1, where + " 的修订号须为正整数")


# Unicode White_Space，与 Swift Unicode.Scalar.Properties.isWhitespace 一致。
HINT_WHITESPACE = "\t\n\v\f\r \u0085\u00a0\u1680" + "".join(map(chr, range(0x2000, 0x200b))) + "\u2028\u2029\u202f\u205f\u3000"


def valid_first_use_hint(text):
    return (isinstance(text, str) and not any(char in "\n\r\v\f\u0085\u2028\u2029" for char in text)
            and 1 <= len(text.strip(HINT_WHITESPACE)) <= 80)


def check_localizations(manifest, files, keys, where, *, official=False, first_use_hint=None, nonempty_default_keys=()):
    layouts = manifest["localizations"]
    language = manifest["defaultLanguage"]
    require(isinstance(layouts, dict) and layouts and all(
        isinstance(tag, str) and LANGUAGE.fullmatch(tag) for tag in layouts), where + " 的 localizations 无效")
    tags = {tag.lower() for tag in layouts}
    require(len(tags) == len(layouts), where + " 的 localizations 含大小写不同的重复语言标签")
    require(isinstance(language, str) and language in layouts, where + " 的 localizations 缺少默认语言")
    if official:
        require(language == "en" and "zh-hans" in tags, where + " 的官方文案须以 en 为默认语言并提供 zh-Hans")
    for tag, path in layouts.items():
        require(isinstance(path, str) and path in files and path.startswith("localizations/") and path.endswith(".json"),
                where + " 缺少语言文件：" + str(path))
        strings = read_json(files[path], path)
        require(all(isinstance(text, str) for text in strings.values()), path + " 须为扁平的 key → 文本对象")
        if first_use_hint is not None and first_use_hint in strings:
            require(valid_first_use_hint(strings[first_use_hint]), path + " 的首次取景提示须为一行 1–80 个 Unicode 标量")
        if tag == language:
            missing = {key for key in keys if key not in strings}
            require(not missing, where + " 默认语言缺少文案 key：" + ", ".join(sorted(missing)[:5]))
            blank = {key for key in nonempty_default_keys if not strings.get(key, "").strip(HINT_WHITESPACE)}
            require(not blank, where + " 默认语言的快捷项名称为空：" + ", ".join(sorted(blank)[:5]))
        if official and tag.lower() in {"en", "zh-hans"}:
            missing = {key for key in keys if not strings.get(key, "").strip()}
            require(not missing, where + f" 的官方 {tag} 文案缺项或为空：" + ", ".join(sorted(missing)[:5]))


# ---------------------------------------------------------------- 节点


def indexed_material(parameter):
    default = parameter.get("default")
    if parameter.get("type") == "material" and isinstance(default, dict) and "index" in default:
        return default
    return None


def check_parameter_value(parameter, value, where, materials=None):
    """核对参数取值；materials 为配方中的材料解析函数，None 表示节点默认值。"""
    kind = parameter["type"]
    if kind in ("number", "integer"):
        require(is_number(value) and (kind == "number" or is_int(value))
                and parameter["min"] <= value <= parameter["max"], where + " 取值越界或类型不符")
    elif kind == "boolean":
        require(type(value) is bool, where + " 须为布尔值")
    elif kind == "choice":
        require(value in {option["value"] for option in parameter["options"]}, where + " 不是可选项")
    elif kind == "color":
        require(isinstance(value, list) and len(value) == 4 and all(map(is_number, value)), where + " 须为 [r, g, b, a]")
    elif kind == "point":
        require(isinstance(value, list) and len(value) == 2 and all(map(is_number, value)), where + " 须为 [x, y]")
        if parameter.get("control", {}).get("type") == "crop":
            require(all(0 <= coordinate <= 1 for coordinate in value), where + " 裁剪中心的两个坐标须在 0…1 之内")
    elif kind == "curve":
        require(isinstance(value, list) and 2 <= len(value) <= CURVE_POINTS and all(
            isinstance(point, list) and len(point) == 2 and all(is_number(c) and 0 <= c <= 1 for c in point)
            for point in value), where + f" 须为 2…{CURVE_POINTS} 个 [x, y]，坐标在 0…1 之内")
        xs = [point[0] for point in value]
        require(xs[0] == 0 and xs[-1] == 1 and all(b - a >= CURVE_GAP - 1e-9 for a, b in zip(xs, xs[1:])),
                where + f" 的 x 须从 0 到 1 递增，相邻点至少相差 {CURVE_GAP}")
    elif kind == "text":
        require(isinstance(value, str) and len(value) <= parameter["maxLength"]
                and not CONTROL_CHARACTERS.search(value), where + " 文字过长或含换行、控制字符")
    elif kind == "material":
        is_photo = parameter["kind"] == "image" and "control" in parameter
        if is_photo and value == "unselected":
            return
        is_png_lut = parameter["kind"] == "lut3d"
        if materials is None:
            require(not is_photo, where + " 的照片参数默认值须为 unselected")
            if isinstance(value, dict):
                object_fields(value, {"path", "layout"}, set(), where)
                path = value["path"]
                require(is_png_lut and isinstance(path, str) and path.endswith(".png")
                        and isinstance(value["layout"], str) and value["layout"] in LUT_LAYOUTS,
                        where + " 只有 PNG LUT 默认值写成带 layout 的对象")
            else:
                path = value
                require(isinstance(path, str) and not (is_png_lut and path.endswith(".png")),
                        where + " PNG LUT 默认值须写 {path, layout}")
            check_material_path(parameter, path, where)
            return path
        object_fields(value, {"package", "path"}, {"layout"}, where)
        require(value["package"] in ("recipe", "node"), where + ".package 须为 recipe 或 node")
        require(not is_photo or value["package"] == "recipe", where + " 的照片材料须来自配方")
        check_material_path(parameter, value["path"], where)
        png = is_png_lut and value["path"].endswith(".png")
        require(("layout" in value) == png and (not png or value["layout"] in LUT_LAYOUTS),
                where + " 只有 PNG LUT 必须且只能写 layout")
        materials(value["package"], value["path"], where)


def check_material_path(parameter, path, where):
    require(isinstance(path, str) and "." in path, where + " 材料路径无效")
    require(path[path.rindex("."):] in parameter["accept"], where + " 扩展名不在 accept 中")


def check_parameter(parameter, where, names):
    require(isinstance(parameter, dict), where + " 须为对象")
    kind = parameter.get("type")
    fields = {
        "number": ({"min", "max"}, {"step", "unit"}), "integer": ({"min", "max"}, {"step", "unit"}),
        "boolean": (set(), set()), "choice": ({"options"}, set()), "color": (set(), set()),
        "point": (set(), set()), "curve": (set(), set()), "text": ({"maxLength"}, set()),
        "material": ({"kind", "accept"}, {"runWhenUnselected"}),
    }
    require(kind in fields, where + " 的 type 不认识：" + str(kind))
    required, optional = fields[kind]
    object_fields(parameter, {"id", "type", "default"} | required, {"control"} | optional, where)
    identifier = parameter["id"]
    require(isinstance(identifier, str) and NAME.fullmatch(identifier), where + " 的 id 无效")
    names.add(identifier, where)
    if kind in ("number", "integer"):
        low, high = parameter["min"], parameter["max"]
        require(is_number(low) and is_number(high) and low <= high, where + " 的 min／max 无效")
        if kind == "integer":
            require(is_int(low) and is_int(high) and -16_777_216 <= low and high <= 16_777_216,
                    where + " 的 integer 范围须在 ±16 777 216 之内")
        if "step" in parameter:
            step = parameter["step"]
            require(is_number(step) and step > 0 and (kind == "number" or is_int(step)), where + " 的 step 无效")
        require("unit" not in parameter or parameter["unit"] in UNITS,
                where + " 的 unit 不在单位表中：" + str(parameter.get("unit")))
    elif kind == "choice":
        options = parameter["options"]
        require(isinstance(options, list) and options, where + " 的 options 不能为空")
        values, codes = set(), set()
        for option in options:
            object_fields(option, {"value", "code", "title"}, {"swatch"}, where + ".options[]")
            require("swatch" not in option or (isinstance(option["swatch"], str)
                                               and re.fullmatch(r"#[0-9a-f]{6}", option["swatch"])),
                    where + " 的选项 swatch 须为 #rrggbb 小写十六进制")
            require(isinstance(option["value"], str) and re.fullmatch(r"[a-z0-9-]+", option["value"])
                    and is_int(option["code"]) and 0 <= option["code"] <= 65_535,
                    where + " 的选项 value／code 无效")
            require(option["value"] not in values and option["code"] not in codes, where + " 的选项重复")
            values.add(option["value"])
            codes.add(option["code"])
        require(len({"swatch" in option for option in options}) == 1, where + " 的选项要么都写 swatch，要么都不写")
    elif kind == "text":
        require(is_int(parameter["maxLength"]) and 1 <= parameter["maxLength"] <= 256, where + " 的 maxLength 须为 1…256")
    elif kind == "material":
        require(parameter["kind"] in MATERIALS, where + " 的材料 kind 不认识")
        if "runWhenUnselected" in parameter:
            require(isinstance(parameter["runWhenUnselected"], bool)
                    and parameter["kind"] == "image" and "control" in parameter,
                    where + " 的 runWhenUnselected 只用于用户照片参数，须为布尔值")
        accept = parameter["accept"]
        require(isinstance(accept, list) and accept and set(accept) <= MATERIALS[parameter["kind"]]
                and len(set(accept)) == len(accept), where + " 的 accept 不符合材料种类")
    if "control" in parameter:
        control = parameter["control"]
        require(isinstance(control, dict), where + ".control 须为对象")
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
                    where + ".control.presets 须为非空、不重复的 #rrggbb 小写颜色数组")
        if "unselectedPhoto" in control:
            unselected = control["unselectedPhoto"]
            object_fields(unselected, {"summary", "clearTitle"}, set(), where + ".control.unselectedPhoto")
            require(parameter.get("runWhenUnselected") is True
                    and all(isinstance(key, str) and key for key in unselected.values()),
                    where + " 的 unselectedPhoto 只用于支持空选的照片控件，须提供两个文案 key")
        require("group" not in control or (isinstance(control["group"], str) and control["group"]),
                where + ".control.group 须为文案 key")
    selection = indexed_material(parameter)
    if selection is not None:
        object_fields(selection, {"index", "items"}, set(), where + ".default")
        require("control" not in parameter and "runWhenUnselected" not in parameter and parameter["kind"] != "font",
                where + " 的索引材料只能作为无控件的 GPU 材料")
        require(isinstance(selection["index"], str) and NAME.fullmatch(selection["index"]),
                where + ".default.index 须为参数或数值输出名")
        require(isinstance(selection["items"], list) and selection["items"], where + ".default.items 须为非空数组")
        paths = {check_parameter_value(parameter, item, f"{where}.default.items[{i}]")
                 for i, item in enumerate(selection["items"])}
        require(all(path.startswith("materials/") for path in paths), where + " 的索引材料须位于节点的 materials/ 下")
        return paths
    path = check_parameter_value(parameter, parameter["default"], where + ".default")
    return {path} if path is not None else set()


def check_crop_control(parameter, parameters, where):
    """crop 控件引用的参数，见 nodes.md#裁剪控件。"""
    crop = parameter["control"]["crop"]
    object_fields(crop, {"size"}, {"aspect", "turns", "angle", "mirror"}, where + ".crop")
    referenced = []

    def target(name, kind, label):
        item = parameters.get(name) if isinstance(name, str) else None
        require(item is not None and item["type"] == kind, f"{where} 的 {label} 须引用 {kind} 参数：{name}")
        referenced.append(name)
        return item

    size = crop["size"]
    require(isinstance(size, list) and len(size) == 2, where + " 的 size 须为 [宽, 高]")
    for name in size:
        item = target(name, "number", "size")
        require(item.get("unit") == "%" and item["min"] > 0 and item["max"] <= 100,
                f"{where} 的 size 参数 {name} 须为 % 单位、min 大于 0、max 不超过 100")
    if "aspect" in crop:
        item = target(crop["aspect"], "choice", "aspect")
        require(all(ASPECT.fullmatch(option["value"]) for option in item["options"]),
                where + " 的 aspect 选项须为 free、original 或 <宽>-<高>")
    if "turns" in crop:
        item = target(crop["turns"], "integer", "turns")
        require(item["min"] == 0 and item["max"] == 3, where + " 的 turns 须为 0…3 的 integer 参数")
    if "angle" in crop:
        item = target(crop["angle"], "number", "angle")
        require(item.get("unit") == "°" and -45 <= item["min"] and item["max"] <= 45,
                where + " 的 angle 须为 ° 单位、范围在 −45…45 之内")
    if "mirror" in crop:
        mirror = crop["mirror"]
        require(isinstance(mirror, list) and len(mirror) == 2, where + " 的 mirror 须为 [水平, 垂直]")
        for name in mirror:
            target(name, "boolean", "mirror")
    require(len(set(referenced)) == len(referenced) and parameter["id"] not in referenced,
            where + " 引用的参数须互不相同且不含裁剪框中心本身")


def check_control_condition(condition, parameters, where):
    object_fields(condition, {"parameter", "values"}, set(), where)
    selector_id = condition["parameter"]
    selector = parameters.get(selector_id, {}) if isinstance(selector_id, str) else {}
    require(selector.get("type") == "choice" and "control" in selector
            and "visibleWhen" not in selector["control"], where + " 须引用无条件显示的选择参数")
    values = condition["values"]
    options = {option["value"] for option in selector["options"]}
    require(isinstance(values, list) and values and all(isinstance(value, str) and value in options for value in values)
            and len(set(values)) == len(values), where + " 的 values 须为非空且无重复的有效选项数组")


def check_color_domain(declaration, parameters, where):
    """核对节点清单顶层的 colorDomain 声明，见 nodes.md#manifestjson。"""
    require(isinstance(declaration, dict), where + " 须为对象")

    def check_pair(pair, place):
        object_fields(pair, {"input", "output"}, set(), place)
        require(pair["input"] in COLOR_DOMAIN_INPUTS, place + ".input 须为 scene、display 或 any")
        require(pair["output"] in COLOR_DOMAIN_OUTPUTS, place + ".output 须为 scene、display 或 preserve")

    if "byParameter" in declaration:
        object_fields(declaration, {"byParameter", "cases"}, set(), where)
        selector_id = declaration["byParameter"]
        selector = parameters.get(selector_id, {}) if isinstance(selector_id, str) else {}
        require(selector.get("type") == "choice" and "control" in selector
                and "visibleWhen" not in selector["control"],
                where + ".byParameter 须引用无条件显示的选择参数")
        cases = declaration["cases"]
        options = {option["value"] for option in selector["options"]}
        require(isinstance(cases, dict) and set(cases) == options,
                where + ".cases 须恰好覆盖该选择参数的全部选项")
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
    """节点声明 passthroughWhenZero 且对应参数值全为零时，运行时会直通跳过，静态颜色域推导一并跳过。"""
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
    """返回节点在给定参数取值下的 (input_domain, output_domain)。"""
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
    """LUT 材料两端编码对应的选择参数，见 nodes.md#lut-编码声明。"""
    encodings = parameter["control"]["encodings"]
    require(parameter["type"] == "material" and parameter["kind"] == "lut3d", where + " 只能写在 lut3d 材料参数上")
    object_fields(encodings, {"input", "output"}, set(), where)
    names = [encodings["input"], encodings["output"]]
    require(all(isinstance(name, str) for name in names) and names[0] != names[1] and parameter["id"] not in names,
            where + " 的 input、output 须引用两个不同的其它参数")
    for name in names:
        item = parameters.get(name, {})
        require(item.get("type") == "choice" and "control" in item and "visibleWhen" not in item["control"],
                f"{where} 须引用带无条件控件的选择参数：{name}")
        unknown = sorted(option["value"] for option in item["options"] if option["value"] not in LUT_ENCODINGS)
        require(not unknown, f"{where} 引用的参数 {name} 含未登记的编码标识：{', '.join(unknown)}")


def check_layout_control(parameter, parameters, where):
    """layout 控件的几何类型与参数引用，见 nodes.md#布局控件。"""
    layout = parameter["control"]["layout"]
    require(isinstance(layout, dict), where + " 须为对象")
    kind = layout.get("kind")
    if kind == "overlay":
        object_fields(layout, {"kind"}, {"scale", "angle", "aspect", "image"}, where)
        require(parameter["type"] == "point" and ("scale" in layout or "angle" in layout),
                where + " 须写在 point 上并引用 scale 或 angle")
        require("aspect" not in layout or is_number(layout["aspect"]) and layout["aspect"] > 0,
                where + " 的 aspect 须为正数")
        if "image" in layout:
            name = layout["image"]
            image = parameters.get(name, {}) if isinstance(name, str) else {}
            require("aspect" not in layout and image.get("type") == "material" and image.get("kind") == "image"
                    and indexed_material(image) is None, where + " 的 image 须引用静态图片材料，且不能与 aspect 同时声明")
    elif kind == "region":
        object_fields(layout, {"kind", "range"}, {"angle", "transition", "circleWhen"}, where)
        require(parameter["type"] == "point", where + " 须写在 point 上")
        if "circleWhen" in layout:
            check_control_condition(layout["circleWhen"], parameters, where + ".circleWhen")
    elif kind == "frame":
        object_fields(layout, {"kind"}, set(), where)
        require(parameter["type"] == "number" and parameter.get("unit") == "%" and
                0 < parameter["min"] <= parameter["max"] <= 100, where + " 须写在 0 < min ≤ max ≤ 100 的百分数上")
    else:
        raise Invalid(where + " 的 kind 须为 overlay、region 或 frame")

    ids = []
    for field in ("scale", "angle", "range", "transition"):
        if field not in layout:
            continue
        name = layout[field]
        spec = parameters.get(name, {}) if isinstance(name, str) else {}
        control = spec.get("control", {})
        require(spec.get("type") == "number" and name != parameter["id"] and name not in ids
                and control.get("type", "slider") not in {"layout", "crop"} and "visibleWhen" not in control,
                where + f" 的 {field} 须引用不同的无条件数值参数")
        ids.append(name)
        unit = spec.get("unit")
        if field == "scale":
            require(unit in (None, "%") and spec["min"] > 0, where + " 的 scale 须为正数或正百分数")
        elif field == "angle":
            require(unit == "°", where + " 的 angle 须以度为单位")
        else:
            require(unit == "%" and spec["min"] >= 0, where + f" 的 {field} 须为非负百分数")


class Names:
    """节点内名称：参数、程序、计划、输出、temp、history、运行输入别名，互不重复。"""

    def __init__(self):
        self.seen = {}

    def add(self, name, where):
        require(isinstance(name, str) and NAME.fullmatch(name), where + " 的名称无效：" + str(name))
        require(name not in self.seen, f"节点内名称重复：{name}（{self.seen.get(name)} 与 {where}）")
        self.seen[name] = where


def check_template(template, parameters, where):
    require(isinstance(template, str) and len(template) <= 256, where + " 的 text 模板须为不超过 256 个字符")
    index = 0
    while index < len(template):
        char = template[index]
        if template.startswith(("{{", "}}"), index):
            index += 2
            continue
        if char == "}":
            raise Invalid(where + " 的模板有未配对的 }")
        if char == "{":
            end = template.find("}", index)
            require(end > index, where + " 的模板有未闭合的占位")
            token = template[index + 1:end]
            if token.startswith("parameter."):
                parameter = parameters.get(token[len("parameter."):])
                require(parameter is not None and parameter["type"] == "text",
                        where + " 的 {" + token + "} 须指向本节点的 text 参数")
            elif token.startswith("capture.datetime:"):
                require(len(token) > len("capture.datetime:"), where + " 的日期占位缺少格式")
            elif token.startswith("capture.exif."):
                require(token[len("capture.exif."):] in EXIF_FIELDS, where + " 的占位不认识：" + token)
            else:
                require(token in ("capture.address.city", "capture.address.text", "capture.location.altitude"), where + " 的占位不认识：" + token)
            index = end + 1
            continue
        index += 1


def check_capabilities(manifest, parameters, names, where):
    capabilities = manifest.get("capabilities", [])
    require(isinstance(capabilities, list), where + ".capabilities 须为数组")
    declared = {}
    for index, item in enumerate(capabilities):
        place = f"{where}.capabilities[{index}]"
        require(isinstance(item, dict), place + " 须为对象")
        semantic = item.get("semantic")
        require(semantic in SEMANTICS, place + " 的 semantic 不认识：" + str(semantic))
        optional = {"whenNonzero", "requiredBy"}
        # empty 只对可能为空的结果有意义，maximumAgeMilliseconds 只对分析结果有意义。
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
        require(item["missing"] in ("reject", "omit", "bypass"), place + " 的 missing 无效")
        require(item.get("empty", "allow") in ("allow", "reject"), place + " 的 empty 无效")
        age = item.get("maximumAgeMilliseconds", 0)
        require(is_int(age) and 0 <= age <= 120_000, place + " 的 maximumAgeMilliseconds 须为 0…120000")
        results = item.get("maximumResults", 1)
        require(is_int(results) and 1 <= results <= 32, place + " 的 maximumResults 须为 1…32")
        for name in item.get("whenNonzero", []):
            require(name in parameters and parameters[name]["type"] in ("number", "integer", "boolean", "choice"),
                    place + " 的 whenNonzero 只能列 number、integer、boolean、choice 参数")
        if "requiredBy" in item:
            required_by = item["requiredBy"]
            require(isinstance(required_by, list) and len(set(required_by)) == len(required_by)
                    and set(required_by) <= set(item.get("whenNonzero", [])),
                    place + " 的 requiredBy 须为不重复的数组，且是 whenNonzero 的子集")
        if semantic == "face.mesh":
            require(item["topology"] == "mediapipe-478", place + " 的 topology 须为 mediapipe-478")
        require(item.get("depthKind", "any") in ("metric", "any"), place + " 的 depthKind 须为 metric 或 any")
        if semantic == "text.raster":
            check_template(item["text"], parameters, place)
            font = parameters.get(item["font"])
            require(font is not None and font["type"] == "material" and font["kind"] == "font",
                    place + " 的 font 须为 font 材料参数的 id")
            size = item["fontSize"]
            require(is_number(size) and size > 0 or size in parameters and parameters[size]["type"] in ("number", "integer"),
                    place + " 的 fontSize 须为正数或数值参数 id")
            require("locale" not in item or isinstance(item["locale"], str) and LANGUAGE.fullmatch(item["locale"]),
                    place + " 的 locale 无效")
        declared[item["alias"]] = item
    return declared


def check_programs(manifest, files, parameters, names, where):
    programs = manifest["programs"]
    require(isinstance(programs, dict) and programs, where + ".programs 不能为空")
    outputs = {}
    for name, program in programs.items():
        place = f"{where}.programs.{name}"
        names.add(name, place)
        require(isinstance(program, dict) and program.get("type") in ("wgsl", "wasm"), place + " 的 type 须为 wgsl 或 wasm")
        if program["type"] == "wgsl":
            object_fields(program, {"type", "parameters", "entry", "source"}, set(), place)
            require(isinstance(program["entry"], str) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", program["entry"])
                    and not program["entry"].startswith(("G4", "g4_")), place + " 的 entry 无效或以 G4／g4_ 开头")
            require(declared_file(program["source"]) and program["source"]["bytes"] > 0, place + " 的 source 须为 {bytes, sha256}")
            outputs[name] = []
        else:
            object_fields(program, {"type", "parameters", "file"}, {"outputs", "buffers"}, place)
            path = program["file"]
            require(isinstance(path, str) and path.endswith(".wasm") and path in files
                    and files[path].startswith(b"\x00asm\x01\x00\x00\x00"), place + " 的 WASM 文件缺失或无效：" + str(path))
            outputs[name] = program.get("outputs", [])
            require(isinstance(outputs[name], list), place + ".outputs 须为数组")
            for output in outputs[name]:
                names.add(output, place + ".outputs")
            buffers = program.get("buffers", [])
            require(isinstance(buffers, list) and len(buffers) <= 6, place + ".buffers 最多 6 项")
            total = 0
            for buffer in buffers:
                object_fields(buffer, {"id", "maximumBytes"}, set(), place + ".buffers[]")
                names.add(buffer["id"], place + ".buffers")
                size = buffer["maximumBytes"]
                require(is_int(size) and size >= 16 and size % 16 == 0, place + " 的 maximumBytes 须为 16 的倍数且至少 16")
                total += size
            require(total <= 16 << 20, place + " 的缓冲合计超过 16 MiB")
        require(isinstance(program["parameters"], list), place + ".parameters 须为数组")
        for value in program["parameters"]:
            parameter = parameters.get(value)
            if parameter is not None:
                require(parameter["type"] != "text", place + " 不得读取 text 参数")
                require(program["type"] == "wgsl" or parameter["type"] != "material"
                        or parameter.get("runWhenUnselected") is True,
                        place + " 的 WASM 程序只能读取声明 runWhenUnselected 的照片是否选中")
    return outputs


def resource_names(plan):
    return {"temp." + name for name in plan.get("temp", {})} | {"history." + name for name in plan.get("history", {})}


def check_plan(name, plan, manifest, parameters, capabilities, outputs, where):
    place = f"{where}.execution.{name}"
    object_fields(plan, {"steps"}, {"geometry", "outputSize", "content", "rotation", "mirror", "prepare", "advance",
                                    "temp", "history"}, place)
    programs = manifest["programs"]
    geometry = plan.get("geometry", "preserve")
    require(geometry in ("preserve", "affine", "warp"), place + " 的 geometry 无效")
    require(("content" in plan) == (geometry == "affine"), place + " 只有 affine 计划写 content 且必须写")
    require(("outputSize" in plan) == (geometry == "affine"), place + " 只有 affine 计划写 outputSize 且必须写")
    require(geometry == "affine" or not {"rotation", "mirror"} & set(plan), place + " 只有 affine 计划写 rotation、mirror")
    authored = set(parameters)

    def readable_parameters(program, available, here):
        for value in programs[program]["parameters"]:
            require(value in authored or value in available, f"{here} 的程序 {program} 读取了此阶段尚不可用的值：{value}")

    used_wasm = []
    prepared = set()
    if "prepare" in plan:
        object_fields(plan["prepare"], {"program"}, set(), place + ".prepare")
        program = plan["prepare"]["program"]
        require(programs.get(program, {}).get("type") == "wasm", place + ".prepare 须为 WASM 程序")
        require(not programs[program].get("buffers"), place + ".prepare 的程序不得声明 buffers")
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
        require(programs.get(program, {}).get("type") == "wasm", place + ".advance 须为 WASM 程序")
        require(is_int(stage["stateBytes"]) and 0 <= stage["stateBytes"] <= 16 << 20, place + " 的 stateBytes 须为 0…16 MiB")
        require(isinstance(stage["inputs"], list), place + ".advance.inputs 须为数组")
        for item in stage["inputs"]:
            require(isinstance(item, str) and (item.startswith("history.") or item.startswith("data.")
                    and item[5:] in capabilities and capabilities[item[5:]]["semantic"] not in TEXTURED | EVENTS),
                    place + ".advance.inputs 只能列已声明、不带贴图的 data 或本计划的 history：" + str(item))
        require(len(stage["inputs"]) == len(set(stage["inputs"])), place + ".advance.inputs 不得重复")
        readable_parameters(program, prepared, place + ".advance")
        used_wasm.append(program)
        advanced = set(outputs[program])
        buffers = {buffer["id"] for buffer in programs[program].get("buffers", [])}
        advance_inputs = list(stage["inputs"])

    def count(value, label, low, high, extra=()):
        require(is_int(value) and low <= value <= high or isinstance(value, str) and value in extra,
                f"{place} 的 {label} 须为 {low}…{high} 的整数或对应阶段的输出名")

    if "outputSize" in plan:
        size = plan["outputSize"]
        require(isinstance(size, list) and len(size) == 2, place + ".outputSize 须为 [宽, 高]")
        for value in size:
            count(value, "outputSize", 1, 16_384, prepared)
    if "content" in plan:
        content = plan["content"]
        require(isinstance(content, list) and len(content) == 4 and all(
            is_number(value) or isinstance(value, str) and value in prepared for value in content),
            place + ".content 须为 4 个数值或 prepare 输出名")
    if "rotation" in plan:
        value = plan["rotation"]
        require(is_number(value) or isinstance(value, str) and value in prepared, place + ".rotation 须为数值或 prepare 输出名")
    if "mirror" in plan:
        value = plan["mirror"]
        require(value in (0, 1) and is_int(value) or isinstance(value, str) and value in prepared,
                place + ".mirror 须为 0、1 或 prepare 输出名")
    temp = plan.get("temp", {})
    history = plan.get("history", {})
    require(isinstance(temp, dict) and isinstance(history, dict), place + " 的 temp／history 须为对象")
    require(len(history) <= 8, place + " 的 history 最多 8 项")
    require(not set(temp) & set(history), place + " 的 temp 与 history 名字重复：" + ", ".join(sorted(set(temp) & set(history))))
    for label, table in (("temp", temp), ("history", history)):
        for key, value in table.items():
            require(isinstance(key, str) and NAME.fullmatch(key), f"{place}.{label} 的名字无效：{key}")
            object_fields(value, set() if label == "temp" else {"size"}, {"size", "downscale", "format"},
                          f"{place}.{label}.{key}")
            require(value.get("format", "rgba32float") in FORMATS, f"{place}.{label}.{key} 的 format 无效")
            require(not ("size" in value and "downscale" in value), f"{place}.{label}.{key} 不能同时写 size 与 downscale")
            if "size" in value:
                require(isinstance(value["size"], list) and len(value["size"]) == 2, f"{place}.{label}.{key}.size 须为 [宽, 高]")
                for item in value["size"]:
                    count(item, label + ".size", 1, 16_384, prepared if label == "temp" else ())
            if "downscale" in value:
                require(label == "temp", f"{place}.history.{key} 不能写 downscale")
                count(value["downscale"], "downscale", 1, 64)
    advance_history = [item[8:] for item in advance_inputs if item.startswith("history.")]
    for key in advance_history:
        require(key in history, f"{place}.advance.inputs 读取了本计划未声明的 history：{key}")
    require(sum(math.prod(history[key]["size"]) for key in advance_history) <= 131_072,
            place + ".advance.inputs 读取的 history 合计超过 131 072 像素")

    def format_of(resource):
        if resource == "output":
            return "rgba32float"
        table = temp if resource.startswith("temp.") else history
        return table[resource.split(".", 1)[1]].get("format", "rgba32float")

    readable = {"input"} | resource_names(plan) | {"advance." + name for name in buffers} | {
        "data." + alias for alias in capabilities}
    steps = plan["steps"]
    require(isinstance(steps, list) and 1 <= len(steps) <= 64, place + " 的 steps 须为 1…64 步")
    analyzed = set()
    wasm_steps = False
    writes_history = False
    layouts = []
    for index, step in enumerate(steps):
        here = f"{place}.steps[{index}]"
        require(isinstance(step, dict) and isinstance(step.get("program"), str) and step["program"] in programs,
                here + " 的 program 不存在")
        program = programs[step["program"]]
        last = index == len(steps) - 1
        available = prepared | advanced | analyzed
        if program["type"] == "wasm":
            object_fields(step, {"program", "inputs"}, set(), here)
            require(not last, here + " 最后一步须为写 output 的 GPU 步骤")
            require(isinstance(step["inputs"], list), here + ".inputs 须为数组")
            for item in step["inputs"]:
                require(isinstance(item, str) and item.startswith("temp.") and "size" in temp.get(item[5:], {}) and all(
                    is_int(value) for value in temp[item[5:]]["size"]), here + " 的 WASM 步骤只能读取以数值 size 声明的 temp")
            require(sum(math.prod(temp[item[5:]]["size"]) for item in step["inputs"]) <= 1_048_576,
                    here + " 的 WASM 步骤读取合计超过 1 048 576 像素")
            readable_parameters(step["program"], available, here)
            used_wasm.append(step["program"])
            analyzed |= set(outputs[step["program"]])
            readable |= {"analyze." + buffer["id"] for buffer in program.get("buffers", [])}
            wasm_steps = True
            continue
        object_fields(step, {"program", "inputs", "output", "reads"}, {"dispatch", "repeat"}, here)
        require(isinstance(step["inputs"], list) and all(isinstance(item, str) and item in readable for item in step["inputs"]),
                here + " 的 inputs 引用了不存在的资源")
        for item in step["inputs"]:
            if item.startswith("data.") and capabilities[item[5:]]["semantic"] in EVENTS:
                raise Invalid(here + " 的事件只能交给 advance")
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
                        f"{here} 的 {param_id} 材料索引无法覆盖 {index} 的全部选项 code")
            elif selector.get("type") == "integer":
                require(0 <= selector["min"] and selector["max"] < count_items,
                        f"{here} 的 {param_id} 材料索引无法覆盖 {index} 的整数范围")
            else:
                raise Invalid(f"{here} 的 {param_id} 材料索引须来自 choice、integer 或本计划的 prepare／advance 数值输出")
        output = step["output"]
        require(isinstance(output, str) and (output == "output" if last else output in resource_names(plan)),
                here + (" 最后一步须写 output" if last else " 的 output 须为本计划的 temp 或 history"))
        writes_history = writes_history or output.startswith("history.")
        reads = step["reads"]
        radius = reads.get("radius") if isinstance(reads, dict) and set(reads) == {"radius"} else None

        def radius_value(value):
            return is_int(value) and 0 <= value <= 1024 or isinstance(value, str) and value in prepared

        radius_ok = radius is not None and (
            isinstance(radius, list) and len(radius) == 2 and all(map(radius_value, radius)) or radius_value(radius))
        require(reads in ("pixel", "whole") or radius_ok, here + " 的 reads 无效")
        dispatch = step.get("dispatch", "pixel")
        require(dispatch in ("pixel", "row"), here + " 的 dispatch 无效")
        require(dispatch != "row" or reads == "whole", here + " 的 row 调度须写 reads: \"whole\"")
        require(not output.startswith("history.") or reads == "whole", here + " 写 history 的步骤须为 reads: \"whole\"")
        if "repeat" in step:
            require(output != "output", here + " 写 output 的步骤不得写 repeat")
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
                here + " 的输出与按区域绑定的输入不是恒等、缩放或 affine 映射，须写 reads: \"whole\"")
        materials = [parameters[value]["kind"] for value in program["parameters"]
                     if value in parameters and parameters[value]["type"] == "material"]
        storage = 2 + materials.count("buffer") + len(data_items)
        sampled = len(images) + sum(kind in ("image", "numericImage", "lut3d") for kind in materials) + textured.count("tex")
        require(storage <= 8, here + f" 使用 {storage} 个 storage buffer，超过 8")
        require(sampled <= 16, here + f" 使用 {sampled} 张采样贴图，超过 16")
        layouts.append((step["program"], (len(images), bound, format_of(output)), dispatch, here))
    require(len(used_wasm) == len(set(used_wasm)), place + " 中同一 WASM 程序只能用于一个阶段或步骤")
    advance = plan.get("advance")
    stateful = bool(advance and advance["stateBytes"] > 0) or bool(history)
    state = json.dumps([advance and [advance["program"], advance["stateBytes"]],
                        {key: [value["size"], value.get("format", "rgba32float")] for key, value in history.items()}],
                       sort_keys=True)
    return {"geometry": geometry, "wasmSteps": wasm_steps, "stateful": stateful, "state": state,
            "writesHistory": writes_history, "layouts": layouts, "resources": set(temp) | set(history),
            "advanceInputs": advance_inputs}


def check_unused(manifest, parameters, capabilities, outputs, common, material_paths, label, warnings):
    """按“不含无用内容”核对清单层面的无用程序、计划、中间资源、输出、参数与运行输入。"""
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
                    require(item in written, here + f" 读取了此前尚未写入的 {item}")
                    read.add(item)
                elif item.startswith("history."):
                    history_read.add(item)
                elif item.startswith("advance."):
                    buffer_reads.add(item[8:])
                elif item.startswith("analyze."):
                    buffer_reads.add(item[8:])
            output = step.get("output", "")
            if output.startswith("temp."):
                require(output not in written, here + f" 再次写入 {output}：每个 temp 只由一个步骤写入")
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
        require(not declared - written, place + " 声明了从未写入的 temp：" + ", ".join(sorted(declared - written)))
        require(not written - read, place + " 写入的 temp 之后没有被读取：" + ", ".join(sorted(written - read)))
    histories = {"history." + key for plan in execution.values() for key in plan.get("history", {})}
    require(not histories - history_written, label + " 的 history 从未被写入：" + ", ".join(sorted(histories - history_written)))
    require(not histories - history_read, label + " 的 history 从未被读取：" + ", ".join(sorted(histories - history_read)))
    require(not programs.keys() - used_programs, label + " 有未被任何计划使用的程序：" + ", ".join(sorted(programs.keys() - used_programs)))
    used_plans = {variant["plan"] for variant in variants.values()}
    require(not execution.keys() - used_plans, label + " 有未被任何用途引用的计划：" + ", ".join(sorted(execution.keys() - used_plans)))
    read_values = {value for program in programs.values() for value in program["parameters"]}
    read_values.update(selection["index"] for parameter in parameters.values()
                       if (selection := indexed_material(parameter)) is not None)
    produced = {value for values in outputs.values() for value in values}
    require(not produced - read_values - numeric_uses,
            label + " 有从未被使用的数值输出：" + ", ".join(sorted(produced - read_values - numeric_uses)))
    buffers = {buffer["id"] for program in programs.values() for buffer in program.get("buffers", [])}
    require(not buffers - buffer_reads, label + " 有从未被步骤读取的 advance／analyze 缓冲：" + ", ".join(sorted(buffers - buffer_reads)))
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
            label + " 有未被程序、文字、运行输入条件或控件使用的参数：" + ", ".join(sorted(parameters.keys() - used_parameters)))
    enabled = {alias for variant in variants.values() for alias in variant["capabilities"]}
    require(not capabilities.keys() - enabled, label + " 有未在任何用途启用的运行输入：" + ", ".join(sorted(capabilities.keys() - enabled)))
    for use, variant in variants.items():
        plan = execution[variant["plan"]]
        referenced = {item[5:] for step in plan["steps"] for item in step["inputs"] if item.startswith("data.")}
        referenced |= {item[5:] for item in plan.get("advance", {}).get("inputs", []) if item.startswith("data.")}
        for alias in variant["capabilities"]:
            semantic = capabilities[alias]["semantic"]
            if semantic in EVENTS:
                require("advance" in plan, f"{label}.variants.{use} 的 {alias} 没有 advance 接收事件")
                if semantic in {"device.shake", "audio.onset"}:
                    require(use in {"preview", "video"} and (plan["advance"]["stateBytes"] > 0 or plan.get("history")),
                            f"{label}.variants.{use} 的 {alias} 须用于有状态的取景或视频计划")
            else:
                require(alias in referenced, f"{label}.variants.{use} 启用的 {alias} 没有被该用途的计划读取")
    seen = {}
    for path in sorted(common):
        if path.startswith("localizations/"):
            continue
        digest = sha(common[path])
        require(digest not in seen, f"{label} 的 {path} 与 {seen.get(digest)} 内容相同，同一内容不重复存放")
        seen[digest] = path
    wasm_files = {program["file"] for program in programs.values() if program["type"] == "wasm"}
    stray = {path for path in common if path.startswith("programs/")} - wasm_files
    require(not stray, label + " 的 programs/ 有未被程序引用的文件：" + ", ".join(sorted(stray)[:5]))
    referenced_paths = material_paths | wasm_files
    loose = sorted(path for path in common if path.startswith("materials/") and path not in referenced_paths)
    if loose:
        warnings.append(label + " 的材料未被参数默认值引用，请确认是供配方选用的：" + ", ".join(loose[:5])
                        + ("…" if len(loose) > 5 else ""))


def check_variant_fields(variant, use, where):
    optional = {"hdr"} if use == "photo" else set()
    object_fields(variant, {"plan", "capabilities"}, optional, where)
    if "hdr" in variant:
        highlights = variant["hdr"]
        require(isinstance(highlights, str) and highlights in ("preserve", "discard"),
                where + ".hdr 须为 preserve 或 discard")


def check_node(files, where="节点", label="manifest.json", *, official=False, third_party=False):
    """核对一个节点目录（已去掉路径前缀）。返回报告与参数定义。

    third_party 时按第三方节点核对：ID 不得以 `ai.oude.node.` 开头，GPU 程序须带 shaders/，
    builds/ 只提示 App 不加载。否则按内置官方节点的制作流程核对平台构建。"""
    require(MANIFEST in files, where + " 缺少 manifest.json")
    raw_manifest = files[MANIFEST]
    manifest = read_json(raw_manifest, label)
    required = {"type", "abi", "id", "version", "category", "author", "defaultLanguage", "title",
                "description", "localizations", "parameters", "programs", "execution", "variants", "cover",
                "license", "files"}
    object_fields(manifest, required, {"derivedFrom", "capabilities", "passthroughWhenZero", "inputPlane",
                                       "colorDomain", "offlineTrigger"}, label)
    require(manifest["type"] == TYPES["node"], label + " 的 type 须为 ai.oude.node")
    check_abi(manifest, label)
    check_identity("node", manifest["id"], manifest["version"], label)
    require(not third_party or not (manifest["id"] + ".").startswith(OFFICIAL_PREFIX),
            f"{label} 的节点 ID {manifest['id']} 使用了 GUGU 官方节点的保留前缀 {OFFICIAL_PREFIX}，App 将整包拒绝；"
            "请改用自己的节点 ID")
    check_author(manifest["author"], label)
    if "derivedFrom" in manifest:
        check_derived(manifest["derivedFrom"], "node", label, manifest["id"])
    warnings = []
    if manifest["category"] not in NODE_CATEGORIES:
        require(isinstance(manifest["category"], str), label + " 的 category 须为字符串")
        warnings.append(f"{label} 的分类 {manifest['category']} 不认识，App 将按 other 显示")

    common = {path: data for path, data in files.items()
              if path != MANIFEST and not path.startswith("builds/")}
    check_file_table(manifest["files"], common, label)
    allowed = ("programs/", "shaders/", "materials/", "localizations/", "licenses/")
    require(all(path == COVER or path.startswith(allowed) for path in common),
            label + " 有发行目录以外的文件：" + ", ".join(sorted(
                path for path in common if path != COVER and not path.startswith(allowed))[:5]))
    # shaders/<程序名>.wgsl 是 GPU 程序的完整 WGSL，见 nodes.md 的“节点包格式”；其它源码不进包。
    wgsl_programs = {name: program for name, program in manifest["programs"].items()
                     if isinstance(program, dict) and program.get("type") == "wgsl"}
    shaders = {path for path in common if path.startswith("shaders/")}
    expected_shaders = {f"shaders/{name}.wgsl" for name in wgsl_programs}
    require(shaders <= expected_shaders, label + " 的 shaders/ 只能放各 GPU 程序的 <程序名>.wgsl："
            + ", ".join(sorted(shaders - expected_shaders)[:5]))
    require((not shaders and not third_party) or shaders == expected_shaders,
            label + " 的 shaders/ 须包含全部 GPU 程序（第三方节点由 App 在导入时编译）："
            + ", ".join(sorted(expected_shaders - shaders)[:5]))
    for name, program in wgsl_programs.items():
        path = f"shaders/{name}.wgsl"
        if path in common:
            require(len(common[path]) == program["source"]["bytes"] and sha(common[path]) == program["source"]["sha256"],
                    f"{label} 的 {path} 与 programs.{name}.source 的字节数或 SHA-256 不符")
    require(not any(path.endswith((".metal", ".c", ".cpp", ".rs", ".swift"))
                    or (path.endswith(".wgsl") and path not in shaders) for path in common),
            label + " 包内不得含 shaders/ 以外的源码")
    require(manifest["cover"] == COVER, label + " 的 cover 须为 media/cover.jpg")
    check_cover(common, label, (640, 480), warnings)
    require(isinstance(manifest["license"], str) and manifest["license"].startswith("licenses/")
            and manifest["license"] in common, label + " 的 license 须为包内 licenses/ 下的文件")

    names = Names()
    require(isinstance(manifest["parameters"], list), label + ".parameters 须为数组")
    parameters = {}
    material_paths = set()
    for index, parameter in enumerate(manifest["parameters"]):
        paths = check_parameter(parameter, f"{label}.parameters[{index}]", names)
        missing = paths - common.keys()
        require(not missing, f"{label}.parameters[{index}] 的材料不在包内：" + ", ".join(sorted(missing)[:5]))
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
                    f"{label} 参数 {parameter['id']} 的控件 {control['type']} 不能用于 {parameter['type']} 参数")
            warnings.append(f"{label} 参数 {parameter['id']} 的控件 {control['type']} 不认识，App 将按该类型的默认控件显示")
        if control.get("type") == "crop":
            check_crop_control(parameter, parameters, f"{label} 参数 {parameter['id']} 的裁剪控件")
        if control.get("type") == "layout":
            check_layout_control(parameter, parameters, f"{label} 参数 {parameter['id']} 的布局控件")
        if "visibleWhen" in control:
            check_control_condition(control["visibleWhen"], parameters, f"{label} 参数 {parameter['id']} 的显示条件")
        if "encodings" in control:
            check_lut_encodings(parameter, parameters, f"{label} 参数 {parameter['id']} 的 LUT 编码声明")
    check_localizations(manifest, common, keys, label, official=official)
    capabilities = check_capabilities(manifest, parameters, names, label)
    outputs = check_programs(manifest, common, parameters, names, label)
    produced = {value for values in outputs.values() for value in values}
    for name, program in manifest["programs"].items():
        for value in program["parameters"]:
            require(value in parameters or value in produced, f"{label}.programs.{name} 读取了不存在的参数或输出：{value}")

    execution = manifest["execution"]
    require(isinstance(execution, dict) and execution, label + ".execution 不能为空")
    plans = {}
    for name, plan in execution.items():
        names.add(name, f"{label}.execution.{name}")
        plans[name] = check_plan(name, plan, manifest, parameters, capabilities, outputs, label)
    variants = manifest["variants"]
    object_fields(variants, {"preview", "photo", "video"}, set(), label + ".variants")
    for use, variant in variants.items():
        place = f"{label}.variants.{use}"
        check_variant_fields(variant, use, place)
        require(variant["plan"] in execution, place + " 的 plan 不存在")
        enabled = variant["capabilities"]
        require(isinstance(enabled, list) and set(enabled) <= capabilities.keys() and len(set(enabled)) == len(enabled),
                place + " 的 capabilities 须为已声明的别名")
        plan = execution[variant["plan"]]
        referenced = {item[5:] for step in plan["steps"] for item in step.get("inputs", []) if item.startswith("data.")}
        referenced |= {item[5:] for item in plan.get("advance", {}).get("inputs", []) if item.startswith("data.")}
        require(referenced <= set(enabled), place + " 未启用计划引用的运行输入：" + ", ".join(sorted(referenced - set(enabled))))
        require(use == "photo" or not plans[variant["plan"]]["wasmSteps"], place + " 的计划含 WASM 步骤，只有照片计划可以使用")
        for alias in enabled:
            require(capabilities[alias]["missing"] != "bypass" or plans[variant["plan"]]["geometry"] == "preserve",
                    place + f" 启用的 {alias} 为 bypass，只允许 preserve 计划")
        if use == "photo" and any(capabilities[alias]["semantic"] == "image.headroom" for alias in enabled) \
                and variant.get("hdr") != "preserve":
            warnings.append(place + " 启用了 image.headroom，但未将 hdr 声明为 preserve；照片 HDR 备选遍不会执行")
    require(not plans[variants["photo"]["plan"]]["writesHistory"], label + " 的照片计划不得写入 history")
    for resource in set().union(*(plan["resources"] for plan in plans.values())):
        require(resource not in names.seen, f"{label} 的 temp／history 名字与其它节点内名称重复：{resource}")
    layouts, dispatches = {}, {}
    for plan in plans.values():
        for program, layout, dispatch, here in plan["layouts"]:
            require(layouts.setdefault(program, layout) == layout,
                    f"{here} 中程序 {program} 的绑定布局与其它步骤不一致（图像数、data／advance 绑定或输出格式）")
            dispatches.setdefault(program, set()).add(dispatch)
    for name, program in wgsl_programs.items():
        path = f"shaders/{name}.wgsl"
        if path in common:
            expected_format = layouts[name][2] if name in layouts else None
            check_wgsl_source(common[path], program["entry"], expected_format,
                              dispatches.get(name, set()), f"{label} 的 {path}")
    used = [plans[variant["plan"]] for variant in variants.values()]
    require(len({plan["geometry"] for plan in used}) == 1, label + " 各用途计划的 geometry 必须相同")
    # 输入平面（node-interface.md#输入平面）：sensor 时各用途计划的输出尺寸须等于输入，不能是 affine。
    plane = manifest.get("inputPlane", "upright")
    require(plane in ("upright", "sensor"), label + " 的 inputPlane 须为 upright 或 sensor")
    require(plane == "upright" or all(plan["geometry"] != "affine" for plan in used),
            label + " 声明 inputPlane: sensor 时，各用途计划的 geometry 不能是 affine")
    if any(plan["stateful"] for plan in used):
        require(len({plan["state"] for plan in used}) == 1,
                label + " 有状态节点的各用途计划须使用相同的 advance 与 history 声明")
    if "passthroughWhenZero" in manifest:
        # 直通承诺：列出的参数全为零时输出等于输入（node-interface.md#直通承诺）。
        zero = manifest["passthroughWhenZero"]
        require(isinstance(zero, list) and zero and len(set(zero)) == len(zero)
                and all(name in parameters and parameters[name]["type"] in ("number", "integer", "boolean", "choice")
                        for name in zero),
                label + " 的 passthroughWhenZero 须为不重复的 number、integer、boolean、choice 参数")
        require(not any(plan["stateful"] for plan in plans.values()),
                label + " 的 passthroughWhenZero 只允许无状态节点声明")
    if "colorDomain" in manifest:
        check_color_domain(manifest["colorDomain"], parameters, label + ".colorDomain")
    if "offlineTrigger" in manifest:
        trigger = manifest["offlineTrigger"]
        place = label + ".offlineTrigger"
        object_fields(trigger, {"kind", "stillSeconds", "videoIntervalSeconds"}, set(), place)
        kind = trigger["kind"]
        require(kind in ("tap", "swipe", "shake"), place + ".kind 须为 tap、swipe 或 shake")
        still = trigger["stillSeconds"]
        interval = trigger["videoIntervalSeconds"]
        require(isinstance(still, list) and len(still) == 2
                and all(is_number(value) for value in still)
                and 0 < still[0] <= still[1] <= 10,
                place + ".stillSeconds 须为满足 0 < min <= max <= 10 的二元数组")
        require(isinstance(interval, list) and len(interval) == 2
                and all(is_number(value) for value in interval)
                and 0.5 <= interval[0] <= interval[1] <= 30,
                place + ".videoIntervalSeconds 须为满足 0.5 <= min <= max <= 30 的二元数组")
        require(plans[variants["video"]["plan"]]["stateful"], place + " 只允许有状态节点声明")
        required_semantic = "device.shake" if kind == "shake" else "touch"
        video_caps = [capabilities[alias] for alias in variants["video"]["capabilities"]]
        require(any(cap["semantic"] == required_semantic and cap["missing"] != "reject" for cap in video_caps),
                place + f" 要求 video 用途启用非 reject 的 {required_semantic}")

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
            warnings.append(f"{label} 带有 builds/（{', '.join(targets)}）：App 不加载第三方节点包里的平台构建，"
                            "只按 shaders/ 在导入时编译，可删除以减小包体")
    else:
        for target in targets:
            builds[target] = check_build(files, target, package, gpu, label, dispatches, warnings, manifest["abi"])
        if gpu and not shaders and not builds:
            warnings.append(f"{label} 既无 shaders/ 也无平台构建：App 无法使用")
    return {"kind": "node", "id": manifest["id"], "version": manifest["version"], "abi": manifest["abi"],
            "digest": package, "shaders": bool(shaders), "builds": builds, "warnings": warnings}, manifest, parameters


def listed_build_files(files, root, build, place):
    """不认识的 target 或更高版本的 build.json：只核对文件列表与目录一一对应。"""
    programs = build.get("programs") if isinstance(build, dict) else None
    require(isinstance(programs, dict) and all(isinstance(entry, dict) and isinstance(entry.get("file"), str)
                                               for entry in programs.values()), place + " 的 build.json 没有可读的文件列表")
    listed = {entry["file"] for entry in programs.values()} | {root + "build.json"}
    present = {path for path in files if path.startswith(root)}
    require(listed == present, place + " 的 build.json 文件列表与目录内文件不一致")


def check_build(files, target, package, gpu, label, dispatches, warnings, abi):
    root = f"builds/{target}/"
    place = f"{label} 的平台构建 {target}"
    require(root + "build.json" in files, place + " 缺少 build.json")
    raw = files[root + "build.json"]
    build = read_json(raw, root + "build.json")
    if target not in PLATFORMS:
        listed_build_files(files, root, build, place)
        warnings.append(place + "：target 不认识，只核对了文件列表；App 不加载该构建")
        return {"build": sha(raw), "checked": "file-list-only"}
    object_fields(build, {"node", "target", "requirements", "toolchain", "programs"}, set(), place)
    require(build["node"] == package, place + " 的 node 与包身份不符")
    require(build["target"] == target, place + " 的 target 与目录名不符")
    toolchain = build["toolchain"]
    object_fields(toolchain, {"compiler", "abi"}, set(), place + ".toolchain")
    require(isinstance(toolchain["compiler"], str) and toolchain["compiler"].strip()
            and isinstance(toolchain["abi"], str) and SHA256.fullmatch(toolchain["abi"]), place + " 的 toolchain 无效")
    expected = abi_layout_sha256(abi)
    require(expected is None or toolchain["abi"] == expected,
            f"{place} 的 toolchain.abi 与 abi {abi} 布局文件的规范化摘要不符，App 不加载该构建；需按现行布局文件重新编译")
    requirements = build["requirements"]
    if target.startswith("metal-"):
        object_fields(requirements, {"os"}, set(), place + ".requirements")
        require(isinstance(requirements["os"], str) and re.fullmatch(r"[0-9]+\.[0-9]+(\.[0-9]+)?", requirements["os"]),
                place + " 的 requirements.os 无效")
    else:
        object_fields(requirements, {"api", "androidApi"}, set(), place + ".requirements")
        require(isinstance(requirements["api"], str) and re.fullmatch(r"[0-9]+\.[0-9]+", requirements["api"])
                and is_int(requirements["androidApi"]) and requirements["androidApi"] > 0, place + " 的 requirements 无效")
    programs = build["programs"]
    require(isinstance(programs, dict) and programs.keys() == gpu, place + " 的 programs 须与清单中的 GPU 程序一一对应")
    extension, magic = PLATFORMS[target]
    used = {root + "build.json"}
    for name, entry in programs.items():
        fields = {"file", "bytes", "sha256", "workgroupSize"} | ({"storageLengthSlots"} if target.startswith("metal-") else set())
        optional = {"threadgroupMemoryLengths"} if target.startswith("metal-") else set()
        object_fields(entry, fields, optional, f"{place}.programs.{name}")
        path = entry["file"]
        require(isinstance(path, str) and path.startswith(root) and path.endswith(extension) and path in files
                and path not in used, f"{place} 缺少或重复的编译文件：{path}")
        data = files[path]
        require((entry["bytes"], entry["sha256"]) == (len(data), sha(data)), f"{place} 编译文件大小或摘要不符：{path}")
        require(data.startswith(magic), f"{place} 编译文件类型不符：{path}")
        size = entry["workgroupSize"]
        require(isinstance(size, list) and len(size) == 3 and all(
            is_int(value) and 0 < value <= limit for value, limit in zip(size, (256, 256, 64)))
            and math.prod(size) <= 256, f"{place} 的 workgroupSize 无效：{name}")
        modes = dispatches.get(name, set())
        require("pixel" not in modes or size[2] == 1, f"{place} 的 {name} 用于 pixel 调度，workgroupSize 的 z 须为 1")
        require("row" not in modes or size[1:] == [1, 1], f"{place} 的 {name} 用于 row 调度，workgroupSize 须为 (N, 1, 1)")
        if "storageLengthSlots" in entry:
            slots = entry["storageLengthSlots"]
            require(isinstance(slots, list) and len(slots) <= 8 and len(set(slots)) == len(slots)
                    and all(is_int(slot) and 0 <= slot < 30 for slot in slots), f"{place} 的 storageLengthSlots 无效：{name}")
        if "threadgroupMemoryLengths" in entry:
            lengths = entry["threadgroupMemoryLengths"]
            require(isinstance(lengths, list) and 1 <= len(lengths) <= 31
                    and all(is_int(length) and 16 <= length <= 16_384 and length % 16 == 0 for length in lengths)
                    and sum(lengths) <= 16_384, f"{place} 的 threadgroupMemoryLengths 无效：{name}")
        used.add(path)
    stray = {path for path in files if path.startswith(root)} - used
    require(not stray, place + " 有未列入 build.json 的文件：" + ", ".join(sorted(stray)[:5]))
    return {"build": sha(raw), "checked": "full"}


# ---------------------------------------------------------------- 配方


def check_instance_position(instance, where):
    if "position" in instance:
        position = instance["position"]
        require(isinstance(position, list) and len(position) == 2
                and all(is_number(value) and abs(value) <= 100_000 for value in position),
                where + ".position 须为 [x, y]，两个坐标均须为绝对值不超过 100000 的有限数值")


def check_raw_development(groups, sources):
    where = "inputs[0].rawDevelopment"
    require(isinstance(groups, dict) and groups, where + " 须为非空对象")
    require(groups.keys() <= ({"raw", "linear-raw"} & set(sources)),
            where + " 只接受该输入已启用的 raw、linear-raw 来源")
    for source, group in groups.items():
        path = f"{where}.{source}"
        object_fields(group, {"basePolicy", "overrides"}, set(), path)
        policy = group["basePolicy"]
        require(policy in ("system", "custom"), path + ".basePolicy 须为 system 或 custom")
        minimum = -1 if policy == "system" else 0
        ranges = {"exposure": (-2, 2), "tone": (0, 1), "shadow": (-1, 1),
                  "localTone": (minimum, 1), "sharpness": (minimum, 1), "noiseReduction": (minimum, 1)}
        overrides = group["overrides"]
        object_fields(overrides, set(), set(ranges), path + ".overrides")
        for key, value in overrides.items():
            low, high = ranges[key]
            require(is_number(value) and low <= value <= high,
                    f"{path}.overrides.{key} 须为 {low} 到 {high} 的数")


def check_photo_acquisition(acquisition, where="uses.photo.acquisition"):
    object_fields(acquisition, {"mode"}, {"halfSeconds", "processing", "shots"}, where)
    mode = acquisition["mode"]
    if mode == "single":
        object_fields(acquisition, {"mode"}, set(), where)
    elif mode == "continuous":
        object_fields(acquisition, {"mode", "halfSeconds", "processing"}, set(), where)
        duration = acquisition["halfSeconds"]
        require(is_int(duration) and 6 <= duration <= 30, where + ".halfSeconds 须为 6 至 30 的整数")
        require(acquisition["processing"] in ("light-trails", "water-mist"),
                where + ".processing 须为 light-trails 或 water-mist")
    else:
        require(mode in ("exposure-bracket", "focus-bracket"), where + ".mode 未知")
        object_fields(acquisition, {"mode", "shots"}, set(), where)
        shots = acquisition["shots"]
        require(is_int(shots) and shots in (3, 5), where + ".shots 须为 3 或 5")


def check_recipe(files, *, official=False, catalog=None):
    """引用 `ai.oude.node.` 开头 ID 的实例为官方节点，不随包放节点，由 App 按 ID 与 a.b 系列解析；
    catalog 为可选的官方节点清单，提供时额外核对所引用版本是否内置。
    非 official 检查时随包放了保留前缀的节点即整包拒绝，其余节点按第三方节点核对。"""
    third_party = not official
    manifest_raw = files[MANIFEST]
    manifest = read_json(manifest_raw, MANIFEST)
    required = {"type", "abi", "id", "version", "category", "defaultLanguage", "title", "description",
                "localizations", "seed", "inputs", "outputs", "nodes", "routes", "uses", "cover", "license", "files"}
    object_fields(manifest, required, {"derivedFrom", "tags", "author", "firstUseHint", "quickSettings"}, MANIFEST)
    require(manifest["type"] == TYPES["recipe"], "type 须为 ai.oude.recipe")
    check_abi(manifest, MANIFEST)
    check_identity("recipe", manifest["id"], manifest["version"], MANIFEST)
    if "author" in manifest:
        check_author(manifest["author"], MANIFEST)
    if "derivedFrom" in manifest:
        check_derived(manifest["derivedFrom"], "recipe", MANIFEST, manifest["id"])
    require("tags" not in manifest or isinstance(manifest["tags"], list) and all(
        isinstance(tag, str) and tag.strip() for tag in manifest["tags"]), "tags 须为字符串数组")
    require(is_int(manifest["seed"]) and 0 <= manifest["seed"] <= 0xffffffff, "seed 须为 0…4 294 967 295 的整数")
    warnings = []
    require(isinstance(manifest["category"], str), "category 须为字符串")
    if manifest["category"] not in RECIPE_CATEGORIES:
        warnings.append(f"分类 {manifest['category']} 不认识，App 将归为未分类")

    builds = {path for path in files if re.fullmatch(r"nodes/[^/]+/[^/]+/builds/.*", path)}
    common = {path: data for path, data in files.items() if path != MANIFEST and path not in builds}
    check_file_table(manifest["files"], common, MANIFEST)
    allowed = ("nodes/", "materials/", "localizations/", "licenses/")
    require(all(path == COVER or path.startswith(allowed) for path in common),
            "有配方目录以外的文件：" + ", ".join(sorted(
                path for path in common if path != COVER and not path.startswith(allowed))[:5]))
    require(manifest["cover"] == COVER, "cover 须为 media/cover.jpg")
    check_cover(common, "配方", (1280, 960), warnings)
    require(isinstance(manifest["license"], str) and manifest["license"].startswith("licenses/")
            and manifest["license"] in common, "license 须为包内 licenses/ 下的文件")
    text_keys = {manifest["title"], manifest["description"]}
    first_use_hint = manifest.get("firstUseHint")
    if "firstUseHint" in manifest:
        require(isinstance(first_use_hint, str) and first_use_hint.strip(HINT_WHITESPACE), "firstUseHint 须为非空文案键")
        text_keys.add(first_use_hint)
    quick_settings = manifest.get("quickSettings", [])
    if "quickSettings" in manifest:
        require(manifest["abi"] >= 2, "quickSettings 需要 ABI 2")
    require(isinstance(quick_settings, list) and len(quick_settings) <= 5, "quickSettings 须为最多五项的数组")
    quick_titles = set()
    for index, setting in enumerate(quick_settings):
        where = f"quickSettings[{index}]"
        object_fields(setting, {"title", "targets"}, set(), where)
        require(isinstance(setting["title"], str) and setting["title"].strip(), where + " 的 title 须为文案键")
        quick_titles.add(setting["title"])
    check_localizations(manifest, common, text_keys | quick_titles, "配方", official=official,
                        first_use_hint=first_use_hint, nonempty_default_keys=quick_titles)

    identifiers = set()

    def unique_id(value, where):
        require(isinstance(value, str) and RECIPE_NAME.fullmatch(value), where + " 的 id 无效")
        require(value not in identifiers, where + " 的 id 与其它端点或实例重复：" + value)
        identifiers.add(value)

    inputs, outputs = manifest["inputs"], manifest["outputs"]
    require(isinstance(inputs, list) and len(inputs) == 1 and isinstance(outputs, list) and len(outputs) == 1,
            "inputs 与 outputs 各恰好一项")
    object_fields(inputs[0], {"id", "sources"}, {"rawDevelopment", "rawDevelopmentEnabled"}, "inputs[0]")
    unique_id(inputs[0]["id"], "inputs[0]")
    sources = inputs[0]["sources"]
    require(isinstance(sources, list) and all(isinstance(source, str) for source in sources)
            and "system" in sources and len(set(sources)) == len(sources), "inputs[0].sources 须不重复且包含 system")
    if "rawDevelopment" in inputs[0]:
        check_raw_development(inputs[0]["rawDevelopment"], sources)
    if "rawDevelopmentEnabled" in inputs[0]:
        require(inputs[0]["rawDevelopmentEnabled"] is False and "rawDevelopment" in inputs[0],
                "inputs[0].rawDevelopmentEnabled 只可与非空 rawDevelopment 一起写为 false")
    for source in set(sources) - SOURCES:
        warnings.append(f"输入来源 {source} 不认识，App 将忽略")
    object_fields(outputs[0], {"id"}, set(), "outputs[0]")
    unique_id(outputs[0]["id"], "outputs[0]")

    node_dirs = {"/".join(path.split("/")[:3]) for path in files if path.startswith("nodes/")}
    if third_party:
        bundled = sorted(root for root in node_dirs if root.split("/")[1].startswith(OFFICIAL_PREFIX))
        require(not bundled, "随包放了使用 GUGU 官方节点保留 ID 的节点目录，App 将整包拒绝；引用官方节点时只在 "
                "nodes[].node 写 id 与 version（不写 digest），不随包放节点：" + ", ".join(bundled[:5]))
    embedded, reports, node_digests, builtin = {}, [], {}, {}
    instances = manifest["nodes"]
    require(isinstance(instances, list), "nodes 须为数组")
    require(len(instances) <= 256, f"nodes 最多 256 个节点实例，当前有 {len(instances)} 个")
    for index, instance in enumerate(instances):
        where = f"nodes[{index}]"
        object_fields(instance, {"id", "node", "parameters"}, {"enabled", "position"}, where)
        unique_id(instance["id"], where)
        reference = instance["node"]
        object_fields(reference, {"id", "version"}, {"digest"}, where + ".node")
        check_identity("node", reference["id"], reference["version"], where + ".node")
        root = f"nodes/{reference['id']}/{reference['version']}"
        if reference["id"].startswith(OFFICIAL_PREFIX) and root not in node_dirs:
            # 内置官方节点只写 ID 与版本，参数定义由 App 核对。
            require("digest" not in reference, where + ".node 引用官方节点时只写 id 与 version，不写 digest")
            resolved = None
            if catalog is not None:
                resolved = builtin_version(catalog, reference["id"], reference["version"])
                if resolved is None:
                    warnings.append(f"{where} 引用的官方节点 {reference['id']} {reference['version']} 不在内置官方节点清单中；"
                                    "需要内置兼容版本的 GUGU App")
            builtin[root] = {"id": reference["id"], "version": reference["version"], "builtin": resolved}
            require(type(instance.get("enabled", True)) is bool, where + ".enabled 须为布尔值")
            check_instance_position(instance, where)
            require(isinstance(instance["parameters"], dict), where + ".parameters 须为对象")
            continue
        require("digest" in reference, where + ".node 引用随包节点时须写 digest")
        require(isinstance(reference["digest"], str) and SHA256.fullmatch(reference["digest"]),
                where + ".node.digest 须为 64 位小写十六进制 SHA-256")
        require(node_digests.setdefault(root, reference["digest"]) == reference["digest"],
                f"{where} 同时引用了 {reference['id']} {reference['version']} 的两份节点内容")
        require(root in node_dirs, where + " 引用的节点目录不存在：" + root)
        if root not in embedded:
            prefix = root + "/"
            node_files = {path[len(prefix):]: data for path, data in files.items() if path.startswith(prefix)}
            report, definition, parameters = check_node(node_files, root, prefix + MANIFEST, third_party=third_party)
            embedded[root] = (report, definition, parameters)
            reports.append(report)
        report, _definition, parameters = embedded[root]
        require((report["id"], report["version"]) == (reference["id"], reference["version"]),
                where + " 引用的节点 ID 或版本与随包节点清单不符")
        require(third_party or len(report["builds"]) <= 1 and (report["builds"] or report["shaders"]),
                root + " 须带 shaders/ 或导出平台的一个构建")
        require(report["digest"] == reference["digest"], where + " 的 digest 与随包节点的包身份不符")
        require(manifest["abi"] >= report["abi"], f"{where} 引用的节点 abi 为 {report['abi']}，高于配方的 abi")
        require(type(instance.get("enabled", True)) is bool, where + ".enabled 须为布尔值")
        check_instance_position(instance, where)
        values = instance["parameters"]
        instance_keys = {name for name, spec in parameters.items() if indexed_material(spec) is None}
        require(isinstance(values, dict) and values.keys() == instance_keys,
                where + ".parameters 须写出该节点版本的全部实例参数，并省略节点自选的索引材料")

        def material(package, path, place, root=root):
            target = f"{root}/{path}" if package == "node" else path
            require(target in common and (package == "node" or path.startswith("materials/")),
                    place + " 引用的材料不在包内：" + target)

        for key, value in values.items():
            check_parameter_value(parameters[key], value, f"{where}.parameters.{key}", material)
    require(node_dirs == set(embedded), "nodes/ 下有未被引用的节点：" + ", ".join(sorted(node_dirs - set(embedded))))
    targets = {target for report in reports for target in report["builds"]}
    require(len(targets) <= 1, "随包节点须带同一个导出平台的构建：" + ", ".join(sorted(targets)))

    routes = manifest["routes"]
    require(isinstance(routes, list), "routes 须为数组")
    require(1 <= len(routes) <= 8, f"routes 须有 1 到 8 条路线，当前有 {len(routes)} 条")
    route_ids = set()
    instance_ids = {instance["id"] for instance in instances}
    check_quick_setting_targets(quick_settings, instances, embedded)
    for index, route in enumerate(routes):
        where = f"routes[{index}]"
        object_fields(route, {"id", "input", "output", "nodes"}, {"bySource"}, where)
        require(isinstance(route["id"], str) and RECIPE_NAME.fullmatch(route["id"]) and route["id"] not in route_ids,
                where + " 的 id 无效或重复")
        route_ids.add(route["id"])
        require(route["input"] == inputs[0]["id"] and route["output"] == outputs[0]["id"], where + " 的端点不存在")
        require(isinstance(route.get("bySource", {}), dict) and set(route.get("bySource", {})) <= set(sources),
                where + ".bySource 的来源须列在输入端点的 sources 中")
        for sequence in [route["nodes"], *route.get("bySource", {}).values()]:
            require(isinstance(sequence, list) and set(sequence) <= instance_ids and len(set(sequence)) == len(sequence),
                    where + " 的节点序列引用了不存在的实例或重复实例")
            require(len(sequence) + 2 <= MAX_RECIPE_ROUTE_NODES,
                    f"{where} 含输入与输出最多 {MAX_RECIPE_ROUTE_NODES} 个节点")
    uses = manifest["uses"]
    require(isinstance(uses, dict), "uses 须为对象")
    shapes = {"photo": ({"route"}, {"preview", "acquisition"}), "motionPhoto": ({"motion"}, {"photo", "preview"}),
              "video": ({"route"}, {"preview"})}
    for use, (needed, optional) in shapes.items():
        require(use in uses, f"uses 缺少 {use}")
        object_fields(uses[use], needed, optional, f"uses.{use}")
        require(all(isinstance(value, str) and value in route_ids
                    for key, value in uses[use].items() if key != "acquisition"),
                f"uses.{use} 引用了不存在的路线")
    if "acquisition" in uses["photo"]:
        check_photo_acquisition(uses["photo"]["acquisition"])
    for use in set(uses) - set(shapes):
        warnings.append(f"用途 {use} 不认识，App 将忽略")

    # 颜色参考域转换由宿主按各节点 colorDomain 确定性自动桥接（recipes.md#输入与输出），配方校验不再拒绝跨域连接。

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
        require(isinstance(targets, list) and targets, where + " 须为非空数组")
        links, node_ids, values, controls, layout_values = set(), set(), [], [], []
        for target in targets:
            object_fields(target, {"instance"}, {"parameter", "property"}, where)
            instance_id, parameter = target["instance"], target.get("parameter")
            require(isinstance(instance_id, str) and instance_id in by_id, where + " 的实例不存在")
            instance = by_id[instance_id]
            reference = instance["node"]
            node_ids.add(reference["id"])
            if "parameter" in target:
                require("property" not in target and isinstance(parameter, str) and parameter in instance["parameters"],
                        where + " 的参数不存在或同时指定了实例属性")
                root = f"nodes/{reference['id']}/{reference['version']}"
                if root in embedded:
                    spec = embedded[root][2][parameter]
                    control = spec.get("control", {})
                    require(control.get("type") in {"slider", "toggle", "picker", "color", "textField", "file", "layout"},
                            where + " 的参数没有对应的取景组件")
                    controls.append(spec)
                    if control.get("type") == "layout":
                        layout = control["layout"]
                        layout_values.append({layout[key]: instance["parameters"][layout[key]]
                                              for key in ("scale", "angle", "range", "transition") if key in layout})
                values.append(instance["parameters"][parameter])
            else:
                require(target.get("property") == "enabled", where + " 须链接节点参数或 enabled")
                values.append(instance.get("enabled", True))
            require((instance_id, parameter) not in links, where + " 含重复目标")
            links.add((instance_id, parameter))
        require(len(node_ids) == 1, where + " 的目标须引用同一个节点 ID")
        require(len({parameter for _, parameter in links}) == 1 and all(value == values[0] for value in values),
                where + " 的目标须拥有同一种设置和取值")
        require(not controls or all(control == controls[0] for control in controls),
                where + " 的目标须使用相同控件")
        require(not layout_values or all(value == layout_values[0] for value in layout_values),
                where + " 的目标须使用相同的布局关联参数值")
        key = frozenset(links)
        require(key not in used, where + " 已用于另一个快捷设置")
        used.add(key)


# ---------------------------------------------------------------- 原始素材


def check_original(files):
    warnings = []
    manifest_raw = files[MANIFEST]
    manifest = read_json(manifest_raw, MANIFEST)
    object_fields(manifest, {"type", "abi", "id", "version", "assets", "license", "files"},
                  {"title", "author", "cover"}, MANIFEST)
    require(manifest["type"] == TYPES["original"], "type 须为 ai.oude.original")
    check_abi(manifest, MANIFEST)
    check_identity("original", manifest["id"], manifest["version"], MANIFEST)
    if "author" in manifest:
        check_author(manifest["author"], MANIFEST)
    require("title" not in manifest or isinstance(manifest["title"], str) and manifest["title"].strip(), "title 为空")
    common = {path: data for path, data in files.items() if path != MANIFEST}
    check_file_table(manifest["files"], common, MANIFEST)
    require(all(path == COVER or path.startswith(("originals/", "licenses/")) for path in common),
            "有素材目录以外的文件")
    if "cover" in manifest or COVER in common:
        require(manifest.get("cover") == COVER, "封面存在时 cover 须为 media/cover.jpg")
        check_cover(common, "素材", (1280, 960), warnings)
    require(isinstance(manifest["license"], str) and manifest["license"].startswith("licenses/")
            and manifest["license"] in common, "license 须为包内 licenses/ 下的文件")
    assets = manifest["assets"]
    require(isinstance(assets, list) and 1 <= len(assets) <= 32, "assets 须为 1…32 项")
    groups, listed = {}, set()
    for index, asset in enumerate(assets):
        where = f"assets[{index}]"
        object_fields(asset, {"file", "kind", "source"}, {"inputSource", "group", "width", "height", "orientation",
                                                          "duration"}, where)
        path = asset["file"]
        require(isinstance(path, str) and path.startswith("originals/") and path in common and path not in listed,
                where + " 的原件不在 originals/ 下或重复引用")
        listed.add(path)
        require(asset["kind"] in ASSET_KINDS, where + " 的 kind 无效")
        require(isinstance(asset["source"], str) and asset["source"].strip(), where + " 的 source 为空")
        require("inputSource" not in asset or isinstance(asset["inputSource"], str), where + ".inputSource 须为字符串")
        if "inputSource" in asset and asset["inputSource"] not in SOURCES:
            warnings.append(f"{where} 的 inputSource 不认识，App 将按原件判定")
        for field in ("width", "height"):
            require(field not in asset or is_int(asset[field]) and asset[field] > 0, f"{where}.{field} 须为正整数")
        if "orientation" in asset:
            allowed = range(1, 9) if asset["kind"] != "video" else (0, 90, 180, 270)
            require(is_int(asset["orientation"]) and asset["orientation"] in allowed, where + ".orientation 无效")
        if "duration" in asset:
            require(asset["kind"] in ("video", "embeddedMotionPhoto"),
                    where + ".duration 仅适用于 video 或 embeddedMotionPhoto，photo 须省略此字段")
            require(is_number(asset["duration"]) and asset["duration"] > 0, where + ".duration 须为以秒计的有限正数")
        if "group" in asset:
            require(asset["kind"] != "embeddedMotionPhoto", where + " 单文件动态照片不写 group")
            group = asset["group"]
            object_fields(group, {"id", "role"}, set(), where + ".group")
            require(isinstance(group["id"], str) and re.fullmatch(r"[a-z0-9-]+", group["id"])
                    and group["role"] in ("still", "motion"), where + ".group 无效")
            require((group["role"], asset["kind"]) in (("still", "photo"), ("motion", "video")),
                    where + " 的 still 须为 photo、motion 须为 video")
            groups.setdefault(group["id"], []).append(group["role"])
    for group, roles in groups.items():
        require(sorted(roles) == ["motion", "still"], f"成组 {group} 须恰好一项 still 与一项 motion")
    unused = {path for path in common if path.startswith("originals/")} - listed
    require(not unused, "originals/ 下有未被 assets 引用的文件：" + ", ".join(sorted(unused)[:5]))
    return {"kind": "original", "id": manifest["id"], "version": manifest["version"], "digest": sha(manifest_raw),
            "warnings": warnings}


# ---------------------------------------------------------------- 入口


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
                issues.append(f"{name}: 二进制 EXIF/TIFF 包含敏感标签 {sensitive[tag]} (0x{tag:04X})")
            if follow_subifd and tag == 0x8769:
                scan_ifd(val_off, {
                    0xA430: "CameraOwnerName",
                    0xA431: "BodySerialNumber",
                    0xA435: "LensSerialNumber",
                }, False, visited)

    scan_ifd(ifd0_off, {0x8825: "GPSInfo", 0xC62F: "DNG CameraSerialNumber", 0x013B: "Artist"}, True, set())
    return issues


def scan_original_privacy(name, data):
    """对 .g4o 原件执行静态基础隐私扫描（二进制 EXIF/TIFF IFD、XMP 与视频定位原子）。"""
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
                issues.append(f"{name}: 发现敏感元数据标记 {label}")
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
            (b"\xa9xyz", "QuickTime ©xyz 位置原子"),
            (b"com.apple.quicktime.location.ISO6709", "QuickTime ISO 6709 定位"),
            (b"com.apple.quicktime.location.name", "QuickTime 位置名称"),
            (b"com.apple.quicktime.location.body", "QuickTime 位置描述"),
        ):
            if marker in data:
                issues.append(f"{name}: 发现视频定位元数据 {label}")
    return list(dict.fromkeys(issues))


def check_package(path, *, official=False, official_nodes=None, release=False):
    try:
        return inspect_package(path, official=official, official_nodes=official_nodes, release=release)
    except (TypeError, AttributeError, KeyError, IndexError, ValueError, zlib.error, BadZipFile, RecursionError) as error:
        if isinstance(error, Invalid):
            raise
        # 字段类型或结构不符时，按规范同样是整包拒绝。
        raise Invalid(f"清单字段类型或包结构无效（{type(error).__name__}: {error}）") from None


def inspect_package(path, *, official=False, official_nodes=None, release=False):
    """official 用于 GUGU 内置官方内容的制作流程：额外核对官方双语文案，节点不按保留前缀拒绝。"""
    path = Path(path)
    require(not path.is_symlink() and path.is_file(), "需要一个普通 G4 文件")
    kind = KINDS.get(path.suffix.lower())
    require(kind is not None, "后缀须为 .g4n、.g4r 或 .g4o")
    require(path.stat().st_size <= LIMITS[kind] + (64 << 20), "文件过大")
    data = path.read_bytes()
    files = read_entries(data, kind)
    require(MANIFEST in files, "根目录缺少 manifest.json")
    catalog = official_node_catalog(official_nodes) if kind == "recipe" else None
    notes = []
    not_checked = ["程序编译与执行（含 WGSL 源码与绑定声明、WASM 函数签名与指令）", "影像与媒体解码", "PNG LUT 与字体内容"]
    if kind == "node":
        report, _, _ = check_node(files, official=official, third_party=not official)
    elif kind == "recipe":
        report = check_recipe(files, official=official, catalog=catalog)
        if report["officialNodes"]:
            not_checked.append("引用内置官方节点的实例参数和快捷控件（节点定义随 App 内置）")
            if catalog is None:
                not_checked.append("所引用官方节点版本是否内置（由 App 导入时核对，没有时提示更新 App）")
    else:
        report = check_original(files)
    report["warnings"] = notes + report["warnings"]
    if release:
        require(not report["warnings"], "发版门禁要求 0 warning：" + "；".join(report["warnings"]))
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
            require(not privacy_issues, "原件隐私扫描未通过：" + "；".join(privacy_issues))
        report["releaseGate"] = "passed"
    report.update({"bytes": len(data), "sha256": sha(data), "files": len(files),
                   "scope": "g4-structure-manifest-and-file-identity",
                   "notChecked": not_checked + ["画质、性能与四种用途的实际交付"]})
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("package", help="要检查的 .g4n、.g4r 或 .g4o 文件")
    parser.add_argument("--release", action="store_true",
                        help="发版门禁：要求 0 warning，封面为无内嵌缩略图、无尾载的单幅 JPEG，拒绝 APP11（含 C2PA）、EXIF/XMP、非空 IPTC/COM；扫描 .g4o 原件的定位与序列号")
    parser.add_argument("--official", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--official-nodes", type=Path, metavar="JSON", help=argparse.SUPPRESS)
    options = parser.parse_args()
    try:
        report = check_package(options.package, official=options.official,
                               official_nodes=options.official_nodes, release=options.release)
    except Invalid as error:
        print("未通过：" + str(error), file=sys.stderr)
        sys.exit(1)
    except OSError as error:
        print("无法读取：" + str(error), file=sys.stderr)
        sys.exit(2)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
