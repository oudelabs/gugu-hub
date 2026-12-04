#!/usr/bin/env python3
# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Required Notice: Copyright (c) 2026 杭州偶得网络科技有限公司
"""封装并检查 G4 资源目录，可为新节点或配方草稿生成摘要，或把节点一键包成可拍配方（.g4r）。

用同目录的 g4_check.py 核对成品。第三方节点须为每个 GPU 程序带 shaders/<程序名>.wgsl，由 App 在导入时编译；
配方引用 GUGU 内置官方节点时只写节点引用，不随包放节点目录（引用只写 id 与 version，--prepare 去掉其中的 digest）。
"""
import argparse
import base64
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
import g4_check  # noqa: E402  同目录的检查器，是 G4 规则的唯一实现


COMPRESS = {".json", ".txt", ".wgsl", ".wasm", ".cube", ".f32"}
NODE_TO_RECIPE_CATEGORY = {
    "portrait": "beauty",
    "adjust": "color",
    "film": "vintage",
    "optics": "optics",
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
    """生成零外部依赖、无 EXIF/XMP/COM 的标准基线 JPEG 过渡封面（深色渐变，供首轮上机试拍）。"""
    if width <= 0 or height <= 0 or width % 8 != 0 or height % 8 != 0:
        raise ValueError("过渡封面尺寸须为 8 的正整数倍")
    out = bytearray()
    out += b"\xff\xd8"  # SOI
    # APP0 JFIF 1.01
    out += b"\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    # DQT table 0: 量化步长全为 8，常值 8×8 块的量化 DC 直接等于 (level - 128)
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
        # 柔和深灰蓝渐变，避免纯黑块与误认空图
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
        g4_check.require(stat.S_ISREG(status.st_mode), "资源目录中只允许普通文件：" + name)
        g4_check.require(not any(part.startswith(".") for part in path.relative_to(root).parts),
                         "资源目录中不得包含隐藏文件或系统元数据（请先删除，例如 .DS_Store）：" + name)
        g4_check.check_path(name, g4_check.PATH_LIMITS[kind])
        total += status.st_size
        g4_check.require(total <= g4_check.LIMITS[kind], "资源目录超出该类包的大小上限")
        entries.append((name, path, status.st_size))
        g4_check.require(len(entries) <= g4_check.MAX_ENTRIES, "资源目录超出文件数上限")
    return sorted(entries)


def prepare_manifest(manifest, entries, kind, catalog):
    g4_check.require(kind in ("node", "recipe"), "--prepare 仅适用于新节点或配方草稿")
    files = {}
    for name, path, size in entries:
        # 平台构建不进清单文件表；App 不加载第三方包里的 builds/，检查器会给出提示。
        if name == g4_check.MANIFEST or re.fullmatch(r"(?:nodes/[^/]+/[^/]+/)?builds/.*", name):
            continue
        with path.open("rb") as source:
            files[name] = {"bytes": size, "sha256": hashlib.file_digest(source, "sha256").hexdigest()}
    changed = manifest.get("files") != files
    manifest["files"] = files
    if kind == "node":
        programs = manifest.get("programs")
        g4_check.require(isinstance(programs, dict), "programs 须为对象")
        for name, program in programs.items():
            if isinstance(program, dict) and program.get("type") == "wgsl":
                shader = f"shaders/{name}.wgsl"
                g4_check.require(shader in files, "缺少完整 WGSL 文件：" + shader)
                changed |= program.get("source") != files[shader]
                program["source"] = files[shader]
    else:
        instances = manifest.get("nodes")
        g4_check.require(isinstance(instances, list), "nodes 须为数组")
        for instance in instances:
            reference = instance.get("node") if isinstance(instance, dict) else None
            g4_check.require(isinstance(reference, dict), "配方实例的 node 须为节点引用")
            path = f"nodes/{reference.get('id')}/{reference.get('version')}/{g4_check.MANIFEST}"
            if str(reference.get("id")).startswith(g4_check.OFFICIAL_PREFIX) and path not in files:
                # 内置官方节点不随包，引用只写 ID 与版本。
                if "digest" in reference:
                    del reference["digest"]
                    changed = True
                continue
            g4_check.require(path in files, "缺少随包节点清单：" + path)
            if reference.get("digest") != files[path]["sha256"]:
                reference["digest"] = files[path]["sha256"]
                changed = True
    if changed:
        return json.dumps(manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return None  # 清单已齐全，保留原始字节及其包身份。


def pack(root, output, *, prepare=False, official_nodes=None, entries=None):
    root = root.resolve(strict=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    output = output.parent.resolve(strict=True) / output.name
    kind = g4_check.KINDS.get(output.suffix.lower())
    g4_check.require(kind, "输出文件后缀须为 .g4n、.g4r 或 .g4o")
    g4_check.require(root.is_dir() and (root / g4_check.MANIFEST).is_file(),
                     "输入应是以 manifest.json 为根清单的资源目录")
    if entries is None:
        entries = source_entries(root, output, kind)
    manifest = g4_check.read_json((root / g4_check.MANIFEST).read_bytes(), g4_check.MANIFEST)
    g4_check.require(isinstance(manifest, dict), "manifest.json 须为对象")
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
        os.replace(temporary, output)
    return report


PHOTO_LIMIT = 64 << 20


def _photo_dimensions(width, height):
    g4_check.require(1 <= width <= 8192 and 1 <= height <= 8192 and width * height <= 50_000_000,
                     "叠加图尺寸超过手机选图上限或无效")


def _canvas_photo(data, mime):
    """只保留静态、已摆正的 sRGB 画布图像数据，不复制输入容器的描述、位置或缩略图。"""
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
        g4_check.require(data.startswith(signature) and data[8:16] == b"\0\0\0\rIHDR", "叠加图 PNG 文件头无效")
        pixels = bytearray(signature)
        pos = len(signature)
        has_image = False
        while pos + 12 <= len(data):
            length = int.from_bytes(data[pos:pos + 4], "big")
            kind = data[pos + 4:pos + 8]
            end = pos + length + 12
            g4_check.require(end <= len(data) and zlib.crc32(memoryview(data)[pos + 4:end - 4])
                             == int.from_bytes(data[end - 4:end], "big"), "叠加图 PNG 数据损坏")
            if kind == b"IHDR":
                g4_check.require(pos == len(signature) and length == 13, "叠加图 PNG 尺寸头无效")
                _photo_dimensions(*struct.unpack_from(">II", data, pos + 8))
            g4_check.require(kind != b"acTL", "叠加图须为静态 PNG")
            if kind in {b"IHDR", b"PLTE", b"tRNS", b"IDAT", b"IEND"}:
                if kind in {b"PLTE", b"tRNS"}:
                    g4_check.require(length <= (768 if kind == b"PLTE" else 256), "叠加图 PNG 调色板无效")
                pixels.extend(memoryview(data)[pos:end])
            else:
                g4_check.require(kind.isalpha() and kind[:1].islower(), "叠加图 PNG 含未知关键数据块")
            has_image |= kind == b"IDAT" and length > 0
            if kind == b"IEND":
                g4_check.require(length == 0 and end == len(data) and has_image, "叠加图 PNG 结尾无效")
                return pixels
            pos = end
        raise g4_check.Invalid("叠加图 PNG 缺少结尾")

    g4_check.require(data[:4] == b"RIFF" and data[8:12] == b"WEBP"
                     and int.from_bytes(data[4:8], "little") == len(data) - 8, "叠加图 WebP 文件头无效")
    chunks = bytearray(b"WEBP")
    pos = 12
    has_image = False
    while pos + 8 <= len(data):
        kind = data[pos:pos + 4]
        length = int.from_bytes(data[pos + 4:pos + 8], "little")
        end = pos + 8 + length
        g4_check.require(end + length % 2 <= len(data), "叠加图 WebP 数据截断")
        body = memoryview(data)[pos + 8:end]
        if kind == b"VP8X":
            g4_check.require(pos == 12 and length == 10 and not body[0] & 2, "叠加图须为静态 WebP")
            _photo_dimensions(1 + int.from_bytes(body[4:7], "little"), 1 + int.from_bytes(body[7:10], "little"))
            body = bytes([body[0] & 0x10, 0, 0, 0]) + bytes(body[4:10])
        elif kind in {b"VP8 ", b"VP8L"}:
            g4_check.require(not has_image, "叠加图 WebP 含多幅图像")
            if kind == b"VP8 ":
                g4_check.require(length >= 10 and body[3:6] == b"\x9d\x01\x2a", "叠加图 VP8 帧无效")
                w, h = struct.unpack_from("<HH", body, 6)
                _photo_dimensions(w & 0x3fff, h & 0x3fff)
            else:
                g4_check.require(length >= 5 and body[0] == 0x2f, "叠加图 VP8L 帧无效")
                sizes = int.from_bytes(body[1:5], "little")
                _photo_dimensions(1 + (sizes & 0x3fff), 1 + ((sizes >> 14) & 0x3fff))
            has_image = True
        elif kind in {b"ANIM", b"ANMF"}:
            raise g4_check.Invalid("叠加图须为静态 WebP")
        if kind in {b"VP8X", b"VP8 ", b"VP8L", b"ALPH"}:
            chunks.extend(data[pos:pos + 8])
            chunks.extend(body)
            if length % 2:
                chunks.append(0)
        pos = end + length % 2
    g4_check.require(pos == len(data) and has_image, "叠加图 WebP 缺少完整图像")
    return b"RIFF" + struct.pack("<I", len(chunks)) + chunks


def _stage_photo(value, spec, stage):
    header, separator, encoded = value.partition(",")
    extensions = {"data:image/png;base64": (".png",), "data:image/jpeg;base64": (".jpg", ".jpeg"),
                  "data:image/webp;base64": (".webp",)}
    suffix = next((ext for ext in extensions.get(header, ()) if ext in spec["accept"]), None)
    g4_check.require(separator and suffix, f"参数 {spec['id']} 的叠加图编码不在节点允许的格式内")
    g4_check.require(0 < len(encoded) <= 4 * ((PHOTO_LIMIT + 2) // 3), "单张叠加图不能超过 64 MiB")
    try:
        data = base64.b64decode(encoded, validate=True)
    except ValueError:
        raise g4_check.Invalid("叠加图的 Base64 数据无效") from None
    g4_check.require(len(data) <= PHOTO_LIMIT, "单张叠加图不能超过 64 MiB")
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
            if default == "unselected":
                params[pid] = "unselected"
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
        g4_check.require(isinstance(overrides, dict), "--params 文件须为 JSON 对象")
        photo_specs = {spec["id"]: spec for spec in node_manifest.get("parameters", [])
                       if spec["type"] == "material" and spec["kind"] == "image" and "control" in spec}
        table = overrides["parameters"] if (
            set(overrides.keys()) <= {"parameters", "nodeId", "version"}
            and isinstance(overrides.get("parameters"), dict)
        ) else overrides
        g4_check.require(len(photo_specs.keys() & table.keys()) <= 64, "--params 照片参数不能超过宿主的 64 项上限")
        for key, value in table.items():
            g4_check.require(key in params, f"--params 包含未知或不可覆盖的节点参数：{key}")
            if key in photo_specs and isinstance(value, str) and value.startswith("data:"):
                value = _stage_photo(value, photo_specs[key], stage)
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
    official_nodes=None,
):
    """将单个第三方 .g4n（或节点草稿目录）一键封装为可直接扫码试拍的单节点 .g4r 配方。"""
    source = source.resolve(strict=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    output = output.parent.resolve(strict=True) / output.name
    g4_check.require(output.suffix.lower() == ".g4r", "--wrap-recipe 的输出文件后缀须为 .g4r")
    if category is not None:
        g4_check.require(category in g4_check.RECIPE_CATEGORIES,
                         f"--category 须为以下之一：{', '.join(sorted(g4_check.RECIPE_CATEGORIES))}")
    if recipe_id is None:
        recipe_id = str(uuid.uuid4())
    else:
        g4_check.require(bool(g4_check.RESOURCE_ID.fullmatch(recipe_id)), "--id 须为小写 UUIDv4")
    g4_check.require(isinstance(recipe_version, int) and recipe_version >= 1, "--version 须为正整数")
    overrides = None
    if params_file is not None:
        with params_file.open("rb") as stream:
            # 配方总量 256 MiB，加上 Base64 开销与参数本身。
            limit = 4 * ((g4_check.LIMITS["recipe"] + 2) // 3) + (1 << 20)
            g4_check.require(os.fstat(stream.fileno()).st_size <= limit, "--params 文件超过配方容量上限")
            raw_params = stream.read(limit + 1)
            g4_check.require(len(raw_params) <= limit, "--params 文件超过配方容量上限")
            overrides = g4_check.read_json(raw_params, str(params_file))
            del raw_params
    cover_bytes = None
    if cover is not None:
        cover_bytes = cover.resolve(strict=True).read_bytes()

    # 先枚举草稿中的普通文件，排除上次生成的目标配方。临时文件不参与枚举。
    node_entries = source_entries(source, output, "node") if source.is_dir() else None
    with TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        used_node_placeholder_cover = False
        if node_entries is not None:
            node_pkg = tmp_dir / "node.g4n"
            if not (source / g4_check.COVER).is_file():
                cover_notice_path = "licenses/cover.txt"
                cover_notice = next((path for name, path, _ in node_entries if name == cover_notice_path), None)
                original_notice = cover_notice.read_bytes() if cover_notice is not None else b""
                cover_files = {
                    g4_check.COVER: make_placeholder_jpeg(640, 480),
                    cover_notice_path: original_notice + (b"\n\n" if original_notice else b"") + (
                        b"Auto-generated 640x480 placeholder cover for local preview/testing.\n"
                        b"Replace media/cover.jpg with a real EXIF-free rendered result before public release.\n"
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
                             "--wrap-recipe 的输入须为 .g4n 包或节点草稿目录")
            g4_check.check_package(source, official_nodes=official_nodes)
            node_pkg = source

        stage = tmp_dir / "recipe"
        stage.mkdir()
        with ZipFile(node_pkg) as archive:
            manifest_raw = archive.read(g4_check.MANIFEST)
            node_digest = hashlib.sha256(manifest_raw).hexdigest()
            node_manifest = g4_check.read_json(manifest_raw, g4_check.MANIFEST)
            node_id = node_manifest["id"]
            node_version = node_manifest["version"]
            g4_check.require(not node_id.startswith(g4_check.OFFICIAL_PREFIX),
                             "官方保留 ID 节点不能随包放入 .g4r")
            node_target = (stage / "nodes" / node_id / node_version).resolve()
            node_target.mkdir(parents=True, exist_ok=True)
            for name in archive.namelist():
                if name.endswith("/") or name.startswith("builds/"):
                    continue
                rel = Path(name)
                g4_check.require(not rel.is_absolute() and ".." not in rel.parts, f"节点包内路径非法：{name}")
                dest = (node_target / rel).resolve()
                g4_check.require(dest.is_relative_to(node_target), f"节点包内路径越界：{name}")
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
        recipe_terms = "The recipe creator has not specified a license for their contributions.\n"
        if license_file is not None:
            try:
                recipe_terms = license_file.read_text(encoding="utf-8")
            except UnicodeDecodeError as error:
                raise g4_check.Invalid("--license 文件须为 UTF-8 文本") from error
            g4_check.require(recipe_terms.strip(), "--license 文件为空")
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
            f"Author-supplied 1280x960 cover image for recipe {recipe_id} (node {node_id} {node_version}).\n"
        )
        (lic_dir / "cover.txt").write_text(cover_note, encoding="utf-8")

        instance_params = _node_instance_params(node_manifest, overrides, stage=stage)
        recipe_category = category or NODE_TO_RECIPE_CATEGORY.get(node_manifest.get("category"), "art")
        recipe_manifest = {
            "type": "ai.oude.recipe",
            "abi": node_manifest.get("abi", 1),
            "id": recipe_id,
            "version": recipe_version,
            "category": recipe_category,
            "defaultLanguage": default_lang,
            "title": "recipe.title",
            "description": "recipe.description",
            "localizations": loc_map,
            "seed": int(node_digest[:8], 16),
            "inputs": [{"id": "camera", "sources": ["system"]}],
            "outputs": [{"id": "main"}],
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
                    "input": "camera",
                    "output": "main",
                    "nodes": ["effect"],
                }
            ],
            "uses": {
                "photo": {"route": "main"},
                "motionPhoto": {"motion": "main"},
                "video": {"route": "main"},
            },
            "cover": "media/cover.jpg",
            "license": "licenses/license.txt",
        }
        if author is not None:
            recipe_manifest["author"] = {"name": author}
        (stage / g4_check.MANIFEST).write_text(
            json.dumps(recipe_manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        report = pack(stage, output, prepare=True, official_nodes=official_nodes)
        if used_placeholder_cover or used_node_placeholder_cover:
            report["placeholderCover"] = True
        return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare", action="store_true", help="从草稿文件生成根清单摘要，仅写入输出包")
    parser.add_argument("--wrap-recipe", action="store_true",
                        help="将单个 .g4n（或节点草稿目录）一键封装为可直接扫码试拍的 .g4r 配方")
    parser.add_argument("--cover", type=Path, help="仅 --wrap-recipe：指定 1280×960 无 EXIF 配方封面 JPEG（省略时自动生成过渡封面）")
    parser.add_argument("--params", type=Path, help="仅 --wrap-recipe：从 JSON 文件覆盖节点默认参数（支持 preview_g4.py 导出的参数 JSON）")
    parser.add_argument("--category", help="仅 --wrap-recipe：覆盖配方分类（beauty/color/vintage/optics/art/decor）")
    parser.add_argument("--id", dest="recipe_id", help="仅 --wrap-recipe：指定配方 UUIDv4（默认自动生成）")
    parser.add_argument("--version", dest="recipe_version", type=int, help="仅 --wrap-recipe：配方修订号（默认 1）")
    parser.add_argument("--title", help="仅 --wrap-recipe：覆盖全部语言的配方显示名称（默认沿用节点各语言名称）")
    parser.add_argument("--author", metavar="NAME", help="仅 --wrap-recipe：配方作者名（省略时配方不署名）")
    parser.add_argument("--license", dest="license_file", type=Path, metavar="FILE",
                        help="仅 --wrap-recipe：配方作者为自己贡献的内容指定的许可全文（UTF-8）")
    parser.add_argument("directory", type=Path, help="资源目录；使用 --wrap-recipe 时可传 .g4n 包或节点草稿目录")
    parser.add_argument("output", type=Path, help="输出 .g4n、.g4r 或 .g4o；校验通过才替换同名文件")
    parser.add_argument("--official-nodes", type=Path, metavar="JSON", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.wrap_recipe and args.prepare:
        parser.error("--wrap-recipe 与 --prepare 不能同时使用（--wrap-recipe 会自动补全摘要）。")
    if not args.wrap_recipe and any(
        value is not None for value in (args.cover, args.params, args.category, args.recipe_id, args.recipe_version, args.title,
                                        args.author, args.license_file)
    ):
        parser.error("--cover/--params/--category/--id/--version/--title/--author/--license 仅可与 --wrap-recipe 一起使用。")
    try:
        if args.wrap_recipe:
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
                official_nodes=args.official_nodes,
            )
        else:
            report = pack(args.directory, args.output, prepare=args.prepare, official_nodes=args.official_nodes)
    except (OSError, g4_check.Invalid) as error:
        parser.exit(1, f"制包失败：{error}\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
