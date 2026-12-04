#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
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
"""在电脑浏览器中用 WebGPU + WASM 快速预览与调试 G4 节点（.g4n 或节点草稿目录）。

只依赖 Python 3.11+ 标准库与支持 WebGPU 的现代浏览器（Chrome / Edge / Safari 26+），
不访问外网，仅在 127.0.0.1 启动本机临时服务。适用于编写 WGSL/WASM 节点时的实时排错、
调参、复制当前参数 JSON，以及导出无 EXIF 的 640×480 节点封面 / 1280×960 配方封面；不含官方内置节点、真实 RAW 显影与宿主 AI
模型输入，最终画质、取景帧率与四种用途交付仍须以手机导入实拍为准。

示例（从 Skill 根目录运行）：
  python3 scripts/preview_g4.py path/to/my-node.g4n
  python3 scripts/preview_g4.py path/to/node-draft-dir --image test.jpg --port 0
"""
from __future__ import annotations

import argparse
import hashlib
import http.server
import json
import mimetypes
import mmap
import os
from pathlib import Path
import struct
import sys
from urllib.parse import parse_qs, unquote, urlparse
import webbrowser
import zipfile
import zlib

HERE = Path(__file__).resolve().parent
NODE_BYTES = 256 << 20
MAX_NODE_ENTRIES = 10_000
PREVIEW_MAX_PIXELS = 50_000_000
ZIP_END = struct.Struct("<4s4H2IH")
ZIP64_END = struct.Struct("<4sQ2H2I4Q")
ZIP64_LOCATOR = struct.Struct("<4sIQI")


def validate_zip_directory(archive: mmap.mmap) -> None:
    """在 ZipFile 为目录条目分配对象前核对 G4 节点的 ZIP 中央目录。"""
    end = len(archive) - ZIP_END.size
    if end < 0:
        raise ValueError("缺少 ZIP 中央目录尾记录")
    magic, *values, comment = ZIP_END.unpack_from(archive, end)
    if magic != b"PK\x05\x06" or comment:
        raise ValueError("G4 须为无归档注释的 ZIP")
    locator = end - ZIP64_LOCATOR.size
    if locator >= 0 and archive[locator:locator + 4] == b"PK\x06\x07":
        _, disk, end, disks = ZIP64_LOCATOR.unpack_from(archive, locator)
        if disk != 0 or disks != 1 or end + ZIP64_END.size > locator:
            raise ValueError("ZIP64 定位记录无效")
        magic, size, _, _, *resolved = ZIP64_END.unpack_from(archive, end)
        if magic != b"PK\x06\x06" or end + 12 + size != locator:
            raise ValueError("ZIP64 中央目录尾记录无效")
        sentinels = (0xffff,) * 4 + (0xffffffff,) * 2
        if any(value not in (sentinel, actual) for value, sentinel, actual in zip(values, sentinels, resolved)):
            raise ValueError("ZIP64 与普通 ZIP 尾记录不一致")
        values = resolved
    disk, directory_disk, disk_entries, count, directory_bytes, offset = values
    if disk != 0 or directory_disk != 0 or disk_entries != count:
        raise ValueError("G4 不支持多卷 ZIP")
    if offset + directory_bytes != end:
        raise ValueError("ZIP 中央目录的位置或大小不符")
    if not 0 < count <= MAX_NODE_ENTRIES:
        raise ValueError("节点包文件数超出上限")
    for _ in range(count):
        if offset + 46 > end or archive[offset:offset + 4] != b"PK\x01\x02":
            raise ValueError("节点包中央目录无效")
        offset += 46 + sum(struct.unpack_from("<HHH", archive, offset + 28))
    if offset != end:
        raise ValueError("节点包中央目录大小与记录不符")


def read_preview_file(path: Path) -> bytes:
    with path.open("rb") as file:
        size = os.fstat(file.fileno()).st_size
        if size > NODE_BYTES:
            raise ValueError("单个预览文件超过 256 MiB")
        data = file.read(size + 1)
        if len(data) != size:
            raise ValueError("读取期间文件大小发生变化，请重试")
        return data


def find_abi_wgsl(explicit: Path | None) -> Path:
    if explicit is not None:
        if not explicit.is_file():
            raise SystemExit(f"找不到指定的 ABI 文件：{explicit}")
        return explicit.resolve()
    candidates = []
    parents = HERE.parents
    if len(parents) >= 1:
        candidates.append(parents[0] / "references/g4-abi-1.wgsl")
        candidates.append(parents[0] / "schemas/g4-abi-1.wgsl")
    if len(parents) >= 2:
        candidates.append(parents[1] / "docs/g4-abi-1.wgsl")
    if len(parents) >= 3:
        candidates.append(parents[2] / "docs/g4-abi-1.wgsl")
    for cand in candidates:
        if cand.is_file():
            return cand.resolve()
    raise SystemExit("找不到 g4-abi-1.wgsl，请通过 --abi 显式指定路径。")


def decode_png_raw(data: bytes, *, forbid_transparency_chunk: bool = False) -> dict:
    """用 Python 标准库无损解码静态 PNG（8/16 位 RGB/RGBA/灰度），供 numericImage 与 PNG 3D LUT 使用。"""
    if len(data) < 33 or len(data) > NODE_BYTES or data[:16] != b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR":
        raise ValueError("不是有效的 PNG 文件")
    pos = 8
    width = height = bit_depth = color_type = interlace = None
    compressed = bytearray()
    ended = False
    while pos + 8 <= len(data):
        length = struct.unpack_from(">I", data, pos)[0]
        if pos + 12 + length > len(data):
            raise ValueError("PNG 数据块长度越界或文件截断")
        ctype = data[pos + 4:pos + 8]
        body = memoryview(data)[pos + 8:pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            if width is not None or length != 13:
                raise ValueError("PNG IHDR 长度无效")
            width, height, bit_depth, color_type, comp, filt, interlace = struct.unpack(">IIBBBBB", body)
            if not 1 <= width <= 16384 or not 1 <= height <= 16384:
                raise ValueError("PNG 每边尺寸须为 1…16384")
            if comp != 0 or filt != 0 or interlace != 0:
                raise ValueError("不支持隔行扫描或非常规压缩 PNG")
            max_pixels = 65 ** 3 if forbid_transparency_chunk else PREVIEW_MAX_PIXELS
            if width * height > max_pixels:
                raise ValueError(f"PNG 尺寸超过当前预览的 {max_pixels} 像素上限")
        elif ctype == b"acTL":
            raise ValueError("不支持 APNG 动画文件")
        elif ctype == b"tRNS" and forbid_transparency_chunk:
            raise ValueError("PNG 3D LUT 不允许包含 tRNS 透明键")
        elif ctype == b"IDAT":
            compressed.extend(body)
        elif ctype == b"IEND":
            ended = length == 0 and pos == len(data)
            break
    if not ended or not compressed or color_type not in (0, 2, 4, 6) or bit_depth not in (8, 16):
        raise ValueError(f"不支持的 PNG 格式（bit_depth={bit_depth}, color_type={color_type}）")
    channels = {0: 1, 2: 3, 4: 2, 6: 4}[color_type]
    bpp = channels * (bit_depth // 8)
    stride = width * bpp
    expected = height * (1 + stride)
    decoder = zlib.decompressobj()
    raw = decoder.decompress(compressed, expected + 1)
    if len(raw) != expected or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
        raise ValueError("PNG 解压数据与声明尺寸不符")
    del compressed
    out = bytearray(height * stride)
    prev = bytearray(stride)

    def paeth(a: int, b: int, c: int) -> int:
        p = a + b - c
        pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
        if pa <= pb and pa <= pc:
            return a
        return b if pb <= pc else c

    src_pos = 0
    for y in range(height):
        ftype = raw[src_pos]
        src_pos += 1
        row = bytearray(raw[src_pos:src_pos + stride])
        src_pos += stride
        if ftype == 1:
            for i in range(bpp, stride):
                row[i] = (row[i] + row[i - bpp]) & 0xFF
        elif ftype == 2:
            for i in range(stride):
                row[i] = (row[i] + prev[i]) & 0xFF
        elif ftype == 3:
            for i in range(stride):
                a = row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + ((a + prev[i]) >> 1)) & 0xFF
        elif ftype == 4:
            for i in range(stride):
                a = row[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + paeth(a, b, c)) & 0xFF
        elif ftype != 0:
            raise ValueError(f"未知 PNG 滤波类型：{ftype}")
        out[y * stride:(y + 1) * stride] = row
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
    """将 PNG 3D LUT 按 G4 规范解码为 N^3 * RGBA f32（小端，r 变化最快）。"""
    img = decode_png_raw(data, forbid_transparency_chunk=True)
    w, h, bd, ct, ch = img["width"], img["height"], img["bitDepth"], img["colorType"], img["channels"]
    if ct not in (2, 6):
        raise ValueError("PNG 3D LUT 须为 RGB 或 RGBA")
    if layout == "horizontalStrip":
        n = h
        if w != n * n or not (2 <= n <= 65):
            raise ValueError(f"horizontalStrip 尺寸无效：{w}×{h}")
    elif layout == "verticalStrip":
        n = w
        if h != n * n or not (2 <= n <= 65):
            raise ValueError(f"verticalStrip 尺寸无效：{w}×{h}")
    elif layout in ("hald", "squareTiles"):
        level = round(w ** (1 / 3))
        if w != h or level ** 3 != w or not (2 <= level <= 8):
            raise ValueError(f"{layout} 尺寸无效：{w}×{h}")
        n = level * level
    else:
        raise ValueError(f"未知 PNG LUT 排布：{layout}")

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
                    raise ValueError("PNG 3D LUT 包含透明或半透明像素（RGBA Alpha 必须为满值）")
                struct.pack_into("<ffff", floats, out_off, vals[0] * scale, vals[1] * scale, vals[2] * scale, 1.0)
                out_off += 16
    return n, bytes(floats)


def decode_numeric_png_f32(data: bytes) -> tuple[int, int, bytearray]:
    """将 numericImage PNG 解码为 RGBA f32（小端，无颜色管理）。"""
    img = decode_png_raw(data)
    w, h, bd, ch = img["width"], img["height"], img["bitDepth"], img["channels"]
    pix = img["pixels"]
    scale = 1.0 / ((1 << bd) - 1)
    fmt = ">" + ("H" if bd == 16 else "B") * ch
    step = ch * (bd // 8)
    floats = bytearray(w * h * 16)
    for i in range(w * h):
        vals = struct.unpack_from(fmt, pix, i * step)
        if ch == 1:
            r, g, b, a = vals[0] * scale, 0.0, 0.0, 1.0
        elif ch == 2:
            r, g, b, a = vals[0] * scale, 0.0, 0.0, vals[1] * scale
        elif ch == 3:
            r, g, b, a = vals[0] * scale, vals[1] * scale, vals[2] * scale, 1.0
        else:
            r, g, b, a = vals[0] * scale, vals[1] * scale, vals[2] * scale, vals[3] * scale
        struct.pack_into("<ffff", floats, i * 16, r, g, b, a)
    return w, h, floats


def validate_prepare_wasm(data: bytes) -> None:
    """核对预览实例化前必须满足的 WebAssembly 模块边界。"""
    if data[:8] != b"\0asm\x01\0\0\0":
        raise ValueError("WASM 模块头无效")

    def read_u32(offset: int, limit: int) -> tuple[int, int]:
        value = 0
        for shift in range(0, 35, 7):
            if offset >= limit:
                break
            byte = data[offset]
            offset += 1
            if shift == 28 and byte > 15:
                break
            value |= (byte & 0x7F) << shift
            if byte < 128:
                return value, offset
        raise ValueError("WASM 无符号整数编码无效")

    offset = 8
    seen_memory = False
    while offset < len(data):
        section = data[offset]
        size, start = read_u32(offset + 1, len(data))
        end = start + size
        if end > len(data):
            raise ValueError("WASM 段长度越界")
        if section == 2 and read_u32(start, end)[0] != 0:
            raise ValueError("WASM 不得有导入")
        if section == 5:
            count, cursor = read_u32(start, end)
            flags, cursor = read_u32(cursor, end)
            if seen_memory or count != 1 or flags != 1:
                raise ValueError("WASM 须声明一个有上限的非共享线性内存")
            minimum, cursor = read_u32(cursor, end)
            maximum, cursor = read_u32(cursor, end)
            if minimum > maximum or maximum > 1024 or cursor != end:
                raise ValueError("WASM 线性内存须在 64 MiB 以内")
            seen_memory = True
        if section == 8:
            raise ValueError("WASM 不得有 start 函数")
        offset = end
    if not seen_memory:
        raise ValueError("WASM 缺少线性内存")


class NodeSource:
    """统一读取 .g4n 包或节点草稿目录，支持热重载和修改时间戳追踪。"""

    def __init__(self, target: Path, abi_path: Path, image_path: Path | None):
        if not target.exists():
            raise ValueError(f"找不到输入路径：{target}")
        self.target = target.resolve(strict=True)
        self.abi_path = abi_path
        if image_path is not None and not image_path.is_file():
            raise ValueError(f"找不到初始测试图：{image_path}")
        self.image_path = image_path.resolve(strict=True) if image_path else None
        self.is_dir = self.target.is_dir()
        if not self.is_dir and self.target.suffix.lower() != ".g4n":
            raise ValueError("输入必须是 .g4n 文件或包含 manifest.json 的节点草稿目录。")
        if self.is_dir and not (self.target / "manifest.json").is_file():
            raise ValueError(f"目录缺少 manifest.json：{self.target}")

    def fingerprint(self) -> str:
        hasher = hashlib.sha256()
        if self.is_dir:
            for p in sorted(self.target.rglob("*")):
                try:
                    if p.is_symlink() or not p.is_file():
                        continue
                    rel = p.relative_to(self.target)
                    if any(part.startswith(".") for part in rel.parts):
                        continue
                    st = p.stat()
                    hasher.update(f"{rel.as_posix()}:{st.st_size}:{st.st_mtime_ns}\n".encode())
                except OSError:
                    continue
        else:
            try:
                st = self.target.stat()
                hasher.update(f"{self.target.name}:{st.st_size}:{st.st_mtime_ns}".encode())
            except OSError:
                pass
        return hasher.hexdigest()[:16]

    def read_entry(self, rel: str) -> bytes:
        norm = Path(rel).as_posix().lstrip("/")
        if not norm or ".." in Path(norm).parts:
            raise FileNotFoundError(rel)
        if self.is_dir:
            path = (self.target / norm).resolve()
            if not path.is_relative_to(self.target) or not path.is_file():
                raise FileNotFoundError(rel)
            return read_preview_file(path)
        with self.target.open("rb") as file:
            size = os.fstat(file.fileno()).st_size
            if not 0 < size <= NODE_BYTES + (64 << 20):
                raise ValueError("节点包为空或超过大小上限")
            with mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as archive:
                validate_zip_directory(archive)
            with zipfile.ZipFile(file) as zf:
                if sum(item.file_size for item in zf.infolist()) > NODE_BYTES:
                    raise ValueError("节点包解开后超过 256 MiB")
                try:
                    entry = zf.getinfo(norm)
                except KeyError:
                    raise FileNotFoundError(rel) from None
                if entry.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                    raise ValueError("节点包成员须使用 store 或 deflate")
                with zf.open(entry) as member:
                    return member.read(entry.file_size + 1)

    def load_descriptor(self) -> dict:
        manifest = json.loads(self.read_entry("manifest.json").decode("utf-8"))
        if not isinstance(manifest, dict) or manifest.get("type") != "ai.oude.node":
            raise ValueError(f"当前 MVP 预览器仅支持节点（type=ai.oude.node），收到：{manifest.get('type') if isinstance(manifest, dict) else type(manifest).__name__}")
        if type(manifest.get("abi")) is not int or manifest["abi"] != 1:
            raise ValueError("当前预览器支持 ABI 1，节点清单须声明整数 abi: 1")
        abi_text = read_preview_file(self.abi_path).decode("utf-8")
        localizations = {}
        for lang, path in (manifest.get("localizations") or {}).items():
            try:
                localizations[lang] = json.loads(self.read_entry(path).decode("utf-8"))
            except (FileNotFoundError, json.JSONDecodeError, OSError):
                pass
        shaders = {}
        for name, prog in (manifest.get("programs") or {}).items():
            if isinstance(prog, dict) and prog.get("type") == "wgsl":
                rel = f"shaders/{name}.wgsl"
                try:
                    shaders[name] = self.read_entry(rel).decode("utf-8")
                except FileNotFoundError:
                    shaders[name] = None
        has_cover = False
        cover_path = manifest.get("cover")
        if isinstance(cover_path, str):
            try:
                self.read_entry(cover_path)
                has_cover = True
            except FileNotFoundError:
                pass
        return {
            "sourceName": self.target.name,
            "isDirectory": self.is_dir,
            "fingerprint": self.fingerprint(),
            "abiWgsl": abi_text,
            "abiLineCount": abi_text.count("\n") + 1,
            "manifest": manifest,
            "localizations": localizations,
            "shaders": shaders,
            "hasCover": has_cover,
            "hasInitialImage": self.image_path is not None,
        }


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="zh-Hans">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>GUGU G4 节点预览器（WebGPU）</title>
<style>
:root {
  --canvas: #101012;
  --bg: #121215;
  --raised: #1B1C20;
  --pressed: #25272B;
  --sep: #303134;
  --border: #424348;
  --control-line: #535458;
  --text: #F1F1F3;
  --text-2: #A7A8AC;
  --text-3: #85868B;
  --text-dis: #7C7D82;
  --accent: #E07824;
  --ok: #34C759;
  --warn: #E07824;
  --err: #FF5A36;
  --scrim: rgba(0, 0, 0, 0.65);
}
* { box-sizing: border-box; }
html, body {
  margin: 0; height: 100%; background: var(--bg); color: var(--text);
  font: 13px/1.45 -apple-system, BlinkMacSystemFont, "SF Pro Text", "PingFang SC", "Segoe UI", sans-serif;
  -webkit-font-smoothing: antialiased;
  overflow: hidden;
}
.app {
  display: grid;
  grid-template-columns: 1fr 300px;
  grid-template-rows: 46px 1fr;
  height: 100vh;
}

/* ---------- 顶部栏 ---------- */
header {
  grid-column: 1 / -1;
  display: flex; align-items: center; gap: 10px;
  padding: 0 14px;
  background: var(--bg);
  border-bottom: 1px solid var(--sep);
}
header .brand {
  font-size: 12px; font-weight: 600; letter-spacing: 0.6px;
  color: var(--text-3); user-select: none;
}
header .slash { color: var(--sep); user-select: none; }
header .title { font-size: 14px; font-weight: 600; color: var(--text); }
header .meta {
  font-size: 12px; color: var(--text-3);
  font-variant-numeric: tabular-nums;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 280px;
}
header .spacer { flex: 1; }
.status-chip {
  display: inline-flex; align-items: center; gap: 6px;
  font-size: 12px; color: var(--text-2);
  padding: 3px 9px; border-radius: 999px;
  background: var(--raised); border: 1px solid var(--sep);
}
.status-dot { width: 7px; height: 7px; border-radius: 50%; background: var(--text-3); flex-shrink: 0; }
.status-chip.ok .status-dot { background: var(--ok); }
.status-chip.warn .status-dot { background: var(--warn); }
.status-chip.err { color: #ff9a85; border-color: rgba(255, 90, 54, 0.4); }
.status-chip.err .status-dot { background: var(--err); }

button, select {
  background: var(--raised); color: var(--text);
  border: 1px solid var(--sep); border-radius: 8px;
  padding: 5px 10px; font: inherit; font-size: 12.5px;
  cursor: pointer; transition: background 0.12s, border-color 0.12s, opacity 0.12s;
}
button:hover:not(:disabled), select:hover:not(:disabled) {
  background: var(--pressed); border-color: var(--border);
}
button:active:not(:disabled) { transform: translateY(0.5px); }
button.ghost { background: transparent; border-color: transparent; color: var(--text-2); }
button.ghost:hover:not(:disabled) { background: var(--raised); color: var(--text); border-color: transparent; }
button.primary {
  background: var(--text); color: var(--bg);
  border-color: var(--text); border-radius: 999px;
  padding: 5px 14px; font-weight: 600;
}
button.primary:hover:not(:disabled) { background: #ffffff; border-color: #ffffff; }
button:disabled { opacity: 0.38; cursor: not-allowed; }
select {
  padding: 5px 10px;
}
select:focus-visible, button:focus-visible { outline: 1.5px solid var(--text-2); outline-offset: 1px; }

/* ---------- 主工作区（左列：纯画布 + 工具条 + 折叠日志 + 状态栏） ---------- */
.workspace {
  display: flex; flex-direction: column;
  min-width: 0; min-height: 0;
  background: var(--canvas);
}
.stage-wrap {
  position: relative; flex: 1; min-height: 0;
  overflow: hidden; background: var(--canvas);
  display: flex; align-items: center; justify-content: center;
  user-select: none;
}
.stage-wrap.can-pan { cursor: grab; }
.stage-wrap.panning { cursor: grabbing; }
.stage-wrap.dragover::after {
  content: "释放以载入测试图";
  position: absolute; inset: 12px;
  border: 1.5px dashed var(--text-2); border-radius: 12px;
  background: rgba(16, 16, 18, 0.72);
  display: flex; align-items: center; justify-content: center;
  font-size: 14px; font-weight: 500; color: var(--text);
  pointer-events: none; z-index: 20;
}
.viewport {
  position: relative; display: inline-flex; align-items: center; justify-content: center;
  transform-origin: center center; will-change: transform;
}
canvas#gpuCanvas {
  display: block; background: #000;
  border-radius: 2px;
  box-shadow: 0 10px 36px rgba(0, 0, 0, 0.55);
}

/* 分屏交互：24px 宽热区，视觉上是一条克制的 1.5px 白线与居中手柄 */
.split-hit {
  position: absolute; top: 0; bottom: 0; width: 24px;
  transform: translateX(-50%);
  cursor: ew-resize; z-index: 5;
  display: flex; align-items: center; justify-content: center;
}
.split-hit::before {
  content: ""; position: absolute; top: 0; bottom: 0; left: 50%;
  width: 1.5px; transform: translateX(-50%);
  background: rgba(255, 255, 255, 0.9);
  box-shadow: 0 0 6px rgba(0, 0, 0, 0.65);
}
.split-handle {
  position: relative; width: 26px; height: 26px; border-radius: 50%;
  background: var(--scrim); backdrop-filter: blur(8px);
  border: 1.5px solid rgba(255, 255, 255, 0.92); color: #fff;
  display: flex; align-items: center; justify-content: center;
  font-size: 11px; box-shadow: 0 2px 10px rgba(0, 0, 0, 0.45);
  transition: transform 0.12s;
}
.split-hit:hover .split-handle, .split-hit.dragging .split-handle { transform: scale(1.1); }
.compare-tag {
  position: absolute; top: 10px;
  padding: 2px 8px; border-radius: 999px;
  background: var(--scrim); color: #fff;
  font-size: 11px; font-weight: 500; letter-spacing: 0.2px;
  pointer-events: none; z-index: 4;
}
.compare-tag.left { left: 10px; }
.compare-tag.right { right: 10px; }
.stage-note {
  position: absolute; top: 10px; left: 12px; right: 12px;
  display: flex; justify-content: center; gap: 8px; flex-wrap: wrap;
  pointer-events: none; z-index: 6;
}
.pill {
  pointer-events: auto;
  background: rgba(27, 28, 32, 0.92); backdrop-filter: blur(8px);
  border: 1px solid var(--border); border-radius: 999px;
  padding: 4px 11px; font-size: 11.5px; color: var(--text-2);
}
.pill.warn { color: #f6b37f; border-color: rgba(224, 120, 36, 0.45); }

/* 画布下方独立工具条：绝不遮挡画面 */
.stage-bar {
  height: 40px; flex-shrink: 0;
  display: grid; grid-template-columns: 1fr auto 1fr; align-items: center; gap: 8px;
  padding: 0 12px;
  background: var(--bg); border-top: 1px solid var(--sep);
}
.bar-group { display: flex; align-items: center; gap: 6px; }
.bar-group.center { justify-content: center; }
.bar-group.right { justify-content: flex-end; }
.seg {
  display: inline-flex; align-items: center;
  background: var(--raised); border: 1px solid var(--sep);
  border-radius: 999px; padding: 2px; gap: 2px;
}
.seg button {
  background: transparent; border: none; border-radius: 999px;
  padding: 3px 11px; font-size: 12px; color: var(--text-2);
}
.seg button:hover:not(:disabled) { color: var(--text); background: rgba(255, 255, 255, 0.04); }
.seg button.active {
  background: var(--text); color: var(--bg); font-weight: 600;
}
.zoom-group {
  display: inline-flex; align-items: center;
  background: var(--raised); border: 1px solid var(--sep); border-radius: 8px; overflow: hidden;
}
.zoom-group button {
  border: none; border-radius: 0; background: transparent;
  padding: 4px 8px; font-size: 12px; color: var(--text-2);
  font-variant-numeric: tabular-nums;
}
.zoom-group button:hover:not(:disabled) { background: var(--pressed); color: var(--text); }
.zoom-group .zoom-readout { min-width: 52px; text-align: center; color: var(--text); }
.dim-tag {
  font-size: 11.5px; color: var(--text-3);
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-variant-numeric: tabular-nums;
  margin-left: 4px;
}

/* 可折叠日志抽屉 + 底部单行状态栏 */
.console-drawer {
  display: none; flex-direction: column; height: 168px; flex-shrink: 0;
  background: #0e0f12; border-top: 1px solid var(--sep);
}
.console-drawer.open { display: flex; }
.console-head {
  height: 30px; padding: 0 12px; border-bottom: 1px solid var(--sep);
  display: flex; align-items: center; gap: 8px; font-size: 11.5px; color: var(--text-2);
}
.console-body {
  flex: 1; overflow-y: auto; padding: 8px 12px;
  font: 11.5px/1.55 ui-monospace, SFMono-Regular, Menlo, monospace;
  white-space: pre-wrap;
}
.log-err { color: #ff8e75; }
.log-warn { color: #f6b37f; }
.log-ok { color: #7ee29a; }
.log-info { color: var(--text-2); }

.status-bar {
  height: 30px; flex-shrink: 0;
  display: flex; align-items: center; gap: 10px;
  padding: 0 12px;
  background: var(--bg); border-top: 1px solid var(--sep);
  font-size: 11.5px; color: var(--text-3);
  font-variant-numeric: tabular-nums;
}
.status-bar .spacer { flex: 1; }
.log-toggle {
  display: inline-flex; align-items: center; gap: 5px;
  padding: 2px 8px; border-radius: 6px; font-size: 11.5px;
  color: var(--text-2); background: transparent; border: 1px solid transparent;
}
.log-toggle:hover { background: var(--raised); color: var(--text); }
.log-toggle.has-err { color: #ff8e75; }

/* ---------- 右侧参数面板 ---------- */
aside {
  background: var(--bg); border-left: 1px solid var(--sep);
  display: flex; flex-direction: column; min-height: 0;
}
.aside-head {
  height: 40px; flex-shrink: 0; padding: 0 14px;
  border-bottom: 1px solid var(--sep);
  display: flex; align-items: center; justify-content: space-between;
}
.aside-head strong { font-size: 13px; font-weight: 600; color: var(--text); }
.aside-body {
  flex: 1; overflow-y: auto; padding: 14px;
  display: flex; flex-direction: column; gap: 16px;
}
.group-title {
  font-size: 11px; font-weight: 600; letter-spacing: 0.4px;
  color: var(--text-3); margin: 4px 0 -6px;
  padding-top: 12px; border-top: 1px solid var(--sep);
}
.group-title:first-child { border-top: none; padding-top: 0; margin-top: 0; }
.ctrl { display: flex; flex-direction: column; gap: 6px; }
.ctrl-row { display: flex; align-items: center; justify-content: space-between; gap: 10px; min-height: 22px; }
.ctrl label { font-size: 13px; font-weight: 500; color: var(--text); cursor: default; }
.ctrl label.resettable { cursor: pointer; }
.ctrl .val {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 12px; font-variant-numeric: tabular-nums;
  color: var(--text-2); transition: color 0.1s;
}
.ctrl.dragging .val { color: var(--text); }
.ctrl .desc { font-size: 11.5px; color: var(--text-3); line-height: 1.45; }

/* 自定义细轨滑块（复刻 DESIGN.md 中性灰白） */
.ctrl input[type="range"] {
  -webkit-appearance: none; appearance: none;
  width: 100%; height: 18px; background: transparent; cursor: pointer; margin: 0;
}
.ctrl input[type="range"]::-webkit-slider-runnable-track {
  height: 3px; border-radius: 999px;
  background: linear-gradient(to right, var(--text) 0%, var(--text) var(--pct, 50%), var(--sep) var(--pct, 50%), var(--sep) 100%);
}
.ctrl input[type="range"]::-webkit-slider-thumb {
  -webkit-appearance: none; appearance: none;
  width: 13px; height: 13px; border-radius: 50%;
  background: var(--text); border: none; margin-top: -5px;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.55);
  transition: transform 0.1s;
}
.ctrl input[type="range"]:hover::-webkit-slider-thumb { transform: scale(1.14); }
.ctrl input[type="range"]::-moz-range-track { height: 3px; border-radius: 999px; background: var(--sep); }
.ctrl input[type="range"]::-moz-range-progress { height: 3px; border-radius: 999px; background: var(--text); }
.ctrl input[type="range"]::-moz-range-thumb {
  width: 13px; height: 13px; border-radius: 50%; border: none;
  background: var(--text); box-shadow: 0 1px 4px rgba(0, 0, 0, 0.55);
}

/* 颜色控件：hex 与色块紧挨成一组右对齐 */
.color-field {
  display: inline-flex; align-items: center; gap: 8px;
  padding: 2px 3px 2px 8px; border-radius: 7px;
  background: var(--raised); border: 1px solid var(--sep);
  cursor: pointer; transition: border-color 0.12s;
}
.color-field:hover { border-color: var(--border); }
.color-swatch {
  position: relative; width: 24px; height: 18px; border-radius: 4px;
  border: 1px solid rgba(255, 255, 255, 0.18); overflow: hidden; flex-shrink: 0;
}
.color-swatch input[type="color"] {
  position: absolute; inset: -6px; width: calc(100% + 12px); height: calc(100% + 12px);
  opacity: 0; cursor: pointer; border: none; padding: 0;
}

/* DESIGN.md 灰白胶囊开关 */
.toggle {
  position: relative; display: inline-flex; align-items: center;
  width: 36px; height: 20px; border-radius: 999px;
  background: var(--control-line); border: none; padding: 2px;
  cursor: pointer; transition: background 0.15s; flex-shrink: 0;
}
.toggle::after {
  content: ""; width: 16px; height: 16px; border-radius: 50%;
  background: var(--text-2); transition: transform 0.15s, background 0.15s;
}
.toggle.on { background: var(--text); }
.toggle.on::after { transform: translateX(16px); background: var(--bg); }

/* 选项分段条 */
.choice-seg {
  display: flex; width: 100%; background: var(--raised);
  border: 1px solid var(--sep); border-radius: 8px; padding: 2px; gap: 2px;
}
.choice-seg button {
  flex: 1; background: transparent; border: none; border-radius: 6px;
  padding: 4px 6px; font-size: 12px; color: var(--text-2);
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
.choice-seg button:hover { color: var(--text); }
.choice-seg button.active { background: var(--pressed); color: var(--text); font-weight: 600; }

.aside-foot {
  height: 30px; flex-shrink: 0; padding: 0 14px;
  border-top: 1px solid var(--sep);
  display: flex; align-items: center;
  font-size: 11px; color: var(--text-3);
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
</style>
</head>
<body>
<div class="app">
  <header>
    <span class="brand">GUGU</span>
    <span class="slash">/</span>
    <span class="title" id="nodeTitle">加载中…</span>
    <span class="meta" id="nodeMeta"></span>
    <span class="status-chip" id="statusBadge"><span class="status-dot"></span><span id="statusText">初始化</span></span>
    <div class="spacer"></div>
    <select id="variantSelect" title="执行用途"></select>
    <select id="langSelect" title="界面语言"></select>
    <button id="reloadBtn" class="ghost" title="重新加载源码与清单 (快捷键 R)">重新加载</button>
    <button id="coverBtn" class="ghost" disabled title="导出 640×480 无 EXIF 节点封面 (cover.jpg)">节点封面</button>
    <button id="recipeCoverBtn" class="primary" disabled title="导出 1280×960 无 EXIF 配方封面 (recipe-cover.jpg)，可直接传给 pack_g4.py --wrap-recipe --cover">配方封面</button>
  </header>

  <section class="workspace">
    <main class="stage-wrap" id="stageWrap">
      <div class="stage-note" id="stageNote"></div>
      <div class="viewport" id="viewport">
        <canvas id="gpuCanvas"></canvas>
        <div class="compare-tag left" id="tagOrig" hidden>原图</div>
        <div class="compare-tag right" id="tagFx" hidden>效果</div>
        <div class="split-hit" id="splitLine" hidden>
          <div class="split-handle" id="splitHandle">⇄</div>
        </div>
      </div>
    </main>

    <div class="stage-bar">
      <div class="bar-group">
        <button id="pickImgBtn" title="从本机选择测试照片（也可直接拖入画布）">换图…</button>
        <input type="file" id="fileInput" accept="image/jpeg,image/png,image/webp" hidden>
        <button id="builtinImgBtn" class="ghost" title="切换回内置摄影色卡测试图">内置色卡</button>
      </div>
      <div class="bar-group center">
        <div class="seg" role="group" aria-label="对比模式">
          <button id="modeEffectBtn" class="active" title="只看渲染效果">效果</button>
          <button id="modeSplitBtn" title="左右分屏对比 (快捷键 Space)">分屏</button>
          <button id="modeOrigBtn" title="只看原图 (按住 \ 键可临时看原图)">原图</button>
        </div>
      </div>
      <div class="bar-group right">
        <div class="zoom-group">
          <button id="zoomOutBtn" title="缩小">−</button>
          <button id="zoomBtn" class="zoom-readout" title="在适应画幅与 100% 间切换（支持滚轮缩放与拖拽平移）">适应</button>
          <button id="zoomInBtn" title="放大">+</button>
        </div>
        <span class="dim-tag" id="dimLabel"></span>
      </div>
    </div>

    <div class="console-drawer" id="consoleDrawer">
      <div class="console-head">
        <strong>编译与运行日志</strong>
        <span class="spacer" style="flex:1"></span>
        <button id="copyLogBtn" class="ghost" style="padding:2px 8px;font-size:11.5px;">复制</button>
        <button id="clearLogBtn" class="ghost" style="padding:2px 8px;font-size:11.5px;">清空</button>
        <button id="closeLogBtn" class="ghost" style="padding:2px 8px;font-size:11.5px;">收起</button>
      </div>
      <div class="console-body" id="consoleBody"></div>
    </div>

    <div class="status-bar">
      <span id="perfLabel">准备就绪</span>
      <span class="spacer"></span>
      <span style="color:var(--text-3)">按住 \ 看原图 · 双击画布缩放</span>
      <button id="toggleLogBtn" class="log-toggle" title="展开或收起编译与运行日志">日志 (0) ▴</button>
    </div>
  </section>

  <aside>
    <div class="aside-head">
      <strong>参数</strong>
      <div style="display:flex;gap:6px;align-items:center;">
        <button id="copyParamsBtn" class="ghost" style="padding:3px 8px;font-size:12px;" title="复制当前调好的参数 JSON，可直接保存传给 pack_g4.py --wrap-recipe --params" disabled>复制参数</button>
        <button id="resetBtn" class="ghost" style="padding:3px 8px;font-size:12px;" disabled>重置默认</button>
      </div>
    </div>
    <div class="aside-body" id="paramsPanel"></div>
    <div class="aside-foot" title="WebGPU 电脑预览用于 WGSL 排错与快速调参；不含官方内置节点、真实 RAW 显影与宿主 AI 模型输入，最终画质与四用途请扫码导入 iPhone 实拍验收。">
      桌面 WebGPU 调试 · 实拍请以 iPhone 为准
    </div>
  </aside>
</div>

<script type="module">
const $ = (id) => document.getElementById(id);
const consoleBody = $("consoleBody");
let logBuffer = [];
let errorLogCount = 0;

function updateLogToggle() {
  const open = $("consoleDrawer").classList.contains("open");
  const btn = $("toggleLogBtn");
  btn.textContent = `日志 (${logBuffer.length}) ${open ? "▾" : "▴"}`;
  btn.classList.toggle("has-err", errorLogCount > 0);
}
function setLogDrawer(open) {
  $("consoleDrawer").classList.toggle("open", open);
  updateLogToggle();
  layoutCanvas();
}
function log(level, msg) {
  const line = `[${new Date().toLocaleTimeString()}] ${msg}`;
  logBuffer.push(line);
  if (logBuffer.length > 300) logBuffer.shift();
  const div = document.createElement("div");
  div.className = "log-" + level;
  div.textContent = line;
  consoleBody.appendChild(div);
  consoleBody.scrollTop = consoleBody.scrollHeight;
  if (level === "err") {
    errorLogCount++;
    setLogDrawer(true);
  } else {
    updateLogToggle();
  }
}
function setCoverButtonsDisabled(disabled) {
  const blocked = disabled || pendingPhotoChanges.size > 0 || resettingParams;
  $("coverBtn").disabled = blocked;
  $("recipeCoverBtn").disabled = blocked;
}
function setStatus(kind, text, canExportCover = false) {
  const b = $("statusBadge");
  b.className = "status-chip " + kind;
  $("statusText").textContent = text;
  setCoverButtonsDisabled(!canExportCover || renderDirty || isReloading);
  $("viewport").style.visibility = kind === "err" ? "hidden" : "";
}

// ---------- Float16 编码（IEEE 754 binary16，无进位丢失） ----------
const f32View = new Float32Array(1);
const u32View = new Uint32Array(f32View.buffer);
function f32ToF16(val) {
  f32View[0] = val;
  const x = u32View[0];
  const sign = (x >>> 16) & 0x8000;
  let mant = x & 0x007fffff;
  let exp = (x >>> 23) & 0xff;
  if (exp === 255) return sign | 0x7c00 | (mant ? 1 : 0);
  exp = exp - 127 + 15;
  if (exp >= 31) return sign | 0x7c00;
  if (exp <= 0) {
    if (exp < -10) return sign;
    mant = (mant | 0x00800000) >>> (1 - exp);
    return sign | ((mant + 0x00001000) >>> 13);
  }
  return sign | ((exp << 10) + ((mant + 0x00001000) >>> 13));
}
function f32ArrayToF16(src, { rejectNonFinite = false } = {}) {
  const out = new Uint16Array(src.length);
  for (let i = 0; i < src.length; i++) {
    const h = f32ToF16(src[i]);
    if (rejectNonFinite && (h & 0x7c00) === 0x7c00) {
      throw new Error(`样本量化到 rgba16float 后成为非有限值（索引 ${i}，原值 ${src[i]}）`);
    }
    out[i] = h;
  }
  return out;
}

// sRGB -> Linear Rec.2020 (ITU-R BT.2087)
function srgbToLinear(c) {
  return c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
}
function srgbHexToRec2020(hex, alpha = 1.0) {
  const r = srgbToLinear(parseInt(hex.slice(1, 3), 16) / 255);
  const g = srgbToLinear(parseInt(hex.slice(3, 5), 16) / 255);
  const b = srgbToLinear(parseInt(hex.slice(5, 7), 16) / 255);
  return [
    0.627403895935 * r + 0.329283038378 * g + 0.043313065687 * b,
    0.069097289358 * r + 0.919540395075 * g + 0.011362315567 * b,
    0.016391438875 * r + 0.088013307877 * g + 0.895595253248 * b,
    alpha,
  ];
}
function linearToSrgbByte(c) {
  const clamped = Math.max(0, Math.min(1, c));
  const s = clamped <= 0.0031308 ? 12.92 * clamped : 1.055 * Math.pow(clamped, 1 / 2.4) - 0.055;
  return Math.round(s * 255);
}
function rec2020ToHex(rgba) {
  const [r2, g2, b2] = rgba;
  const r = 1.660491001525 * r2 - 0.587641137907 * g2 - 0.072849863618 * b2;
  const g = -0.124550473829 * r2 + 1.132899896972 * g2 - 0.008349423143 * b2;
  const b = -0.018150763632 * r2 - 0.100578898110 * g2 + 1.118729661742 * b2;
  return "#" + [r, g, b].map((v) => linearToSrgbByte(v).toString(16).padStart(2, "0")).join("");
}

// ---------- 辅助 WGSL：输入转换（sRGB RGBA8 -> 预乘线性 Rec.2020 rgba32float）与显示输出 ----------
const INGEST_WGSL = `
@group(0) @binding(0) var srcTex: texture_2d<f32>;
@group(0) @binding(1) var dstTex: texture_storage_2d<rgba32float, write>;

fn srgb_to_lin(v: vec3<f32>) -> vec3<f32> {
  let lo = v / 12.92;
  let hi = pow(max((v + vec3<f32>(0.055)) / 1.055, vec3<f32>(0.0)), vec3<f32>(2.4));
  return select(hi, lo, v <= vec3<f32>(0.04045));
}

@compute @workgroup_size(8, 8, 1)
fn ingest(@builtin(global_invocation_id) id: vec3<u32>) {
  let dims = textureDimensions(dstTex);
  if (id.x >= dims.x || id.y >= dims.y) { return; }
  let c = textureLoad(srcTex, vec2<i32>(id.xy), 0);
  let lin709 = srgb_to_lin(c.rgb);
  let lin2020 = mat3x3<f32>(
    vec3<f32>(0.627403895935, 0.069097289358, 0.016391438875),
    vec3<f32>(0.329283038378, 0.919540395075, 0.088013307877),
    vec3<f32>(0.043313065687, 0.011362315567, 0.895595253248)
  ) * lin709;
  textureStore(dstTex, id.xy, vec4<f32>(lin2020 * c.a, c.a));
}
`;

// 按节点规范 SDR 交付规则：将预乘输出合成到黑色底面并转 sRGB，配合 opaque Canvas。
const PRESENT_WGSL = `
struct Uniforms { splitX: f32, splitOn: u32, _p0: u32, _p1: u32 };
@group(0) @binding(0) var origTex: texture_2d<f32>;
@group(0) @binding(1) var procTex: texture_2d<f32>;
@group(0) @binding(2) var<uniform> uni: Uniforms;

struct VSOut { @builtin(position) pos: vec4<f32>, @location(0) uv: vec2<f32> };

@vertex
fn vs(@builtin(vertex_index) idx: u32) -> VSOut {
  var p = array<vec2<f32>, 3>(vec2<f32>(-1.0, -3.0), vec2<f32>(-1.0, 1.0), vec2<f32>(3.0, 1.0));
  var out: VSOut;
  out.pos = vec4<f32>(p[idx], 0.0, 1.0);
  out.uv = vec2<f32>(p[idx].x * 0.5 + 0.5, 0.5 - p[idx].y * 0.5);
  return out;
}

fn lin_to_srgb(v: vec3<f32>) -> vec3<f32> {
  let c = clamp(v, vec3<f32>(0.0), vec3<f32>(1.0));
  let lo = c * 12.92;
  let hi = 1.055 * pow(c, vec3<f32>(1.0 / 2.4)) - vec3<f32>(0.055);
  return select(hi, lo, c <= vec3<f32>(0.0031308));
}

@fragment
fn fs(in: VSOut) -> @location(0) vec4<f32> {
  let showOrig = (uni.splitOn == 2u) || ((uni.splitOn == 1u) && (in.uv.x < uni.splitX));
  let dims = select(vec2<f32>(textureDimensions(procTex)), vec2<f32>(textureDimensions(origTex)), showOrig);
  let coord = clamp(vec2<i32>(floor(in.uv * dims)), vec2<i32>(0), vec2<i32>(dims) - vec2<i32>(1));
  let premul = select(textureLoad(procTex, coord, 0), textureLoad(origTex, coord, 0), showOrig);
  let lin709 = mat3x3<f32>(
    vec3<f32>(1.660491001525, -0.124550473829, -0.018150763632),
    vec3<f32>(-0.587641137907, 1.132899896972, -0.100578898110),
    vec3<f32>(-0.072849863618, -0.008349423143, 1.118729661742)
  ) * premul.rgb;
  return vec4<f32>(lin_to_srgb(lin709), 1.0);
}
`;

const TEXTURED_SEMANTICS = new Set([
  "person.mask", "foreground.mask", "skin.mask", "sky.mask",
  "depth.map", "motion.vectors", "text.raster", "recipe.input",
]);
const DATA_FIXED_BYTES = {
  "capture.datetime": 64, "capture.random": 32, "capture.exif": 48, "capture.exposure": 32,
  "capture.source": 32, "capture.location": 48, "camera.state": 96, "image.presentation": 16,
  "image.inputDomain": 16, "image.headroom": 16, "device.gravity": 32, "device.acceleration": 32,
  "audio.samples": 80, "audio.levels": 288, "device.heading": 32,
  "device.rotationRate": 32, "device.attitude": 32, "face.landmarks": 3088, "face.mesh": 3104,
  "person.mask": 64, "foreground.mask": 64, "skin.mask": 64, "sky.mask": 64,
  "depth.map": 64, "motion.vectors": 64, "text.raster": 32, "recipe.input": 64, "recipe.rawExposure": 16,
};

// 支持 WGSL 嵌套块注释（/* /* */ */）与行注释剥离
function stripWgslComments(src) {
  let out = "";
  let i = 0;
  let depth = 0;
  const n = src.length;
  while (i < n) {
    if (depth === 0 && src[i] === "/" && src[i + 1] === "/") {
      i += 2;
      while (i < n && src[i] !== "\n") i++;
    } else if (src[i] === "/" && src[i + 1] === "*") {
      depth++;
      i += 2;
    } else if (depth > 0 && src[i] === "*" && src[i + 1] === "/") {
      depth--;
      i += 2;
      if (depth === 0) out += " ";
    } else {
      if (depth === 0) out += src[i];
      i++;
    }
  }
  return out;
}

function parseWgslIntLiteral(token) {
  const s = token.trim().replace(/[ui]$/i, "");
  if (!s) return NaN;
  return Number(s);
}

function parseWorkgroupSize(src, entry) {
  const clean = stripWgslComments(src);
  const re = new RegExp(`@workgroup_size\\s*\\(([^)]+)\\)[^{]*?fn\\s+${entry}\\b`);
  const m = clean.match(re);
  if (!m) return [8, 8, 1];
  const nums = m[1].split(",").map(parseWgslIntLiteral).filter((n) => Number.isInteger(n) && n > 0);
  return [nums[0] || 1, nums[1] || 1, nums[2] || 1];
}

function parseCubeLut(text) {
  let size = 0;
  const rows = [];
  for (const raw of text.split(/\r?\n/)) {
    const line = raw.split("#")[0].trim();
    if (!line) continue;
    if (line.startsWith("LUT_1D_SIZE")) {
      throw new Error("不支持 1D .cube LUT（G4 仅接受 3D LUT）");
    }
    if (line.startsWith("LUT_3D_SIZE")) {
      size = parseInt(line.split(/\s+/)[1], 10);
      continue;
    }
    if (line.startsWith("DOMAIN_MIN")) {
      const vals = line.split(/\s+/).slice(1).map(Number);
      if (vals.length !== 3 || vals.some((v) => v !== 0)) {
        throw new Error(`不支持非默认 DOMAIN_MIN：${line}`);
      }
      continue;
    }
    if (line.startsWith("DOMAIN_MAX")) {
      const vals = line.split(/\s+/).slice(1).map(Number);
      if (vals.length !== 3 || vals.some((v) => v !== 1)) {
        throw new Error(`不支持非默认 DOMAIN_MAX：${line}`);
      }
      continue;
    }
    if (/^[A-Z_]/.test(line)) continue;
    const parts = line.split(/\s+/).map(Number);
    if (parts.length >= 3 && parts.every(Number.isFinite)) rows.push(parts);
  }
  if (!(size >= 2 && size <= 65) || rows.length !== size * size * size) {
    throw new Error(`.cube 文件无效（LUT_3D_SIZE=${size}，样本数=${rows.length}）`);
  }
  const f32 = new Float32Array(size * size * size * 4);
  for (let i = 0; i < rows.length; i++) {
    f32[i * 4] = rows[i][0];
    f32[i * 4 + 1] = rows[i][1];
    f32[i * 4 + 2] = rows[i][2];
    f32[i * 4 + 3] = 1.0;
  }
  return { size, f32 };
}

function makeBuiltinTestImage() {
  const c = document.createElement("canvas");
  c.width = 1200;
  c.height = 900;
  const ctx = c.getContext("2d");
  const bg = ctx.createLinearGradient(0, 0, 0, 900);
  bg.addColorStop(0, "#1c3d72");
  bg.addColorStop(0.45, "#74a8d8");
  bg.addColorStop(0.55, "#f4d2a6");
  bg.addColorStop(1, "#2a231e");
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, 1200, 900);

  const sun = ctx.createRadialGradient(880, 220, 12, 880, 220, 220);
  sun.addColorStop(0, "#ffffff");
  sun.addColorStop(0.25, "#fff4d6");
  sun.addColorStop(0.6, "rgba(255,180,95,0.45)");
  sun.addColorStop(1, "rgba(255,180,95,0)");
  ctx.fillStyle = sun;
  ctx.fillRect(600, 0, 600, 480);

  const swatches = [
    "#735244", "#c29682", "#627a9d", "#576c43", "#8580b1", "#67bdaa",
    "#d67e2c", "#505ba6", "#c15a63", "#5e3c6c", "#9dbc40", "#e0a32e",
    "#383d96", "#469449", "#af363c", "#e7c71f", "#bb5695", "#0885a1",
    "#f3f3f2", "#c8c8c8", "#a0a0a0", "#7a7a79", "#555555", "#343434",
  ];
  ctx.fillStyle = "#181818";
  ctx.fillRect(54, 494, 572, 372);
  swatches.forEach((col, i) => {
    const colIdx = i % 6, rowIdx = Math.floor(i / 6);
    ctx.fillStyle = col;
    ctx.fillRect(68 + colIdx * 92, 508 + rowIdx * 88, 82, 78);
  });

  const skin = ctx.createRadialGradient(310, 230, 18, 340, 270, 150);
  skin.addColorStop(0, "#f5d7c4");
  skin.addColorStop(0.55, "#cc9374");
  skin.addColorStop(1, "#4a2e22");
  ctx.beginPath();
  ctx.arc(340, 260, 145, 0, Math.PI * 2);
  ctx.fillStyle = skin;
  ctx.fill();

  for (let y = 0; y < 12; y++) {
    for (let x = 0; x < 16; x++) {
      ctx.fillStyle = (x + y) % 2 === 0 ? "#eaeaea" : "#222222";
      ctx.fillRect(670 + x * 28, 510 + y * 28, 28, 28);
    }
  }
  ctx.strokeStyle = "#ffffff";
  for (let i = 0; i < 18; i++) {
    ctx.lineWidth = 1 + (i % 3);
    ctx.beginPath();
    ctx.moveTo(680, 465 + i * 2);
    ctx.lineTo(1118, 465 + i * 2);
    ctx.stroke();
  }
  return c;
}

// ---------- 全局状态与串行渲染协调器 ----------
let device, context, canvasFormat;
let ingestPipeline, presentPipeline, presentUniformBuf, nearestSampler, linearSampler;
let zeroTex2d, zeroTex16f;

let descriptor = null;
let currentLang = "zh-Hans";
let currentVariant = "preview";
let paramValues = {};
let userPhotoFiles = Object.create(null); // paramId -> { tex16f, blob }，贴图取自导出的同一份画布编码。
const pendingPhotoChanges = new Map();
let photoRevision = 0;
let resettingParams = false;
let wasmCache = new Map(); // path -> WebAssembly.Module
let materialCache = new Map(); // cacheKey -> { type, resource }
let compiledPrograms = new Map(); // progName -> { name, module, workgroupSize, entry, error }
let shadersReady = false;
let pipelineCache = new Map(); // cacheKey -> { pipeline, layouts }

let inputTex = null; // rgba32float (Rec.2020 premul)
let outputTex = null; // rgba32float
let inputW = 0, inputH = 0, outputW = 0, outputH = 0;

let compareMode = "effect"; // "effect" | "split" | "original"
let holdOriginal = false;
let splitRatio = 0.5;
let zoomScale = null; // null 表示适应画幅；数值为相对像素倍率 (0.25 ~ 4.0)
let panX = 0, panY = 0;
let lastDispW = 0, lastDispH = 0;

let isRendering = false;
let renderDirty = false;
let isReloading = false;
let idleWaiters = [];

function notifyIdle() {
  const list = idleWaiters;
  idleWaiters = [];
  for (const resolve of list) resolve();
}
function waitIdle() {
  if (!isRendering) return Promise.resolve();
  return new Promise((resolve) => idleWaiters.push(resolve));
}

async function initWebGPU() {
  if (!navigator.gpu) {
    setStatus("err", "无 WebGPU");
    log("err", "当前浏览器未开启或不支持 WebGPU。请使用最新版 Chrome、Edge 或 Safari 26+。");
    throw new Error("WebGPU unavailable");
  }
  const adapter = await navigator.gpu.requestAdapter({ powerPreference: "high-performance" });
  if (!adapter) {
    setStatus("err", "无 GPU 适配器");
    log("err", "未能获取 WebGPU 适配器。");
    throw new Error("No GPUAdapter");
  }
  const requiredLimits = {};
  if (adapter.limits.maxStorageBuffersPerShaderStage > 8) {
    requiredLimits.maxStorageBuffersPerShaderStage = Math.min(adapter.limits.maxStorageBuffersPerShaderStage, 10);
  }
  device = await adapter.requestDevice({ requiredLimits });
  device.addEventListener("uncapturederror", (ev) => {
    setStatus("err", "GPU 验证错误");
    log("err", `WebGPU 未捕获错误：${ev.error?.message || ev.error}`);
  });
  device.lost.then((info) => {
    setStatus("err", "GPU 丢失");
    log("err", `WebGPU 设备丢失：${info.message}`);
  });
  const canvas = $("gpuCanvas");
  context = canvas.getContext("webgpu");
  canvasFormat = navigator.gpu.getPreferredCanvasFormat();
  context.configure({ device, format: canvasFormat, alphaMode: "opaque" });

  nearestSampler = device.createSampler({ magFilter: "nearest", minFilter: "nearest", addressModeU: "clamp-to-edge", addressModeV: "clamp-to-edge", addressModeW: "clamp-to-edge" });
  linearSampler = device.createSampler({ magFilter: "linear", minFilter: "linear", addressModeU: "clamp-to-edge", addressModeV: "clamp-to-edge", addressModeW: "clamp-to-edge" });

  zeroTex2d = device.createTexture({ size: [1, 1, 1], format: "rgba32float", usage: GPUTextureUsage.TEXTURE_BINDING | GPUTextureUsage.COPY_DST });
  zeroTex16f = device.createTexture({ size: [1, 1, 1], format: "rgba16float", usage: GPUTextureUsage.TEXTURE_BINDING | GPUTextureUsage.COPY_DST });

  const ingestMod = device.createShaderModule({ code: INGEST_WGSL });
  ingestPipeline = device.createComputePipeline({ layout: "auto", compute: { module: ingestMod, entryPoint: "ingest" } });

  const presentMod = device.createShaderModule({ code: PRESENT_WGSL });
  presentPipeline = device.createRenderPipeline({
    layout: "auto",
    vertex: { module: presentMod, entryPoint: "vs" },
    fragment: { module: presentMod, entryPoint: "fs", targets: [{ format: canvasFormat }] },
    primitive: { topology: "triangle-list" },
  });
  presentUniformBuf = device.createBuffer({ size: 16, usage: GPUBufferUsage.UNIFORM | GPUBufferUsage.COPY_DST });
}

function t(key) {
  if (!descriptor || !key) return key || "";
  const locs = descriptor.localizations || {};
  const defLang = descriptor.manifest.defaultLanguage || "en";
  return (locs[currentLang] && locs[currentLang][key]) || (locs[defLang] && locs[defLang][key]) || key;
}

function defaultValueOf(param) {
  if (param.type === "color") return Array.isArray(param.default) ? param.default.slice(0, 4) : [1, 1, 1, 1];
  if (param.type === "point") return Array.isArray(param.default) ? param.default.slice(0, 2) : [0.5, 0.5];
  if (param.type === "curve") return Array.isArray(param.default) ? param.default.map((p) => p.slice()) : [[0, 0], [1, 1]];
  return param.default;
}

function isCompatibleSavedValue(param, val) {
  if (val === undefined || val === null) return false;
  if (param.type === "number" || param.type === "integer") {
    return typeof val === "number" && Number.isFinite(val)
      && (param.min == null || val >= param.min) && (param.max == null || val <= param.max);
  }
  if (param.type === "boolean") return typeof val === "boolean";
  if (param.type === "choice") return (param.options || []).some((o) => o.value === val);
  if (param.type === "color") return Array.isArray(val) && val.length >= 4 && val.slice(0, 4).every(Number.isFinite);
  if (param.type === "point") return Array.isArray(val) && val.length >= 2 && val.slice(0, 2).every(Number.isFinite);
  if (param.type === "curve") return Array.isArray(val);
  return true;
}

// 严格按 G4 规范：param.control.visibleWhen = { parameter: "<choiceId>", values: [...] }
function isParamVisible(param) {
  const cond = param.control?.visibleWhen;
  if (!cond) return true;
  const check = (c) => {
    const cur = paramValues[c.parameter];
    if (Array.isArray(c.values)) return c.values.includes(cur);
    return true;
  };
  return Array.isArray(cond) ? cond.every(check) : check(cond);
}

function isParamAtDefault(p) {
  const cur = paramValues[p.id];
  const def = defaultValueOf(p);
  if (p.type === "material" && p.kind === "image") return !userPhotoFiles[p.id];
  if (Array.isArray(def) && Array.isArray(cur)) {
    return def.length === cur.length && def.every((v, i) => Math.abs(Number(v) - Number(cur[i])) < 1e-4);
  }
  if (typeof def === "number" && typeof cur === "number") return Math.abs(def - cur) < 1e-6;
  return cur === def;
}

function updateResetButtonState() {
  const params = descriptor?.manifest?.parameters || [];
  const modified = params.some((p) => p.control && !isParamAtDefault(p));
  const busy = !descriptor || isReloading || resettingParams;
  $("paramsPanel").inert = busy;
  $("resetBtn").disabled = busy || (!modified && !pendingPhotoChanges.size);
  $("copyParamsBtn").disabled = busy || pendingPhotoChanges.size > 0;
}

function setRangeTrackFill(inp) {
  const min = Number(inp.min), max = Number(inp.max), val = Number(inp.value);
  const pct = max > min ? ((val - min) / (max - min)) * 100 : 0;
  inp.style.setProperty("--pct", `${Math.max(0, Math.min(100, pct))}%`);
}

function buildParamsUI() {
  const panel = $("paramsPanel");
  panel.innerHTML = "";
  const params = descriptor.manifest.parameters || [];
  const exportsPhotos = params.some((p) => p.type === "material" && p.kind === "image" && p.control && userPhotoFiles[p.id]);
  $("copyParamsBtn").textContent = exportsPhotos ? "导出参数和叠加图" : "复制参数";
  $("copyParamsBtn").title = exportsPhotos ? "下载含所选叠加图的 params.json，供配方打包" : "复制当前参数 JSON，供配方打包";
  let lastGroup = null;
  for (const p of params) {
    if (!p.control) continue;
    if (!isParamVisible(p)) continue;
    const grp = p.control.group || null;
    if (grp && grp !== lastGroup) {
      const gt = document.createElement("div");
      gt.className = "group-title";
      gt.textContent = t(grp);
      panel.appendChild(gt);
      lastGroup = grp;
    }
    const wrap = document.createElement("div");
    wrap.className = "ctrl";
    const row = document.createElement("div");
    row.className = "ctrl-row";
    const lbl = document.createElement("label");
    lbl.textContent = t(p.control.title || p.id);
    const valSpan = document.createElement("span");
    valSpan.className = "val";
    row.append(lbl, valSpan);
    wrap.appendChild(row);

    const unit = p.unit ? ` ${p.unit}` : "";
    if (p.type === "number" || p.type === "integer") {
      const step = p.step ?? (p.type === "integer" ? 1 : 0.01);
      const decimals = p.type === "integer" ? 0 : Math.min(4, (String(step).split(".")[1] || "").length || 2);
      const inp = document.createElement("input");
      inp.type = "range";
      inp.min = p.min ?? 0;
      inp.max = p.max ?? 1;
      inp.step = step;
      inp.value = paramValues[p.id];
      const fmt = (v) => Number(v).toFixed(decimals) + unit;
      valSpan.textContent = fmt(inp.value);
      setRangeTrackFill(inp);
      const resetSingle = () => {
        const dv = defaultValueOf(p);
        paramValues[p.id] = dv;
        inp.value = dv;
        valSpan.textContent = fmt(dv);
        setRangeTrackFill(inp);
        updateResetButtonState();
        scheduleRender();
      };
      lbl.classList.add("resettable");
      lbl.title = "双击恢复默认值";
      lbl.ondblclick = resetSingle;
      inp.ondblclick = resetSingle;
      inp.addEventListener("pointerdown", () => wrap.classList.add("dragging"));
      inp.addEventListener("pointerup", () => wrap.classList.remove("dragging"));
      inp.addEventListener("pointercancel", () => wrap.classList.remove("dragging"));
      inp.addEventListener("input", () => {
        paramValues[p.id] = p.type === "integer" ? Math.round(Number(inp.value)) : Number(inp.value);
        valSpan.textContent = fmt(paramValues[p.id]);
        setRangeTrackFill(inp);
        updateResetButtonState();
        scheduleRender();
      });
      wrap.appendChild(inp);
    } else if (p.type === "boolean") {
      valSpan.remove();
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "toggle" + (paramValues[p.id] ? " on" : "");
      btn.setAttribute("role", "switch");
      btn.setAttribute("aria-checked", String(Boolean(paramValues[p.id])));
      row.appendChild(btn);
      btn.addEventListener("click", () => {
        paramValues[p.id] = !paramValues[p.id];
        buildParamsUI();
        scheduleRender();
      });
    } else if (p.type === "choice") {
      valSpan.remove();
      const opts = p.options || [];
      if (opts.length > 0 && opts.length <= 4) {
        const seg = document.createElement("div");
        seg.className = "choice-seg";
        for (const opt of opts) {
          const b = document.createElement("button");
          b.type = "button";
          b.textContent = t(opt.title || opt.value);
          if (opt.value === paramValues[p.id]) b.classList.add("active");
          b.addEventListener("click", () => {
            if (paramValues[p.id] === opt.value) return;
            paramValues[p.id] = opt.value;
            buildParamsUI();
            scheduleRender();
          });
          seg.appendChild(b);
        }
        wrap.appendChild(seg);
      } else {
        const sel = document.createElement("select");
        for (const opt of opts) {
          const o = document.createElement("option");
          o.value = opt.value;
          o.textContent = t(opt.title || opt.value);
          if (opt.value === paramValues[p.id]) o.selected = true;
          sel.appendChild(o);
        }
        sel.addEventListener("change", () => {
          paramValues[p.id] = sel.value;
          buildParamsUI();
          scheduleRender();
        });
        wrap.appendChild(sel);
      }
    } else if (p.type === "color") {
      valSpan.remove();
      const hex = rec2020ToHex(paramValues[p.id]);
      const field = document.createElement("label");
      field.className = "color-field";
      const code = document.createElement("span");
      code.className = "val";
      code.textContent = hex;
      const swatch = document.createElement("span");
      swatch.className = "color-swatch";
      swatch.style.backgroundColor = hex;
      const inp = document.createElement("input");
      inp.type = "color";
      inp.value = hex;
      swatch.appendChild(inp);
      field.append(code, swatch);
      row.appendChild(field);
      lbl.classList.add("resettable");
      lbl.title = "双击恢复默认颜色";
      lbl.ondblclick = () => {
        paramValues[p.id] = defaultValueOf(p);
        const dh = rec2020ToHex(paramValues[p.id]);
        inp.value = dh;
        code.textContent = dh;
        swatch.style.backgroundColor = dh;
        updateResetButtonState();
        scheduleRender();
      };
      inp.addEventListener("input", () => {
        paramValues[p.id] = srgbHexToRec2020(inp.value, paramValues[p.id][3] ?? 1.0);
        code.textContent = inp.value;
        swatch.style.backgroundColor = inp.value;
        updateResetButtonState();
        scheduleRender();
      });
    } else if (p.type === "point") {
      const [px, py] = paramValues[p.id];
      valSpan.textContent = `(${px.toFixed(2)}, ${py.toFixed(2)})`;
      for (const [axis, idx] of [["X", 0], ["Y", 1]]) {
        const s = document.createElement("input");
        s.type = "range"; s.min = 0; s.max = 1; s.step = 0.005; s.value = paramValues[p.id][idx];
        s.title = axis;
        setRangeTrackFill(s);
        s.addEventListener("input", () => {
          paramValues[p.id][idx] = Number(s.value);
          valSpan.textContent = `(${paramValues[p.id][0].toFixed(2)}, ${paramValues[p.id][1].toFixed(2)})`;
          setRangeTrackFill(s);
          updateResetButtonState();
          scheduleRender();
        });
        wrap.appendChild(s);
      }
    } else if (p.type === "material" && p.kind === "image") {
      const btnRow = document.createElement("div");
      btnRow.style.display = "flex"; btnRow.style.gap = "6px";
      const pick = document.createElement("button");
      pick.textContent = userPhotoFiles[p.id] ? "更换照片" : "选择叠加图";
      const clr = document.createElement("button");
      clr.className = "ghost";
      clr.textContent = "清除";
      const changing = pendingPhotoChanges.has(p.id);
      clr.disabled = !userPhotoFiles[p.id] && !changing;
      valSpan.textContent = changing ? "处理中" : userPhotoFiles[p.id] ? "已选" : "未选";
      pick.onclick = () => {
        const whenOpened = photoRevision;
        const fi = document.createElement("input");
        fi.type = "file"; fi.accept = "image/jpeg,image/png,image/webp";
        fi.onchange = () => {
          if (fi.files[0] && whenOpened === photoRevision) changeOverlayPhoto(p, fi.files[0]);
        };
        fi.click();
      };
      clr.onclick = () => changeOverlayPhoto(p, null);
      btnRow.append(pick, clr);
      wrap.appendChild(btnRow);
    } else {
      valSpan.textContent = `(${p.type} 暂用默认值)`;
    }

    if (p.control.description) {
      const d = document.createElement("div");
      d.className = "desc";
      d.textContent = t(p.control.description);
      wrap.appendChild(d);
    }
    panel.appendChild(wrap);
  }
  if (!panel.children.length) {
    panel.innerHTML = `<div class="desc">该节点没有公开控件参数。</div>`;
  }
  updateResetButtonState();
}

async function changeOverlayPhoto(spec, file) {
  if (isReloading || resettingParams) return;
  const revision = ++photoRevision;
  pendingPhotoChanges.set(spec.id, revision);
  const isCurrent = () => pendingPhotoChanges.get(spec.id) === revision;
  setCoverButtonsDisabled(true);
  buildParamsUI();
  let selected;
  try {
    if (file) selected = await prepareOverlayPhoto(file, spec, isCurrent);
    if (!isCurrent()) return;
    await waitIdle();
    if (!isCurrent()) return;
    userPhotoFiles[spec.id]?.tex16f.destroy();
    if (selected) userPhotoFiles[spec.id] = selected;
    else delete userPhotoFiles[spec.id];
    selected = null;
  } catch (err) {
    if (isCurrent()) log("err", `叠加图未选用：${err.message}`);
  } finally {
    selected?.tex16f.destroy();
    if (isCurrent()) {
      pendingPhotoChanges.delete(spec.id);
      buildParamsUI();
      scheduleRender();
    }
  }
}

async function prepareOverlayPhoto(file, spec, isCurrent) {
  const maxBytes = 64 * 1024 * 1024;
  if (file.size > maxBytes) throw new Error("单张图片不能超过 64 MiB");
  const original = await createImageBitmap(file, { imageOrientation: "from-image" });
  let blob;
  try {
    if (!isCurrent()) return;
    const { width, height } = original;
    if (Math.max(width, height) > Math.min(8192, device.limits.maxTextureDimension2D) || width * height > 50000000) {
      throw new Error("图片超过可用纹理尺寸或 5000 万像素");
    }
    const canvas = new OffscreenCanvas(width, height);
    const ctx = canvas.getContext("2d", { colorSpace: "srgb" });
    ctx.drawImage(original, 0, 0);
    const formats = [["image/png", [".png"]], ["image/webp", [".webp"]], ["image/jpeg", [".jpg", ".jpeg"]]];
    for (const [type, suffixes] of formats) {
      if (!suffixes.some((ext) => spec.accept.includes(ext))) continue;
      if (type === "image/jpeg") {
        const pixels = ctx.getImageData(0, 0, width, height).data;
        for (let i = 3; i < pixels.length; i += 4) {
          if (pixels[i] !== 255) throw new Error("此节点可用的编码无法保留透明像素，请选择不透明图片");
        }
      }
      const encoded = await canvas.convertToBlob({ type, quality: 0.97 });
      if (!isCurrent()) return;
      if (encoded.type === type && encoded.size <= maxBytes) { blob = encoded; break; }
    }
    if (!blob) throw new Error("浏览器无法用节点接受的格式在 64 MiB 内编码此图");
  } finally {
    original.close();
  }
  const image = await createImageBitmap(blob);
  try {
    if (!isCurrent()) return;
    return { tex16f: await uploadImageAsRgba16f(image), blob };
  } finally {
    image.close();
  }
}

async function uploadImageAsRgba16f(source) {
  const w = source.width, h = source.height;
  const c = new OffscreenCanvas(w, h);
  const ctx = c.getContext("2d");
  ctx.drawImage(source, 0, 0);
  const img = ctx.getImageData(0, 0, w, h).data;
  const f32 = new Float32Array(w * h * 4);
  for (let i = 0; i < w * h; i++) {
    const r = srgbToLinear(img[i * 4] / 255);
    const g = srgbToLinear(img[i * 4 + 1] / 255);
    const b = srgbToLinear(img[i * 4 + 2] / 255);
    const a = img[i * 4 + 3] / 255;
    f32[i * 4] = (0.627403895935 * r + 0.329283038378 * g + 0.043313065687 * b) * a;
    f32[i * 4 + 1] = (0.069097289358 * r + 0.919540395075 * g + 0.011362315567 * b) * a;
    f32[i * 4 + 2] = (0.016391438875 * r + 0.088013307877 * g + 0.895595253248 * b) * a;
    f32[i * 4 + 3] = a;
  }
  const f16 = f32ArrayToF16(f32);
  const tex = device.createTexture({ size: [w, h, 1], format: "rgba16float", usage: GPUTextureUsage.TEXTURE_BINDING | GPUTextureUsage.COPY_DST });
  device.queue.writeTexture({ texture: tex }, f16, { bytesPerRow: w * 8, rowsPerImage: h }, [w, h, 1]);
  return tex;
}

async function setInputImage(source, { closeBitmap = false } = {}) {
  try {
    await waitIdle();
    const w = source.width, h = source.height;
    const maxDim = device.limits.maxTextureDimension2D;
    if (w > maxDim || h > maxDim) {
      throw new Error(`测试图尺寸 ${w}×${h} 超过当前 WebGPU 纹理上限 ${maxDim}`);
    }
    const tmpTex = device.createTexture({
      size: [w, h, 1],
      format: "rgba8unorm",
      usage: GPUTextureUsage.TEXTURE_BINDING | GPUTextureUsage.COPY_DST | GPUTextureUsage.RENDER_ATTACHMENT,
    });
    device.queue.copyExternalImageToTexture({ source }, { texture: tmpTex }, [w, h]);
    const nextInput = device.createTexture({
      size: [w, h, 1],
      format: "rgba32float",
      usage: GPUTextureUsage.STORAGE_BINDING | GPUTextureUsage.TEXTURE_BINDING | GPUTextureUsage.COPY_SRC,
    });
    const enc = device.createCommandEncoder();
    const bg = device.createBindGroup({
      layout: ingestPipeline.getBindGroupLayout(0),
      entries: [{ binding: 0, resource: tmpTex.createView() }, { binding: 1, resource: nextInput.createView() }],
    });
    const pass = enc.beginComputePass();
    pass.setPipeline(ingestPipeline);
    pass.setBindGroup(0, bg);
    pass.dispatchWorkgroups(Math.ceil(w / 8), Math.ceil(h / 8), 1);
    pass.end();
    device.queue.submit([enc.finish()]);
    await device.queue.onSubmittedWorkDone();
    tmpTex.destroy();

    const prevInput = inputTex;
    if (outputTex && outputTex === prevInput) outputTex = null;
    if (prevInput) prevInput.destroy();
    inputTex = nextInput;
    inputW = w;
    inputH = h;
    zoomScale = null;
    panX = 0;
    panY = 0;
    $("dimLabel").textContent = `${inputW} × ${inputH}`;
    scheduleRender();
  } finally {
    if (closeBitmap && typeof source.close === "function") source.close();
  }
}

async function compileAllShaders() {
  compiledPrograms.clear();
  pipelineCache.clear();
  const abi = descriptor.abiWgsl;
  const abiLines = descriptor.abiLineCount;
  let errorCount = 0;

  for (const [name, prog] of Object.entries(descriptor.manifest.programs || {})) {
    if (prog.type !== "wgsl") continue;
    const raw = descriptor.shaders[name];
    if (raw == null) {
      compiledPrograms.set(name, { name, error: `缺少着色器文件 shaders/${name}.wgsl` });
      log("err", `[${name}] 缺少 shaders/${name}.wgsl`);
      errorCount++;
      continue;
    }
    const full = abi + "\n" + raw;
    const mod = device.createShaderModule({ label: name, code: full });
    const info = await mod.getCompilationInfo();
    const errs = info.messages.filter((m) => m.type === "error");
    const warns = info.messages.filter((m) => m.type === "warning");
    for (const w of warns) {
      const ln = w.lineNum > abiLines ? `shaders/${name}.wgsl:${w.lineNum - abiLines}` : `g4-abi-1.wgsl:${w.lineNum}`;
      log("warn", `[${name}] ${ln}:${w.linePos} ${w.message}`);
    }
    if (errs.length) {
      const msgs = errs.map((e) => {
        const ln = e.lineNum > abiLines ? `shaders/${name}.wgsl:${e.lineNum - abiLines}` : `g4-abi-1.wgsl:${e.lineNum}`;
        return `${ln}:${e.linePos} ${e.message}`;
      });
      compiledPrograms.set(name, { name, error: msgs.join("\n") });
      for (const m of msgs) log("err", `[${name}] WGSL 编译失败: ${m}`);
      errorCount++;
    } else {
      const entry = prog.entry || name;
      const wg = parseWorkgroupSize(raw, entry);
      compiledPrograms.set(name, { name, module: mod, workgroupSize: wg, entry });
      log("ok", `[${name}] WGSL 编译通过 (workgroup ${wg.join("×")})`);
    }
  }
  return errorCount === 0;
}

function collectDynamicOutputs(plan) {
  const names = new Set();
  const progs = descriptor.manifest.programs || {};
  if (plan.advance?.program && progs[plan.advance.program]) {
    for (const o of progs[plan.advance.program].outputs || []) names.add(o);
  }
  for (const s of plan.steps || []) {
    const p = progs[s.program];
    if (p && p.type === "wasm") {
      for (const o of p.outputs || []) names.add(o);
    }
  }
  return names;
}

function encodeParamFloats(paramNames, preparedMap, dynamicOutputs, notes) {
  const paramSpecs = new Map((descriptor.manifest.parameters || []).map((p) => [p.id, p]));
  const out = [];
  for (const name of paramNames || []) {
    if (preparedMap.has(name)) {
      out.push(preparedMap.get(name));
      continue;
    }
    const spec = paramSpecs.get(name);
    if (!spec) {
      // advance / analyze 输出在 MVP 静态预览中补 0.0 占位，确保后续参数下标不错位
      out.push(0.0);
      if (notes && dynamicOutputs?.has(name)) {
        notes.add(`动态输出参数 ${name} 在 MVP 静态预览中使用 0.0 占位`);
      }
      continue;
    }
    const val = paramValues[name];
    if (spec.type === "number" || spec.type === "integer") out.push(Number(val));
    else if (spec.type === "boolean") out.push(val ? 1.0 : 0.0);
    else if (spec.type === "choice") {
      const opt = (spec.options || []).find((o) => o.value === val);
      out.push(opt ? Number(opt.code) : 0.0);
    } else if (spec.type === "color") {
      out.push(val[0] ?? 0, val[1] ?? 0, val[2] ?? 0, val[3] ?? 1);
    } else if (spec.type === "point") {
      out.push(val[0] ?? 0.5, val[1] ?? 0.5);
    } else if (spec.type === "curve") {
      const pts = Array.isArray(val) ? val.slice(0, 16) : [];
      out.push(pts.length);
      for (let i = 0; i < 16; i++) out.push(pts[i]?.[0] ?? 0, pts[i]?.[1] ?? 0);
    } else if (spec.type === "material" && spec.runWhenUnselected) {
      out.push(userPhotoFiles[name] ? 1.0 : 0.0);
    }
  }
  const len = Math.max(4, out.length);
  const arr = new Float32Array(len);
  for (let i = 0; i < out.length; i++) arr[i] = out[i];
  return arr;
}

function maxOutputDim() {
  return Math.min(16384, device?.limits?.maxTextureDimension2D || 8192);
}

// prepare 阶段专用帧：规范要求只有 inputSize 与 maximumOutputSize 有效，其余为 0
function makePrepareFrameBytes(inW, inH) {
  const buf = new ArrayBuffer(64);
  const f32 = new Float32Array(buf);
  const maxD = maxOutputDim();
  f32[0] = inW; f32[1] = inH;
  f32[6] = maxD; f32[7] = maxD;
  return buf;
}

function makeStepFrameBytes(inW, inH, outW, outH, substep = 0) {
  const buf = new ArrayBuffer(64);
  const f32 = new Float32Array(buf);
  const u32 = new Uint32Array(buf);
  const maxD = maxOutputDim();
  f32[0] = inW; f32[1] = inH;
  f32[2] = outW; f32[3] = outH;
  f32[4] = 0; f32[5] = 0;
  f32[6] = maxD; f32[7] = maxD;
  f32[8] = 0; f32[9] = 1 / 30; f32[10] = 0;
  u32[11] = substep;
  u32[12] = 0;
  u32[13] = 1;
  f32[14] = outW; f32[15] = outH;
  return buf;
}

async function runWasmPrepare(plan, inW, inH) {
  const prepared = new Map();
  if (!plan.prepare) return prepared;
  const prog = descriptor.manifest.programs[plan.prepare.program];
  if (!prog || prog.type !== "wasm") throw new Error(`prepare 程序无效：${plan.prepare.program}`);
  let mod = wasmCache.get(prog.file);
  if (!mod) {
    const resp = await fetch("/wasm-prepare/" + encodeURIComponent(prog.file));
    if (!resp.ok) throw new Error(`读取 WASM 失败（${prog.file}）：${await resp.text()}`);
    mod = await WebAssembly.compile(await resp.arrayBuffer());
    wasmCache.set(prog.file, mod);
  }
  const frame = makePrepareFrameBytes(inW, inH);
  const params = encodeParamFloats(prog.parameters || [], prepared, null, null);
  const outNames = prog.outputs || [];
  const worker = new Worker("/wasm-prepare-worker.js");
  let timeout;
  try {
    const outputs = await new Promise((resolve, reject) => {
      timeout = setTimeout(() => reject(new Error("WASM prepare 超过预览执行时限（2 秒）")), 2000);
      worker.onmessage = ({ data }) => {
        if (data.error !== undefined) reject(new Error(data.error));
        else resolve(data.outputs);
      };
      worker.onerror = ({ message }) => reject(new Error(message || "WASM 预览执行失败"));
      worker.onmessageerror = () => reject(new Error("WASM 预览结果无法读取"));
      worker.postMessage({ mod, frame, params, outNames });
    });
    for (let i = 0; i < outNames.length; i++) {
      prepared.set(outNames[i], outputs[i]);
    }
    return prepared;
  } finally {
    clearTimeout(timeout);
    worker.terminate();
  }
}

function resolveStrictInt(val, prepared, minVal, maxVal, label) {
  let num;
  if (typeof val === "number") num = val;
  else if (typeof val === "string" && prepared.has(val)) num = prepared.get(val);
  else throw new Error(`${label} 引用了未知数值：${val}`);
  if (!Number.isFinite(num) || !Number.isInteger(num) || num < minVal || num > maxVal) {
    throw new Error(`${label} 值无效（${num}，允许整数范围 ${minVal}…${maxVal}）`);
  }
  return num;
}

async function resolveMaterialResource(spec, prepared) {
  let ref = spec.default;
  if (ref === "unselected") {
    if (userPhotoFiles[spec.id]?.tex16f) return { type: "tex2d-filter", resource: userPhotoFiles[spec.id].tex16f };
    return { type: "tex2d-filter", resource: zeroTex16f };
  }
  if (ref && typeof ref === "object" && Array.isArray(ref.items)) {
    let rawIdx;
    if (prepared.has(ref.index)) rawIdx = prepared.get(ref.index);
    else {
      const idxSpec = (descriptor.manifest.parameters || []).find((p) => p.id === ref.index);
      if (idxSpec?.type === "choice") {
        const opt = (idxSpec.options || []).find((o) => o.value === paramValues[ref.index]);
        rawIdx = opt ? Number(opt.code) : -1;
      } else {
        rawIdx = Number(paramValues[ref.index]);
      }
    }
    if (!Number.isInteger(rawIdx) || rawIdx < 0 || rawIdx >= ref.items.length) {
      throw new Error(`索引材料 ${spec.id} 下标越界：${rawIdx}（候选数 ${ref.items.length}）`);
    }
    ref = ref.items[rawIdx];
  }
  const path = typeof ref === "string" ? ref : ref?.path;
  const layout = typeof ref === "object" ? ref?.layout : null;
  if (!path) throw new Error(`材料 ${spec.id} 缺少路径`);
  const key = `${spec.kind}|${path}|${layout || ""}`;
  if (materialCache.has(key)) return materialCache.get(key);

  let item;
  if (spec.kind === "buffer") {
    const resp = await fetch("/asset/" + encodeURIComponent(path));
    if (!resp.ok) throw new Error(`加载材料失败：${path}`);
    const rawBytes = new Uint8Array(await resp.arrayBuffer());
    if (rawBytes.byteLength % 4 !== 0) throw new Error(`buffer 材料长度须为 4 的倍数：${path}`);
    const padded = Math.max(16, rawBytes.byteLength);
    const staged = new Uint8Array(padded);
    staged.set(rawBytes);
    const buf = device.createBuffer({ size: padded, usage: GPUBufferUsage.STORAGE | GPUBufferUsage.COPY_DST });
    device.queue.writeBuffer(buf, 0, staged);
    item = { type: "buffer", resource: buf };
  } else if (spec.kind === "image") {
    const resp = await fetch("/asset/" + encodeURIComponent(path));
    if (!resp.ok) throw new Error(`加载图像材料失败：${path}`);
    const bmp = await createImageBitmap(await resp.blob());
    let tex;
    try {
      tex = await uploadImageAsRgba16f(bmp);
    } finally {
      bmp.close();
    }
    item = { type: "tex2d-filter", resource: tex };
  } else if (spec.kind === "numericImage") {
    const resp = await fetch("/decode/numeric-png?path=" + encodeURIComponent(path));
    if (!resp.ok) throw new Error(`解码 numericImage 失败：${await resp.text()}`);
    const w = Number(resp.headers.get("X-Width"));
    const h = Number(resp.headers.get("X-Height"));
    const f32 = new Float32Array(await resp.arrayBuffer());
    const tex = device.createTexture({ size: [w, h, 1], format: "rgba32float", usage: GPUTextureUsage.TEXTURE_BINDING | GPUTextureUsage.COPY_DST });
    device.queue.writeTexture({ texture: tex }, f32, { bytesPerRow: w * 16, rowsPerImage: h }, [w, h, 1]);
    item = { type: "tex2d-unfilter", resource: tex };
  } else if (spec.kind === "lut3d") {
    let size, f32;
    if (path.toLowerCase().endsWith(".cube")) {
      const resp = await fetch("/asset/" + encodeURIComponent(path));
      if (!resp.ok) throw new Error(`加载 .cube 失败：${path}`);
      ({ size, f32 } = parseCubeLut(await resp.text()));
    } else {
      const resp = await fetch(`/decode/png-lut?path=${encodeURIComponent(path)}&layout=${encodeURIComponent(layout || "")}`);
      if (!resp.ok) throw new Error(`解码 PNG LUT 失败：${await resp.text()}`);
      size = Number(resp.headers.get("X-Lut-Size"));
      f32 = new Float32Array(await resp.arrayBuffer());
    }
    const f16 = f32ArrayToF16(f32, { rejectNonFinite: true });
    const tex = device.createTexture({
      size: [size, size, size],
      dimension: "3d",
      format: "rgba16float",
      usage: GPUTextureUsage.TEXTURE_BINDING | GPUTextureUsage.COPY_DST,
    });
    device.queue.writeTexture({ texture: tex }, f16, { bytesPerRow: size * 8, rowsPerImage: size }, [size, size, size]);
    item = { type: "tex3d-filter", resource: tex };
  } else {
    throw new Error(`暂不支持的材料类型：${spec.kind}`);
  }
  materialCache.set(key, item);
  return item;
}

function previewData(semantic, notes) {
  const ab = new ArrayBuffer(DATA_FIXED_BYTES[semantic] || 0);
  const u32 = new Uint32Array(ab);
  const f32 = new Float32Array(ab);
  if (semantic === "image.inputDomain") {
    u32[0] = 1; u32[1] = 0;
  } else if (semantic === "image.headroom") {
    u32[0] = 1; f32[1] = 1.0;
  } else if (semantic === "image.presentation") {
    u32[0] = 1; f32[2] = 0.0; f32[3] = 1.0;
  } else if (semantic === "capture.source") {
    u32[0] = 1; u32[1] = 1; u32[2] = 1; f32[4] = 1.0;
  } else if (semantic === "capture.random") {
    u32[0] = 1; f32[4] = 0.37; f32[5] = 0.73; f32[6] = 0.19; f32[7] = 0.83;
    notes.add("capture.random 使用桌面预览固定样值");
  } else if (semantic === "capture.datetime") {
    notes.add("capture.datetime 使用电脑当前时间");
    const d = new Date();
    const sec = Math.floor(d.getTime() / 1000);
    const i32 = new Int32Array(ab);
    u32[0] = 1; u32[1] = 3; i32[2] = -d.getTimezoneOffset() * 60;
    u32[4] = sec >>> 0; i32[5] = Math.floor(sec / 4294967296);
    i32[7] = d.getFullYear(); u32[8] = d.getMonth() + 1; u32[9] = d.getDate();
    u32[10] = d.getHours(); u32[11] = d.getMinutes(); u32[12] = d.getSeconds();
    u32[13] = d.getDay() === 0 ? 7 : d.getDay();
  } else if (semantic === "recipe.input") {
    u32[0] = 1; f32[8] = 1; f32[13] = 1;
  } else {
    return null;
  }
  return ab;
}

function makeDataBinding(semantic, payload) {
  const ab = payload ?? new ArrayBuffer(DATA_FIXED_BYTES[semantic]);
  const buf = device.createBuffer({ size: ab.byteLength, usage: GPUBufferUsage.STORAGE | GPUBufferUsage.COPY_DST });
  device.queue.writeBuffer(buf, 0, ab);
  let tex = null;
  if (semantic === "recipe.input") {
    tex = { texture: payload ? inputTex : zeroTex2d, filterable: false };
  } else if (TEXTURED_SEMANTICS.has(semantic)) {
    tex = { texture: zeroTex16f, filterable: true };
  }
  return { buf, tex };
}

function findAdvanceOrAnalyzeBufferBytes(refName, plan) {
  const [prefix, bufName] = refName.split(".");
  const progs = descriptor.manifest.programs || {};
  const candidates = [];
  if (prefix === "advance" && plan.advance?.program && progs[plan.advance.program]) {
    candidates.push(progs[plan.advance.program]);
  } else if (prefix === "analyze") {
    for (const s of plan.steps || []) {
      if (progs[s.program]?.type === "wasm") candidates.push(progs[s.program]);
    }
  }
  for (const p of candidates) {
    for (const b of p.buffers || []) {
      if (b.id === bufName) {
        const limit = b.maximumBytes;
        if (!Number.isInteger(limit) || limit < 16 || limit > (16 << 20) || limit % 16 !== 0) {
          throw new Error(`${refName}.maximumBytes 须为 16 字节至 16 MiB 之间的 16 的倍数`);
        }
        return 16 + limit;
      }
    }
  }
  throw new Error(`找不到动态缓冲声明：${refName}`);
}

function getOrCreateComputePipeline(progInfo, outFormat, imageSlots, materialSlots, dataSlots) {
  const key = [
    progInfo.name, progInfo.entry, outFormat,
    imageSlots.map((s) => s.filterable ? "F" : "U").join(","),
    materialSlots.map((m) => m.type).join(","),
    dataSlots.map((d) => d.tex ? (d.tex.filterable ? "TF" : "TU") : "B").join(","),
  ].join("|");
  if (pipelineCache.has(key)) return pipelineCache.get(key);

  const g0 = device.createBindGroupLayout({
    entries: [
      { binding: 0, visibility: GPUShaderStage.COMPUTE, buffer: { type: "uniform" } },
      { binding: 1, visibility: GPUShaderStage.COMPUTE, buffer: { type: "read-only-storage" } },
      { binding: 2, visibility: GPUShaderStage.COMPUTE, storageTexture: { access: "write-only", format: outFormat } },
      { binding: 3, visibility: GPUShaderStage.COMPUTE, sampler: { type: "non-filtering" } },
      { binding: 4, visibility: GPUShaderStage.COMPUTE, sampler: { type: "filtering" } },
    ],
  });
  const g1Entries = [{ binding: 0, visibility: GPUShaderStage.COMPUTE, buffer: { type: "read-only-storage" } }];
  imageSlots.forEach((s, idx) => {
    g1Entries.push({
      binding: idx + 1, visibility: GPUShaderStage.COMPUTE,
      texture: { sampleType: s.filterable ? "float" : "unfilterable-float", viewDimension: "2d" },
    });
  });
  const g1 = device.createBindGroupLayout({ entries: g1Entries });

  const g2Entries = [];
  materialSlots.forEach((m, idx) => {
    if (m.type === "buffer") {
      g2Entries.push({ binding: idx, visibility: GPUShaderStage.COMPUTE, buffer: { type: "read-only-storage" } });
    } else if (m.type === "tex3d-filter") {
      g2Entries.push({ binding: idx, visibility: GPUShaderStage.COMPUTE, texture: { sampleType: "float", viewDimension: "3d" } });
    } else if (m.type === "tex2d-filter") {
      g2Entries.push({ binding: idx, visibility: GPUShaderStage.COMPUTE, texture: { sampleType: "float", viewDimension: "2d" } });
    } else {
      g2Entries.push({ binding: idx, visibility: GPUShaderStage.COMPUTE, texture: { sampleType: "unfilterable-float", viewDimension: "2d" } });
    }
  });
  const g2 = device.createBindGroupLayout({ entries: g2Entries });

  const g3Entries = [];
  dataSlots.forEach((d, idx) => {
    g3Entries.push({ binding: idx * 2, visibility: GPUShaderStage.COMPUTE, buffer: { type: "read-only-storage" } });
    if (d.tex) {
      g3Entries.push({
        binding: idx * 2 + 1, visibility: GPUShaderStage.COMPUTE,
        texture: { sampleType: d.tex.filterable ? "float" : "unfilterable-float", viewDimension: "2d" },
      });
    }
  });
  const g3 = device.createBindGroupLayout({ entries: g3Entries });

  const layout = device.createPipelineLayout({ bindGroupLayouts: [g0, g1, g2, g3] });
  const pipeline = device.createComputePipeline({
    layout,
    compute: { module: progInfo.module, entryPoint: progInfo.entry },
  });
  const entry = { pipeline, layouts: [g0, g1, g2, g3] };
  pipelineCache.set(key, entry);
  return entry;
}

function isParamZero(spec, val) {
  if (!spec) return Number(val || 0) === 0;
  if (spec.type === "boolean") return !val;
  if (spec.type === "choice") {
    const opt = (spec.options || []).find((o) => o.value === val);
    return opt ? Number(opt.code) === 0 : false;
  }
  return Number(val || 0) === 0;
}

function resolvePreviewInputs(manifest, variant, paramById, notes) {
  const enabled = new Set(variant.capabilities || []);
  const data = new Map();
  const rejected = [];
  const bypassed = [];
  const ineffective = new Set();
  const zero = (id) => isParamZero(paramById.get(id), paramValues[id]);
  for (const cap of manifest.capabilities || []) {
    const active = enabled.has(cap.alias) && !cap.whenNonzero?.every(zero) && !cap.requiredBy?.every(zero);
    const payload = active ? previewData(cap.semantic, notes) : null;
    data.set(cap.alias, { semantic: cap.semantic, payload });
    // 照片用途的触摸通道就绪，但没有事件。事件只供 advance 读取。
    if (payload || (active && cap.semantic === "touch" && currentVariant === "photo")) continue;
    for (const id of cap.requiredBy || []) ineffective.add(id);
    if (!active) continue;
    notes.add(`电脑未提供 ${cap.semantic}（${cap.missing}）`);
    if (cap.missing === "reject") rejected.push(cap.semantic);
    if (cap.missing === "bypass") bypassed.push(cap.semantic);
  }
  const zeroPass = manifest.passthroughWhenZero?.every((id) => ineffective.has(id) || zero(id));
  return { data, rejected, bypassed, zeroPass };
}

function hasBlockingUnselectedPhoto() {
  for (const p of descriptor.manifest.parameters || []) {
    if (p.type === "material" && p.kind === "image" && p.default === "unselected" && !p.runWhenUnselected && !userPhotoFiles[p.id]) {
      return p;
    }
  }
  return null;
}

function checkColorDomainNotice(notes) {
  const m = descriptor.manifest;
  const cd = m.colorDomain;
  let inputDomain = cd?.input;
  if (!inputDomain && cd?.byParameter && cd?.cases) {
    inputDomain = cd.cases[paramValues[cd.byParameter]]?.input;
  }
  if (inputDomain === "scene") {
    notes.add("此节点期望场景参考（scene）输入；电脑预览直接输入显示参考图，未执行宿主自动参考域桥接");
  } else if ((m.parameters || []).some((p) => p.control?.encodings)) {
    notes.add("此节点含 LUT 编码声明；电脑预览不执行宿主自动参考域桥接，色彩请以 iPhone 实拍为准");
  }
}

function updateNotes(notes) {
  const box = $("stageNote");
  box.innerHTML = "";
  for (const text of notes) {
    const pill = document.createElement("div");
    pill.className = "pill warn";
    pill.textContent = text;
    box.appendChild(pill);
  }
}

async function renderFrame() {
  if (!device || !descriptor || !inputTex || !shadersReady) return;
  const t0 = performance.now();
  const notes = new Set();
  const tempToDestroy = [];
  const bufsToDestroy = [];
  let pushedScopes = false;
  try {
    const m = descriptor.manifest;
    const variant = (m.variants || {})[currentVariant];
    if (!variant) throw new Error(`缺少用途变体：${currentVariant}`);
    const plan = (m.execution || {})[variant.plan];
    if (!plan) throw new Error(`缺少执行计划：${variant.plan}`);

    const paramById = new Map((m.parameters || []).map((p) => [p.id, p]));
    const inputs = resolvePreviewInputs(m, variant, paramById, notes);
    const unselected = hasBlockingUnselectedPhoto();
    if (!unselected && !inputs.zeroPass && inputs.rejected.length) {
      throw new Error(`当前用途缺少 ${inputs.rejected.join("、")}，按 reject 无法生成画面，请在手机上验证。`);
    }
    if (inputs.zeroPass || unselected || inputs.bypassed.length) {
      if (outputTex && outputTex !== inputTex) outputTex.destroy();
      outputTex = inputTex;
      outputW = inputW; outputH = inputH;
      const canExportCover = notes.size === 0;
      if (unselected) notes.add(`未选叠加图（${t(unselected.control?.title || unselected.id)}），按规范直通原图`);
      else if (inputs.zeroPass) notes.add("命中 passthroughWhenZero，当前直通原图");
      else notes.add(`${inputs.bypassed.join("、")} 缺失，按 bypass 显示原图`);
      updateNotes(notes);
      presentToCanvas();
      setStatus("ok", "直通", canExportCover);
      $("perfLabel").textContent = `直通 · ${(performance.now() - t0).toFixed(1)} ms`;
      return;
    }

    checkColorDomainNotice(notes);
    if (plan.advance || Object.keys(plan.history || {}).length) {
      notes.add("电脑只预览单帧：history 从零开始，advance 的输出以零占位");
    }
    const maxD = maxOutputDim();
    const prepared = await runWasmPrepare(plan, inputW, inputH);
    const outW = Array.isArray(plan.outputSize) ? resolveStrictInt(plan.outputSize[0], prepared, 1, maxD, "outputSize[0]") : inputW;
    const outH = Array.isArray(plan.outputSize) ? resolveStrictInt(plan.outputSize[1], prepared, 1, maxD, "outputSize[1]") : inputH;
    outputW = outW; outputH = outH;

    device.pushErrorScope("out-of-memory");
    device.pushErrorScope("validation");
    pushedScopes = true;

    const nextOutput = device.createTexture({
      size: [outW, outH, 1],
      format: "rgba32float",
      usage: GPUTextureUsage.STORAGE_BINDING | GPUTextureUsage.TEXTURE_BINDING | GPUTextureUsage.COPY_SRC,
    });
    if (outputTex && outputTex !== inputTex) outputTex.destroy();
    outputTex = nextOutput;

    const resources = new Map();
    resources.set("input", { texture: inputTex, w: inputW, h: inputH, format: "rgba32float", filterable: false });
    resources.set("output", { texture: outputTex, w: outW, h: outH, format: "rgba32float", filterable: false });

    const createPlane = (spec, label) => {
      const fmt = spec.format || "rgba32float";
      let tw = outW, th = outH;
      if (Array.isArray(spec.size)) {
        tw = resolveStrictInt(spec.size[0], prepared, 1, maxD, `${label}.size[0]`);
        th = resolveStrictInt(spec.size[1], prepared, 1, maxD, `${label}.size[1]`);
      } else if (spec.downscale != null) {
        const ds = resolveStrictInt(spec.downscale, prepared, 1, 64, `${label}.downscale`);
        tw = Math.max(1, Math.ceil(outW / ds));
        th = Math.max(1, Math.ceil(outH / ds));
      }
      const tex = device.createTexture({
        size: [tw, th, 1],
        format: fmt,
        usage: GPUTextureUsage.STORAGE_BINDING | GPUTextureUsage.TEXTURE_BINDING,
      });
      tempToDestroy.push(tex);
      return { texture: tex, w: tw, h: th, format: fmt, filterable: fmt === "rgba16float" };
    };

    for (const [tName, tSpec] of Object.entries(plan.temp || {})) {
      resources.set("temp." + tName, createPlane(tSpec, `temp.${tName}`));
    }
    const historySpecs = plan.history || {};
    for (const [hName, hSpec] of Object.entries(historySpecs)) {
      resources.set("history." + hName, createPlane(hSpec, `history.${hName}`));
    }

    const dynamicOutputs = collectDynamicOutputs(plan);
    const dynamicBuffers = new Map();
    const encoder = device.createCommandEncoder();

    for (const step of plan.steps || []) {
      const progDef = m.programs[step.program];
      if (!progDef || progDef.type !== "wgsl") {
        notes.add(`跳过非 GPU 步骤：${step.program}（MVP 暂未执行照片 WASM analyze）`);
        continue;
      }
      const progInfo = compiledPrograms.get(step.program);
      if (!progInfo || progInfo.error) throw new Error(`程序 ${step.program} 编译未通过`);

      let outRes = resources.get(step.output);
      if (!outRes) throw new Error(`步骤输出不存在：${step.output}`);

      const repeatCount = step.repeat != null ? resolveStrictInt(step.repeat, prepared, 0, 64, `${step.program}.repeat`) : 1;
      if (repeatCount === 0) continue;

      const paramsArr = encodeParamFloats(progDef.parameters || [], prepared, dynamicOutputs, notes);
      const paramsBuf = device.createBuffer({ size: Math.max(16, paramsArr.byteLength), usage: GPUBufferUsage.STORAGE | GPUBufferUsage.COPY_DST });
      device.queue.writeBuffer(paramsBuf, 0, paramsArr);
      bufsToDestroy.push(paramsBuf);

      const materialSlots = [];
      for (const pid of progDef.parameters || []) {
        const spec = paramById.get(pid);
        if (spec && spec.type === "material" && spec.kind !== "font") {
          materialSlots.push(await resolveMaterialResource(spec, prepared));
        }
      }

      const dataSlots = [];
      for (const inp of step.inputs || []) {
        if (inp.startsWith("data.")) {
          const alias = inp.slice(5);
          const cap = inputs.data.get(alias);
          if (!cap || !DATA_FIXED_BYTES[cap.semantic]) throw new Error(`未知的运行数据：${alias}`);
          const db = makeDataBinding(cap.semantic, cap.payload);
          bufsToDestroy.push(db.buf);
          dataSlots.push(db);
        } else if (inp.startsWith("advance.") || inp.startsWith("analyze.")) {
          if (!dynamicBuffers.has(inp)) {
            const size = findAdvanceOrAnalyzeBufferBytes(inp, plan);
            const buf = device.createBuffer({ size, usage: GPUBufferUsage.STORAGE });
            dynamicBuffers.set(inp, buf);
            bufsToDestroy.push(buf);
          }
          notes.add(`输入 ${inp} 在 MVP 静态预览中使用零缓冲占位`);
          dataSlots.push({ buf: dynamicBuffers.get(inp), tex: null });
        }
      }

      for (let rep = 0; rep < repeatCount; rep++) {
        const imageSlots = [];
        let selfFeedbackHistory = false;
        for (const inp of step.inputs || []) {
          if (inp.startsWith("data.") || inp.startsWith("advance.") || inp.startsWith("analyze.")) continue;
          const res = resources.get(inp);
          if (res) {
            imageSlots.push(res);
            if (inp === step.output && inp.startsWith("history.")) selfFeedbackHistory = true;
          } else {
            throw new Error(`步骤 ${step.program} 的图像输入不存在：${inp}`);
          }
        }

        // 若同一步既读又写同一 history，创建独立写入目标避免 WebGPU 同贴图读写冲突
        let writeRes = outRes;
        if (selfFeedbackHistory) {
          const hName = step.output.slice("history.".length);
          writeRes = createPlane(historySpecs[hName], step.output);
        }

        const { pipeline, layouts } = getOrCreateComputePipeline(progInfo, writeRes.format, imageSlots, materialSlots, dataSlots);

        const regionFloats = new Float32Array(Math.max(4, imageSlots.length * 4));
        imageSlots.forEach((s, i) => {
          regionFloats[i * 4] = 0; regionFloats[i * 4 + 1] = 0;
          regionFloats[i * 4 + 2] = s.w; regionFloats[i * 4 + 3] = s.h;
        });
        const regionBuf = device.createBuffer({ size: Math.max(16, regionFloats.byteLength), usage: GPUBufferUsage.STORAGE | GPUBufferUsage.COPY_DST });
        device.queue.writeBuffer(regionBuf, 0, regionFloats);
        bufsToDestroy.push(regionBuf);

        const g1Entries = [{ binding: 0, resource: { buffer: regionBuf } }];
        imageSlots.forEach((s, idx) => g1Entries.push({ binding: idx + 1, resource: s.texture.createView() }));
        const bg1 = device.createBindGroup({ layout: layouts[1], entries: g1Entries });

        const g2Entries = materialSlots.map((mat, idx) => ({
          binding: idx,
          resource: mat.type === "buffer" ? { buffer: mat.resource } : mat.resource.createView(),
        }));
        const bg2 = device.createBindGroup({ layout: layouts[2], entries: g2Entries });

        const g3Entries = [];
        dataSlots.forEach((d, idx) => {
          g3Entries.push({ binding: idx * 2, resource: { buffer: d.buf } });
          if (d.tex) g3Entries.push({ binding: idx * 2 + 1, resource: d.tex.texture.createView() });
        });
        const bg3 = device.createBindGroup({ layout: layouts[3], entries: g3Entries });

        const frameBuf = device.createBuffer({ size: 64, usage: GPUBufferUsage.UNIFORM | GPUBufferUsage.COPY_DST });
        device.queue.writeBuffer(frameBuf, 0, makeStepFrameBytes(inputW, inputH, writeRes.w, writeRes.h, rep));
        bufsToDestroy.push(frameBuf);

        const bg0 = device.createBindGroup({
          layout: layouts[0],
          entries: [
            { binding: 0, resource: { buffer: frameBuf } },
            { binding: 1, resource: { buffer: paramsBuf } },
            { binding: 2, resource: writeRes.texture.createView() },
            { binding: 3, resource: nearestSampler },
            { binding: 4, resource: linearSampler },
          ],
        });

        const pass = encoder.beginComputePass();
        pass.setPipeline(pipeline);
        pass.setBindGroup(0, bg0);
        pass.setBindGroup(1, bg1);
        pass.setBindGroup(2, bg2);
        pass.setBindGroup(3, bg3);
        const [wx, wy] = progInfo.workgroupSize;
        if (step.dispatch === "row") {
          pass.dispatchWorkgroups(Math.ceil(writeRes.h / wx), 1, 1);
        } else {
          pass.dispatchWorkgroups(Math.ceil(writeRes.w / wx), Math.ceil(writeRes.h / wy), 1);
        }
        pass.end();

        if (selfFeedbackHistory) {
          resources.set(step.output, writeRes);
          outRes = writeRes;
        }
      }
    }

    device.queue.submit([encoder.finish()]);
    const valErr = await device.popErrorScope();
    const oomErr = await device.popErrorScope();
    pushedScopes = false;
    await device.queue.onSubmittedWorkDone();

    if (valErr || oomErr) {
      const msg = (valErr || oomErr).message;
      setStatus("err", "GPU 验证失败");
      log("err", `WebGPU 执行错误：${msg}`);
      updateNotes(notes);
      return;
    }

    updateNotes(notes);
    presentToCanvas();
    if (notes.size) setStatus("warn", "近似预览，请上机确认");
    else setStatus("ok", "单帧预览完成", true);
    $("perfLabel").textContent = `${currentVariant} (${variant.plan}) · ${plan.steps.length} 步 · ${(performance.now() - t0).toFixed(1)} ms`;
  } catch (err) {
    if (pushedScopes) {
      await device.popErrorScope().catch(() => {});
      await device.popErrorScope().catch(() => {});
    }
    updateNotes(notes);
    $("perfLabel").textContent = "";
    setStatus("err", "执行失败");
    log("err", `渲染失败: ${err.message || err}`);
  } finally {
    tempToDestroy.forEach((tx) => tx.destroy());
    bufsToDestroy.forEach((b) => b.destroy());
  }
}

function effectiveCompareMode() {
  return holdOriginal ? "original" : compareMode;
}

function setCompareMode(mode) {
  compareMode = mode;
  $("modeEffectBtn").classList.toggle("active", mode === "effect");
  $("modeSplitBtn").classList.toggle("active", mode === "split");
  $("modeOrigBtn").classList.toggle("active", mode === "original");
  presentToCanvas();
}

function presentToCanvas() {
  if (!outputTex || !inputTex) return;
  const canvas = $("gpuCanvas");
  if (canvas.width !== outputW || canvas.height !== outputH) {
    canvas.width = outputW;
    canvas.height = outputH;
  }
  const mode = effectiveCompareMode();
  const modeCode = mode === "original" ? 2 : (mode === "split" ? 1 : 0);
  const uBuf = new ArrayBuffer(16);
  new Float32Array(uBuf, 0, 1)[0] = splitRatio;
  new Uint32Array(uBuf, 4, 1)[0] = modeCode;
  device.queue.writeBuffer(presentUniformBuf, 0, uBuf);

  const bg = device.createBindGroup({
    layout: presentPipeline.getBindGroupLayout(0),
    entries: [
      { binding: 0, resource: inputTex.createView() },
      { binding: 1, resource: outputTex.createView() },
      { binding: 2, resource: { buffer: presentUniformBuf } },
    ],
  });
  const enc = device.createCommandEncoder();
  const pass = enc.beginRenderPass({
    colorAttachments: [{
      view: context.getCurrentTexture().createView(),
      loadOp: "clear", storeOp: "store", clearValue: { r: 0, g: 0, b: 0, a: 1 },
    }],
  });
  pass.setPipeline(presentPipeline);
  pass.setBindGroup(0, bg);
  pass.draw(3);
  pass.end();
  device.queue.submit([enc.finish()]);
  layoutCanvas();
}

function fitScale() {
  const wrap = $("stageWrap");
  if (!outputW || !outputH) return 1;
  const maxW = Math.max(64, wrap.clientWidth - 40);
  const maxH = Math.max(64, wrap.clientHeight - 40);
  return Math.min(maxW / outputW, maxH / outputH, 1);
}

function clampPan(dispW, dispH) {
  const wrap = $("stageWrap");
  const maxX = Math.max(0, (dispW - wrap.clientWidth) / 2 + 48);
  const maxY = Math.max(0, (dispH - wrap.clientHeight) / 2 + 48);
  panX = Math.max(-maxX, Math.min(maxX, panX));
  panY = Math.max(-maxY, Math.min(maxY, panY));
}

function layoutCanvas() {
  const wrap = $("stageWrap");
  const vp = $("viewport");
  const canvas = $("gpuCanvas");
  const line = $("splitLine");
  if (!outputW || !outputH) return;
  const scale = zoomScale == null ? fitScale() : zoomScale;
  const dispW = Math.round(outputW * scale);
  const dispH = Math.round(outputH * scale);
  lastDispW = dispW;
  lastDispH = dispH;
  canvas.style.width = dispW + "px";
  canvas.style.height = dispH + "px";

  const canPan = dispW > wrap.clientWidth || dispH > wrap.clientHeight;
  if (!canPan) { panX = 0; panY = 0; }
  else clampPan(dispW, dispH);
  vp.style.transform = (panX || panY) ? `translate(${Math.round(panX)}px, ${Math.round(panY)}px)` : "";
  wrap.classList.toggle("can-pan", canPan);

  const mode = effectiveCompareMode();
  const isSplit = mode === "split";
  line.hidden = !isSplit;
  if (isSplit) line.style.left = (splitRatio * 100) + "%";
  $("tagOrig").hidden = !(isSplit || mode === "original");
  $("tagFx").hidden = !isSplit;
  $("zoomBtn").textContent = zoomScale == null ? "适应" : `${Math.round(scale * 100)}%`;
}

function setZoom(nextScale) {
  if (nextScale == null) {
    zoomScale = null;
    panX = 0;
    panY = 0;
  } else {
    zoomScale = Math.max(0.25, Math.min(4.0, nextScale));
  }
  layoutCanvas();
}

function scheduleRender() {
  setCoverButtonsDisabled(true);
  renderDirty = true;
  if (isRendering) return;
  isRendering = true;
  requestAnimationFrame(async () => {
    try {
      while (renderDirty) {
        renderDirty = false;
        await renderFrame();
      }
    } finally {
      isRendering = false;
      notifyIdle();
    }
  });
}

function canvasToJpegBlob(canvas, quality) {
  return new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", quality));
}

async function exportCoverJpeg(cw = 640, ch = 480, filename = "cover.jpg", label = "节点封面") {
  const revision = photoRevision;
  await waitIdle();
  if (revision !== photoRevision || $("coverBtn").disabled || isReloading || !outputTex) return;
  const src = $("gpuCanvas");
  // 同一同步帧内切回纯效果模式重绘并立即复制到 2D Canvas，避免 WebGPU swapchain 在 await 后被清空。
  const prevMode = compareMode;
  const prevHold = holdOriginal;
  compareMode = "effect";
  holdOriginal = false;
  presentToCanvas();
  if (!src.width || !src.height) {
    compareMode = prevMode;
    holdOriginal = prevHold;
    log("warn", "画布尚未生成有效画面，无法导出封面。");
    return;
  }

  const out = document.createElement("canvas");
  out.width = cw; out.height = ch;
  const ctx = out.getContext("2d");
  const srcRatio = src.width / src.height;
  const dstRatio = cw / ch;
  let sx = 0, sy = 0, sw = src.width, sh = src.height;
  if (srcRatio > dstRatio) {
    sw = Math.round(src.height * dstRatio);
    sx = Math.round((src.width - sw) / 2);
  } else {
    sh = Math.round(src.width / dstRatio);
    sy = Math.round((src.height - sh) / 2);
  }
  ctx.drawImage(src, sx, sy, sw, sh, 0, 0, cw, ch);
  if (prevMode !== "effect" || prevHold) {
    compareMode = prevMode;
    holdOriginal = prevHold;
    presentToCanvas();
  }

  let blob = null;
  for (const q of [0.92, 0.85, 0.76, 0.65, 0.52]) {
    blob = await canvasToJpegBlob(out, q);
    if (revision !== photoRevision) return;
    if (blob && blob.size <= 512 * 1024) break;
  }
  if (!blob) return;
  if (blob.size > 512 * 1024) {
    log("warn", `${filename} 体积 ${blob.size} bytes 超过 512 KiB 上限，请换图或用工具压缩后再打包。`);
  }
  downloadBlob(blob, filename);
  log("ok", `已导出无 EXIF ${label} ${filename}（${cw}×${ch}，${blob.size} bytes）`);
}

function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

async function copyCurrentParamsJson() {
  if (!descriptor?.manifest || $("copyParamsBtn").disabled) return;
  const revision = photoRevision;
  const params = descriptor.manifest.parameters || [];
  const exported = Object.create(null);
  const photos = [];
  for (const p of params) {
    if (p.type === "material" && p.kind === "image" && p.control && userPhotoFiles[p.id]) {
      photos.push([p.id, userPhotoFiles[p.id].blob]);
    }
    if (p.type === "material") continue;
    exported[p.id] = paramValues[p.id];
  }
  if (photos.length) {
    try {
      if (photos.length > 64) throw new Error("手机最多接受 64 个节点参数");
      if (photos.reduce((sum, [, blob]) => sum + blob.size, 0) > 256 * 1024 * 1024) {
        throw new Error("叠加图合计超过配方的 256 MiB 上限");
      }
      for (const [id, blob] of photos) {
        exported[id] = await new Promise((resolve, reject) => {
          const reader = new FileReader();
          reader.onload = () => resolve(reader.result);
          reader.onerror = () => reject(reader.error);
          reader.readAsDataURL(blob);
        });
        if (photoRevision !== revision) return;
      }
      downloadBlob(new Blob([JSON.stringify(exported)], { type: "application/json" }), "params.json");
      log("ok", `已导出 params.json（含 ${photos.length} 张叠加图），用 --params params.json 打包即可。`);
    } catch (err) {
      if (photoRevision === revision) log("err", `参数文件导出失败：${err.message}`);
    }
    return;
  }
  const text = JSON.stringify(exported, null, 2);
  let copied = false;
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text);
      copied = true;
    }
  } catch {
    copied = false;
  }
  if (revision !== photoRevision) return;
  if (copied) {
    const btn = $("copyParamsBtn");
    btn.textContent = "已复制";
    setTimeout(() => { if (revision === photoRevision) btn.textContent = "复制参数"; }, 1200);
    log("ok", `已复制当前参数 JSON（可存为 params.json 传给 pack_g4.py --wrap-recipe --params）：\n${text}`);
  } else {
    setLogDrawer(true);
    log("info", `当前参数 JSON（可直接复制存为 params.json）：\n${text}`);
  }
}

async function loadDescriptor(preserveParams = false) {
  if (isReloading) return;
  isReloading = true;
  ++photoRevision;
  pendingPhotoChanges.clear();
  resettingParams = false;
  if (descriptor) buildParamsUI();
  else updateResetButtonState();
  shadersReady = false;
  setCoverButtonsDisabled(true);
  try {
    await waitIdle();
    setStatus("warn", "加载中");
    const resp = await fetch("/api/descriptor");
    if (!resp.ok) {
      const text = await resp.text();
      setStatus("err", "加载失败");
      log("err", `加载节点失败: ${text}`);
      return;
    }
    const previousNode = descriptor?.manifest.id;
    descriptor = await resp.json();
    wasmCache.clear();
    for (const item of materialCache.values()) {
      if (item.resource?.destroy) item.resource.destroy();
    }
    materialCache.clear();

    const m = descriptor.manifest;
    for (const [id, photo] of Object.entries(userPhotoFiles)) {
      const spec = (m.parameters || []).find((p) => p.id === id && p.kind === "image" && p.control);
      const suffix = photo.blob.type.replace("image/", ".");
      if (preserveParams && previousNode === m.id &&
          (spec?.accept.includes(suffix) || (suffix === ".jpeg" && spec?.accept.includes(".jpg")))) continue;
      photo.tex16f.destroy();
      delete userPhotoFiles[id];
    }
    const langs = Object.keys(descriptor.localizations || {});
    if (!langs.includes(currentLang)) currentLang = langs.includes("zh-Hans") ? "zh-Hans" : (m.defaultLanguage || langs[0] || "en");

    const langSel = $("langSelect");
    langSel.innerHTML = "";
    const langList = langs.length ? langs : [m.defaultLanguage || "en"];
    for (const l of langList) {
      const o = document.createElement("option");
      o.value = l; o.textContent = l;
      if (l === currentLang) o.selected = true;
      langSel.appendChild(o);
    }
    langSel.hidden = langList.length <= 1;

    const varSel = $("variantSelect");
    varSel.innerHTML = "";
    const variants = Object.keys(m.variants || {});
    if (!variants.includes(currentVariant)) currentVariant = variants.includes("preview") ? "preview" : (variants[0] || "photo");
    for (const v of variants) {
      const o = document.createElement("option");
      o.value = v; o.textContent = v;
      if (v === currentVariant) o.selected = true;
      varSel.appendChild(o);
    }

    $("nodeTitle").textContent = t(m.title || m.id);
    const metaEl = $("nodeMeta");
    metaEl.textContent = `v${m.version} · ${descriptor.isDirectory ? "草稿目录" : ".g4n 包"}`;
    metaEl.title = `${m.id} · v${m.version} · ${descriptor.sourceName}`;

    const nextParams = {};
    for (const p of m.parameters || []) {
      nextParams[p.id] = (preserveParams && isCompatibleSavedValue(p, paramValues[p.id]))
        ? paramValues[p.id]
        : defaultValueOf(p);
    }
    paramValues = nextParams;
    buildParamsUI();

    log("info", `已加载 ${m.id} v${m.version}（${Object.keys(descriptor.shaders).length} 个 GPU 程序）`);
    shadersReady = await compileAllShaders();
    if (!shadersReady) {
      setStatus("err", "WGSL 报错");
      return;
    }
    if (!inputTex) {
      if (descriptor.hasInitialImage) {
        const r = await fetch("/initial-image");
        if (r.ok) {
          await setInputImage(await createImageBitmap(await r.blob()), { closeBitmap: true });
        } else {
          log("warn", "初始测试图加载失败，改用内置摄影测试图");
          await setInputImage(makeBuiltinTestImage());
        }
      } else {
        await setInputImage(makeBuiltinTestImage());
      }
    } else {
      scheduleRender();
    }
  } finally {
    isReloading = false;
    updateResetButtonState();
  }
}

// ---------- UI 绑定 ----------
$("reloadBtn").onclick = () => loadDescriptor(true);
$("coverBtn").onclick = () => exportCoverJpeg(640, 480, "cover.jpg", "节点封面");
$("recipeCoverBtn").onclick = () => exportCoverJpeg(1280, 960, "recipe-cover.jpg", "配方封面");
$("copyParamsBtn").onclick = copyCurrentParamsJson;
$("resetBtn").onclick = async () => {
  if (isReloading || resettingParams) return;
  const revision = ++photoRevision;
  pendingPhotoChanges.clear();
  resettingParams = true;
  setCoverButtonsDisabled(true);
  updateResetButtonState();
  await waitIdle();
  if (revision !== photoRevision) return;
  for (const item of Object.values(userPhotoFiles)) {
    if (item.tex16f) item.tex16f.destroy();
  }
  userPhotoFiles = Object.create(null);
  for (const p of descriptor?.manifest?.parameters || []) paramValues[p.id] = defaultValueOf(p);
  resettingParams = false;
  buildParamsUI();
  scheduleRender();
};
$("variantSelect").onchange = (e) => { currentVariant = e.target.value; scheduleRender(); };
$("langSelect").onchange = (e) => {
  currentLang = e.target.value;
  $("nodeTitle").textContent = t(descriptor.manifest.title || descriptor.manifest.id);
  buildParamsUI();
};
$("pickImgBtn").onclick = () => $("fileInput").click();
$("fileInput").onchange = async (e) => {
  const f = e.target.files[0];
  if (!f) return;
  try {
    await setInputImage(await createImageBitmap(f), { closeBitmap: true });
    log("info", `已载入测试图：${f.name} (${inputW}×${inputH})`);
  } catch (err) {
    log("err", `载入测试图失败：${err.message || err}`);
  }
  e.target.value = "";
};
$("builtinImgBtn").onclick = async () => {
  await setInputImage(makeBuiltinTestImage());
  log("info", "已切换到内置摄影色卡（1200×900）");
};
$("modeEffectBtn").onclick = () => setCompareMode("effect");
$("modeSplitBtn").onclick = () => setCompareMode("split");
$("modeOrigBtn").onclick = () => setCompareMode("original");

const ZOOM_STEPS = [0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0];
$("zoomBtn").onclick = () => {
  if (zoomScale == null) setZoom(1.0);
  else setZoom(null);
};
$("zoomInBtn").onclick = () => {
  const cur = zoomScale == null ? fitScale() : zoomScale;
  const next = ZOOM_STEPS.find((s) => s > cur + 0.02) || 4.0;
  setZoom(next);
};
$("zoomOutBtn").onclick = () => {
  const cur = zoomScale == null ? fitScale() : zoomScale;
  const next = [...ZOOM_STEPS].reverse().find((s) => s < cur - 0.02) || 0.25;
  setZoom(next);
};

$("toggleLogBtn").onclick = () => setLogDrawer(!$("consoleDrawer").classList.contains("open"));
$("closeLogBtn").onclick = () => setLogDrawer(false);
$("copyLogBtn").onclick = () => navigator.clipboard?.writeText(logBuffer.join("\n"));
$("clearLogBtn").onclick = () => {
  logBuffer = [];
  errorLogCount = 0;
  consoleBody.innerHTML = "";
  updateLogToggle();
};

const stageWrap = $("stageWrap");
stageWrap.ondragover = (e) => { e.preventDefault(); stageWrap.classList.add("dragover"); };
stageWrap.ondragleave = (e) => { if (e.target === stageWrap) stageWrap.classList.remove("dragover"); };
stageWrap.ondrop = async (e) => {
  e.preventDefault(); stageWrap.classList.remove("dragover");
  const f = e.dataTransfer?.files?.[0];
  if (f && f.type.startsWith("image/")) {
    try {
      await setInputImage(await createImageBitmap(f), { closeBitmap: true });
      log("info", `已拖入测试图：${f.name} (${inputW}×${inputH})`);
    } catch (err) {
      log("err", `载入测试图失败：${err.message || err}`);
    }
  }
};

// 滚轮 / 双指缩放 + 放大后拖拽平移 + 双击适应/100%
stageWrap.addEventListener("wheel", (e) => {
  if (!outputW || !outputH) return;
  e.preventDefault();
  const cur = zoomScale == null ? fitScale() : zoomScale;
  const factor = e.deltaY < 0 ? 1.12 : 1 / 1.12;
  const next = cur * factor;
  if (Math.abs(next - fitScale()) < 0.03 && next <= fitScale()) setZoom(null);
  else setZoom(next);
}, { passive: false });

$("gpuCanvas").addEventListener("dblclick", () => {
  if (zoomScale == null) setZoom(1.0);
  else setZoom(null);
});

let draggingSplit = false;
let draggingPan = false;
let panStartX = 0, panStartY = 0, panOriginX = 0, panOriginY = 0;

$("splitLine").onpointerdown = (e) => {
  e.stopPropagation();
  draggingSplit = true;
  $("splitLine").classList.add("dragging");
  $("splitLine").setPointerCapture(e.pointerId);
};
stageWrap.onpointerdown = (e) => {
  if (e.button !== 0 || draggingSplit) return;
  if (lastDispW <= stageWrap.clientWidth && lastDispH <= stageWrap.clientHeight) return;
  draggingPan = true;
  panStartX = e.clientX; panStartY = e.clientY;
  panOriginX = panX; panOriginY = panY;
  stageWrap.classList.add("panning");
  stageWrap.setPointerCapture(e.pointerId);
};
window.onpointermove = (e) => {
  if (draggingSplit) {
    const rect = $("gpuCanvas").getBoundingClientRect();
    splitRatio = Math.max(0.02, Math.min(0.98, (e.clientX - rect.left) / rect.width));
    presentToCanvas();
  } else if (draggingPan) {
    panX = panOriginX + (e.clientX - panStartX);
    panY = panOriginY + (e.clientY - panStartY);
    layoutCanvas();
  }
};
window.onpointerup = () => {
  if (draggingSplit) {
    draggingSplit = false;
    $("splitLine").classList.remove("dragging");
  }
  if (draggingPan) {
    draggingPan = false;
    stageWrap.classList.remove("panning");
  }
};
window.onresize = layoutCanvas;
window.onkeydown = (e) => {
  if (e.target.tagName === "INPUT" || e.target.tagName === "SELECT") return;
  if (e.key === "r" || e.key === "R") loadDescriptor(true);
  if (e.code === "Space") {
    e.preventDefault();
    setCompareMode(compareMode === "split" ? "effect" : "split");
  }
  if (e.key === "\\" && !holdOriginal) {
    holdOriginal = true;
    presentToCanvas();
  }
  if ((e.key === "=" || e.key === "+") && !e.metaKey && !e.ctrlKey) $("zoomInBtn").click();
  if (e.key === "-" && !e.metaKey && !e.ctrlKey) $("zoomOutBtn").click();
  if (e.key === "0" && !e.metaKey && !e.ctrlKey) setZoom(null);
};
window.onkeyup = (e) => {
  if (e.key === "\\" && holdOriginal) {
    holdOriginal = false;
    presentToCanvas();
  }
};
window.onblur = () => {
  if (holdOriginal) {
    holdOriginal = false;
    presentToCanvas();
  }
};

setInterval(async () => {
  if (!descriptor || isReloading) return;
  try {
    const r = await fetch("/api/fingerprint");
    if (!r.ok) return;
    const { fingerprint } = await r.json();
    if (fingerprint && fingerprint !== descriptor.fingerprint) {
      log("info", "检测到源文件变更，自动重新编译…");
      await loadDescriptor(true);
    }
  } catch {}
}, 1200);

await initWebGPU();
await loadDescriptor(false);
</script>
</body>
</html>
"""

WASM_PREPARE_WORKER = r"""
function checkWasmPtr(ptr, bytes, mem, label) {
  if (!Number.isInteger(ptr) || ptr <= 0 || (ptr & 15) !== 0 || ptr + bytes > mem.buffer.byteLength) {
    throw new Error(`WASM ${label} 返回无效指针（ptr=${ptr}, bytes=${bytes}, mem=${mem.buffer.byteLength}）`);
  }
}

self.onmessage = async ({ data: { mod, frame, params, outNames } }) => {
  try {
    const { exports: ex } = await WebAssembly.instantiate(mod, {});
    const mem = ex.memory;
    if (!(mem instanceof WebAssembly.Memory) || typeof ex.prepare !== "function") {
      throw new Error("WASM 缺少 memory 或 prepare 导出");
    }
    if (typeof ex.frame_ptr !== "function" || typeof ex.params_ptr !== "function") {
      throw new Error("WASM 缺少 frame_ptr 或 params_ptr 导出");
    }

    const framePtr = ex.frame_ptr(frame.byteLength);
    checkWasmPtr(framePtr, frame.byteLength, mem, "frame_ptr");
    new Uint8Array(mem.buffer, framePtr, frame.byteLength).set(new Uint8Array(frame));

    const paramBytes = Math.max(16, params.byteLength);
    const paramPtr = ex.params_ptr(paramBytes);
    checkWasmPtr(paramPtr, paramBytes, mem, "params_ptr");
    new Uint8Array(mem.buffer, paramPtr, params.byteLength).set(new Uint8Array(params.buffer));

    let outPtr = 0;
    if (outNames.length > 0) {
      if (typeof ex.output_ptr !== "function") throw new Error("WASM 缺少 output_ptr 导出");
      const outBytes = Math.max(16, outNames.length * 4);
      outPtr = ex.output_ptr(outBytes);
      checkWasmPtr(outPtr, outBytes, mem, "output_ptr");
    }

    const rc = ex.prepare();
    if (rc !== 0) throw new Error(`WASM prepare 返回非零错误码：${rc}`);
    const outputs = new Float32Array(mem.buffer, outPtr, outNames.length).slice();
    for (let i = 0; i < outputs.length; i++) {
      if (!Number.isFinite(outputs[i])) throw new Error(`WASM prepare 输出非有限数：${outNames[i]}`);
    }
    self.postMessage({ outputs });
  } catch (err) {
    self.postMessage({ error: err instanceof Error ? err.message : String(err) });
  }
};
"""


def make_handler(source: NodeSource):
    class PreviewHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def send_bytes(self, status: int, content_type: str, data: bytes, extra_headers: dict | None = None):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            if extra_headers:
                for k, v in extra_headers.items():
                    self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            # 只接受以本机地址访问，防止其它网页借 DNS 重绑定读取预览内容。
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]").lower()
            if host not in ("127.0.0.1", "localhost"):
                self.send_bytes(403, "text/plain; charset=utf-8", b"forbidden")
                return
            parsed = urlparse(self.path)
            path = parsed.path
            try:
                if path in ("/", "/index.html"):
                    self.send_bytes(200, "text/html; charset=utf-8", HTML_PAGE.encode("utf-8"))
                elif path == "/wasm-prepare-worker.js":
                    self.send_bytes(200, "text/javascript; charset=utf-8", WASM_PREPARE_WORKER.encode("utf-8"))
                elif path == "/api/descriptor":
                    payload = json.dumps(source.load_descriptor(), ensure_ascii=False).encode("utf-8")
                    self.send_bytes(200, "application/json; charset=utf-8", payload)
                elif path == "/api/fingerprint":
                    payload = json.dumps({"fingerprint": source.fingerprint()}).encode("utf-8")
                    self.send_bytes(200, "application/json; charset=utf-8", payload)
                elif path == "/initial-image" and source.image_path:
                    ctype = mimetypes.guess_type(source.image_path.name)[0] or "application/octet-stream"
                    self.send_bytes(200, ctype, read_preview_file(source.image_path))
                elif path.startswith("/wasm-prepare/"):
                    rel = unquote(path[len("/wasm-prepare/"):])
                    data = source.read_entry(rel)
                    validate_prepare_wasm(data)
                    self.send_bytes(200, "application/wasm", data)
                elif path.startswith("/asset/"):
                    rel = unquote(path[len("/asset/"):])
                    data = source.read_entry(rel)
                    ctype = mimetypes.guess_type(rel)[0] or "application/octet-stream"
                    self.send_bytes(200, ctype, data)
                elif path == "/decode/png-lut":
                    qs = parse_qs(parsed.query)
                    rel = qs.get("path", [""])[0]
                    layout = qs.get("layout", [""])[0]
                    n, f32_bytes = decode_png_lut_f32(source.read_entry(rel), layout)
                    self.send_bytes(200, "application/octet-stream", f32_bytes, {"X-Lut-Size": str(n)})
                elif path == "/decode/numeric-png":
                    qs = parse_qs(parsed.query)
                    rel = qs.get("path", [""])[0]
                    w, h, f32_bytes = decode_numeric_png_f32(source.read_entry(rel))
                    self.send_bytes(200, "application/octet-stream", f32_bytes, {"X-Width": str(w), "X-Height": str(h)})
                else:
                    self.send_bytes(404, "text/plain; charset=utf-8", b"Not Found")
            except FileNotFoundError as err:
                self.send_bytes(404, "text/plain; charset=utf-8", f"找不到文件：{err}".encode("utf-8"))
            except Exception as err:
                self.send_bytes(400, "text/plain; charset=utf-8", str(err).encode("utf-8"))

    return PreviewHandler


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("target", type=Path, help=".g4n 节点包或包含 manifest.json 的节点草稿目录")
    parser.add_argument("--image", type=Path, default=None, help="可选初始测试图（JPEG / PNG / WebP）")
    parser.add_argument("--abi", type=Path, default=None, help="可选 g4-abi-1.wgsl 路径（默认自动查找）")
    parser.add_argument("--port", type=int, default=0, help="监听端口，默认 0 自动选空闲端口")
    parser.add_argument("--no-open", action="store_true", help="只打印本机预览链接，不自动打开浏览器")
    args = parser.parse_args()

    if not 0 <= args.port <= 65535:
        parser.error("端口范围为 0 至 65535。")
    abi_path = find_abi_wgsl(args.abi)
    try:
        source = NodeSource(args.target, abi_path, args.image)
        info = source.load_descriptor()
    except (OSError, ValueError, zipfile.BadZipFile, json.JSONDecodeError) as err:
        parser.exit(1, f"无法打开节点预览：{err}\n")
    manifest = info["manifest"]

    server = http.server.ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(source))
    url = f"http://127.0.0.1:{server.server_port}/"
    print(f"GUGU WebGPU 预览已启动：{url}", flush=True)
    print(f"节点：{manifest.get('id')} v{manifest.get('version')}（{'目录热重载已开启' if source.is_dir else '.g4n 包'}）", flush=True)
    print("按 Ctrl-C 结束服务。", flush=True)
    if not args.no_open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
