#!/usr/bin/env python3
# SPDX-License-Identifier: LicenseRef-PolyForm-Shield-1.0.0
# Required Notice: Copyright (c) 2026 杭州偶得网络科技有限公司
"""在局域网提供一份 .g4n、.g4r 或 .g4o 文件，并生成 GUGU 导入二维码。

只提供复制到临时目录的指定文件，Ctrl-C 结束服务。二维码用 qrencode 生成，没有时在 macOS 上用 Swift
调用 CoreImage 生成。导入码内容为 gugu://import?url=<局域网地址>&sha256=<包身份>，包身份为包内
manifest.json 的 SHA-256，用 GUGU App 扫码导入；下载码供系统相机直接下载文件。手机与电脑须在同一局域网。

示例（保持服务开启直到手机导入完成）：
  python3 scripts/serve_import_qr.py look.g4r --qr import.png --port 0 --open
  # 在公开仓库根目录中对应路径为 skills/gugu-creator/scripts/serve_import_qr.py
"""
import argparse
import hashlib
import http.server
import ipaddress
import math
from pathlib import Path
import shutil
import socket
import struct
import subprocess
import tempfile
import sys
from urllib.parse import quote
import zipfile
import zlib

QR_SWIFT = """
import CoreImage
import CoreImage.CIFilterBuiltins
import ImageIO
import UniformTypeIdentifiers
let arguments = CommandLine.arguments
let filter = CIFilter.qrCodeGenerator()
filter.message = Data(arguments[1].utf8)
filter.correctionLevel = arguments[3]
let grid = filter.outputImage!
let white = CIImage(color: CIColor.white).cropped(to: grid.extent.insetBy(dx: -4, dy: -4))
let image = grid.composited(over: white).transformed(by: CGAffineTransform(scaleX: 10, y: 10))
let picture = CIContext().createCGImage(image, from: image.extent)!
let destination = CGImageDestinationCreateWithURL(URL(fileURLWithPath: arguments[2]) as CFURL,
                                                  UTType.png.identifier as CFString, 1, nil)!
CGImageDestinationAddImage(destination, picture, nil)
guard CGImageDestinationFinalize(destination) else { fatalError("二维码写入失败") }
"""

# GUGU 品牌圆环与斜带标识的 32 段均衡色轮（对应 0° 起每 11.25°，首点位于 1.875°），仅用于 GUGU 导入码。
_LOGO_WHEEL_HEX = (
    "ff9ea4ffa098fea386f7aa74ecb166deb961d0c063bfc66a"
    "accb7898d08686d29676d4a368d6b25ad6c150d5d04ed3e0"
    "55d0ed66ccf980c5ff98beffa6baffb2b6ffbbb2ffc6aefe"
    "d1aaf8dca6efe4a4e6eca2dbf2a0d0f89ec4fb9eb8fe9eae"
)
_LOGO_WHEEL = tuple(
    (int(_LOGO_WHEEL_HEX[i:i + 2], 16),
     int(_LOGO_WHEEL_HEX[i + 2:i + 4], 16),
     int(_LOGO_WHEEL_HEX[i + 4:i + 6], 16))
    for i in range(0, len(_LOGO_WHEEL_HEX), 6)
)
_LOGO_BG = (17, 18, 20)
_SQRT_HALF = math.sqrt(0.5)


def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def _decode_png_rgb(data):
    """纯标准库解码非交错 PNG（支持 1/8 位灰度、调色板、RGB、RGBA）为 (w, h, bytearray RGB)。"""
    if len(data) < 33 or data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("不是有效的 PNG 文件")
    pos = 8
    width = height = bit_depth = color_type = None
    palette = None
    idat = bytearray()
    while pos + 8 <= len(data):
        length, ctype = struct.unpack(">I4s", data[pos:pos + 8])
        chunk = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            width, height, bit_depth, color_type, comp, flt, interlace = struct.unpack(">IIBBBBB", chunk)
            if comp != 0 or flt != 0 or interlace != 0:
                raise ValueError("不支持的 PNG 编码或交错格式")
        elif ctype == b"PLTE":
            palette = [(chunk[i], chunk[i + 1], chunk[i + 2]) for i in range(0, len(chunk), 3)]
        elif ctype == b"IDAT":
            idat += chunk
        elif ctype == b"IEND":
            break
    if width is None or bit_depth not in (1, 8) or color_type not in (0, 2, 3, 6):
        raise ValueError(f"不支持的 PNG 格式（bit_depth={bit_depth}, color_type={color_type}）")
    raw = zlib.decompress(bytes(idat))
    channels = {0: 1, 2: 3, 3: 1, 6: 4}[color_type]
    stride = (width * channels * bit_depth + 7) // 8
    bpp = max(1, (channels * bit_depth + 7) // 8)
    prev = bytearray(stride)
    rgb = bytearray(width * height * 3)
    src = 0
    for y in range(height):
        flt = raw[src]
        src += 1
        row = bytearray(raw[src:src + stride])
        src += stride
        if flt == 1:
            for i in range(bpp, stride):
                row[i] = (row[i] + row[i - bpp]) & 0xFF
        elif flt == 2:
            for i in range(stride):
                row[i] = (row[i] + prev[i]) & 0xFF
        elif flt == 3:
            for i in range(stride):
                left = row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + ((left + prev[i]) >> 1)) & 0xFF
        elif flt == 4:
            for i in range(stride):
                left = row[i - bpp] if i >= bpp else 0
                up = prev[i]
                up_left = prev[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + _paeth(left, up, up_left)) & 0xFF
        elif flt != 0:
            raise ValueError(f"未知的 PNG 滤镜：{flt}")
        prev = row
        dst = y * width * 3
        if bit_depth == 1:
            for x in range(width):
                bit = (row[x >> 3] >> (7 - (x & 7))) & 1
                if color_type == 3 and palette is not None:
                    r, g, b = palette[bit]
                else:
                    r = g = b = 255 if bit else 0
                rgb[dst] = r
                rgb[dst + 1] = g
                rgb[dst + 2] = b
                dst += 3
        elif color_type == 0:
            for x in range(width):
                v = row[x]
                rgb[dst] = v
                rgb[dst + 1] = v
                rgb[dst + 2] = v
                dst += 3
        elif color_type == 3:
            for x in range(width):
                r, g, b = palette[row[x]]
                rgb[dst] = r
                rgb[dst + 1] = g
                rgb[dst + 2] = b
                dst += 3
        elif color_type == 2:
            rgb[dst:dst + width * 3] = row
        else:  # RGBA
            for x in range(width):
                si = x * 4
                rgb[dst] = row[si]
                rgb[dst + 1] = row[si + 1]
                rgb[dst + 2] = row[si + 2]
                dst += 3
    return width, height, rgb


def _encode_png_rgb(width, height, rgb):
    def chunk(ctype, payload):
        crc = zlib.crc32(ctype + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + ctype + payload + struct.pack(">I", crc)

    scan = bytearray()
    row_bytes = width * 3
    for y in range(height):
        scan.append(0)
        start = y * row_bytes
        scan += rgb[start:start + row_bytes]
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(bytes(scan), 6))
        + chunk(b"IEND", b"")
    )


def _rounded_rect_sdf(dx, dy, half, radius):
    qx = abs(dx) - (half - radius)
    qy = abs(dy) - (half - radius)
    return math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - radius


def _wheel_color(dx, dy):
    angle = math.degrees(math.atan2(dx, -dy)) % 360.0
    pos = ((angle - 1.875) % 360.0) / 11.25
    idx = int(pos) % len(_LOGO_WHEEL)
    nxt = (idx + 1) % len(_LOGO_WHEEL)
    t = pos - math.floor(pos)
    c0, c1 = _LOGO_WHEEL[idx], _LOGO_WHEEL[nxt]
    return (
        c0[0] + (c1[0] - c0[0]) * t,
        c0[1] + (c1[1] - c0[1]) * t,
        c0[2] + (c1[2] - c0[2]) * t,
    )


def _overlay_gugu_logo(png_path):
    """在 H 级纠错二维码中心抗锯齿叠加 GUGU 品牌徽标，总遮挡面积约 7%（远低于 30% 容错上限）。"""
    width, height, rgb = _decode_png_rgb(png_path.read_bytes())
    # 自动定位暗像素边界，居中于二维码矩阵本身（不受静区宽度影响）。
    min_x, max_x = width, -1
    min_y, max_y = height, -1
    for y in range(height):
        row_off = y * width * 3
        for x in range(width):
            if rgb[row_off + x * 3] < 128:
                if x < min_x:
                    min_x = x
                if x > max_x:
                    max_x = x
                if y < min_y:
                    min_y = y
                if y > max_y:
                    max_y = y
    if max_x <= min_x or max_y <= min_y:
        return
    grid_size = min(max_x - min_x + 1, max_y - min_y + 1)
    cx = (min_x + max_x + 1) * 0.5
    cy = (min_y + max_y + 1) * 0.5
    badge_size = max(24.0, grid_size * 0.215)
    pad = max(4.0, badge_size * 0.115)
    half_badge = badge_size * 0.5
    half_outer = half_badge + pad
    r_badge = badge_size * 0.225
    r_outer = r_badge + pad
    scale_to_320 = 320.0 / badge_size
    aa_logo = max(0.75, scale_to_320)

    x0 = max(0, int(math.floor(cx - half_outer - 2)))
    x1 = min(width, int(math.ceil(cx + half_outer + 2)))
    y0 = max(0, int(math.floor(cy - half_outer - 2)))
    y1 = min(height, int(math.ceil(cy + half_outer + 2)))

    for y in range(y0, y1):
        dy = (y + 0.5) - cy
        row_off = y * width * 3
        for x in range(x0, x1):
            dx = (x + 0.5) - cx
            d_outer = _rounded_rect_sdf(dx, dy, half_outer, r_outer)
            if d_outer >= 1.0:
                continue
            outer_a = min(1.0, max(0.0, 0.5 - d_outer))
            idx = row_off + x * 3
            br, bg, bb = rgb[idx], rgb[idx + 1], rgb[idx + 2]
            # 先铺同心白边静区
            r = br + (255.0 - br) * outer_a
            g = bg + (255.0 - bg) * outer_a
            b = bb + (255.0 - bb) * outer_a

            d_badge = _rounded_rect_sdf(dx, dy, half_badge, r_badge)
            if d_badge < 1.0:
                badge_a = min(1.0, max(0.0, 0.5 - d_badge))
                lr, lg, lb = _LOGO_BG
                lx = dx * scale_to_320
                ly = dy * scale_to_320
                dist = math.hypot(lx, ly)
                across = abs((lx + ly) * _SQRT_HALF)
                d_mark = max(min(dist - 112.0, across - 12.0), 99.0 - dist)
                if d_mark < aa_logo:
                    mark_a = min(1.0, max(0.0, 0.5 - d_mark / aa_logo))
                    wr, wg, wb = _wheel_color(lx, ly)
                    lr = lr + (wr - lr) * mark_a
                    lg = lg + (wg - lg) * mark_a
                    lb = lb + (wb - lb) * mark_a
                r = r + (lr - r) * badge_a
                g = g + (lg - g) * badge_a
                b = b + (lb - b) * badge_a

            rgb[idx] = max(0, min(255, round(r)))
            rgb[idx + 1] = max(0, min(255, round(g)))
            rgb[idx + 2] = max(0, min(255, round(b)))
    png_path.write_bytes(_encode_png_rgb(width, height, rgb))


PRIVATE_LAN_NETWORKS = tuple(
    ipaddress.IPv4Network(cidr) for cidr in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
)
LINK_LOCAL_NETWORK = ipaddress.IPv4Network("169.254.0.0/16")
LAN_NETWORKS = PRIVATE_LAN_NETWORKS + (LINK_LOCAL_NETWORK,)


def parse_lan_ipv4(value):
    try:
        address = ipaddress.IPv4Address(value)
    except ipaddress.AddressValueError:
        return None
    return address if any(address in network for network in LAN_NETWORKS) else None


def lan_address():
    candidates = []

    def consider(raw):
        parsed = parse_lan_ipv4(raw)
        if parsed is not None and parsed not in candidates:
            candidates.append(parsed)

    if sys.platform == "darwin" and shutil.which("ipconfig"):
        # 覆盖内置 Wi-Fi 与 USB-C 拓展坞有线网口，过滤代理虚拟地址与非私有网段。
        for index in range(10):
            result = subprocess.run(["ipconfig", "getifaddr", f"en{index}"], capture_output=True, text=True)
            if result.returncode == 0 and result.stdout.strip():
                consider(result.stdout.strip())
    # 跨平台兜底：通过 UDP 路由表获取本机出口局域网地址（不发送网络包），用单播私有地址避免非 macOS 广播 EACCES。
    for target in ("192.168.0.1", "172.16.0.1", "10.0.0.1"):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
                probe.connect((target, 1))
                consider(probe.getsockname()[0])
        except OSError:
            pass
    # 优先返回真实局域网私有 IPv4，最后才回退到 169.254/16 链路本地地址。
    for address in candidates:
        if any(address in network for network in PRIVATE_LAN_NETWORKS):
            return str(address)
    if candidates:
        return str(candidates[0])
    raise SystemExit("找不到局域网地址，请用 --host 指定手机可达的本机局域网 IPv4 地址。")


def write_qr(message, path, *, logo=True):
    path.parent.mkdir(parents=True, exist_ok=True)
    level = "H" if logo else "M"
    with tempfile.TemporaryDirectory(dir=path.parent) as directory:
        output = Path(directory) / "qr.png"
        if executable := shutil.which("qrencode"):
            command = [executable, "-l", level, "-s", "10", "-m", "4", "-o", str(output), message]
        elif sys.platform == "darwin" and shutil.which("swift"):
            script = Path(directory) / "qr.swift"
            script.write_text(QR_SWIFT, encoding="utf-8")
            command = ["swift", str(script), message, str(output), level]
        else:
            raise SystemExit("生成二维码需要 qrencode，或装有 Swift 的 macOS。")
        subprocess.run(command, check=True)
        if logo:
            _overlay_gugu_logo(output)
        output.replace(path)


def argument_parser():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("package", type=Path, help=".g4n、.g4r 或 .g4o")
    parser.add_argument("--qr", type=Path, required=True, help="输出的二维码 PNG（默认居中带 GUGU 徽标）")
    parser.add_argument("--download-qr", type=Path, help="同时生成供系统相机使用的文件下载码")
    parser.add_argument("--no-logo", action="store_true", help="不在导入二维码中心叠加 GUGU 徽标")
    parser.add_argument("--host", help="本机的局域网 IPv4 地址；默认自动探测本机局域网地址")
    parser.add_argument("--port", type=int, default=8765, help="监听端口，0 表示自动选空闲端口")
    parser.add_argument("--open", action="store_true", help="在 macOS 打开生成的导入码图片（--qr）")
    return parser


def serve(parser, args, scheme="gugu"):
    if args.open and sys.platform != "darwin":
        parser.error("--open 需要 macOS，可直接查看 --qr 指定的 PNG。")
    if args.package.suffix.lower() not in (".g4n", ".g4r", ".g4o") or not args.package.is_file():
        parser.error("需要存在的 .g4n、.g4r 或 .g4o 文件。")
    paths = [path.resolve() for path in (args.qr, args.download_qr) if path is not None]
    if any(path.suffix.lower() != ".png" for path in paths) or len(set(paths)) != len(paths):
        parser.error("各二维码需要独立的 .png 输出路径。")
    if not 0 <= args.port <= 65535:
        parser.error("端口范围为 0 至 65535。")
    try:
        address = ipaddress.IPv4Address(args.host or lan_address())
    except ipaddress.AddressValueError as error:
        parser.error(str(error))
    if not any(address in network for network in LAN_NETWORKS):
        parser.error("需要私有网段或链路本地的 IPv4 地址。")
    with tempfile.TemporaryDirectory() as directory:
        name = "import" + args.package.suffix.lower()
        served = Path(directory) / name
        shutil.copyfile(args.package, served)
        try:
            with zipfile.ZipFile(served) as archive:
                info = archive.getinfo("manifest.json")
                if info.file_size <= 0 or info.file_size > 8 << 20:
                    raise ValueError("manifest.json 大小超出允许范围")
                identity = hashlib.sha256(archive.read(info)).hexdigest()
        except (zipfile.BadZipFile, KeyError, ValueError) as error:
            raise SystemExit(f"无效的 G4 包（缺少 manifest.json 或不是有效的 ZIP）：{error}") from None
        class SingleFileHandler(http.server.BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                pass

            def do_GET(self):
                if self.path != f"/{name}":
                    self.send_error(404)
                    return
                size = served.stat().st_size
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Disposition", f'attachment; filename="{name}"')
                self.send_header("Content-Length", str(size))
                self.end_headers()
                try:
                    with served.open("rb") as src:
                        shutil.copyfileobj(src, self.wfile, 1 << 20)
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def do_HEAD(self):
                if self.path != f"/{name}":
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Length", str(served.stat().st_size))
                self.end_headers()

        with http.server.ThreadingHTTPServer((str(address), args.port), SingleFileHandler) as server:
            url = f"http://{address}:{server.server_port}/{name}"
            message = f"{scheme}://import?url={quote(url, safe='')}&sha256={identity}"
            write_qr(message, args.qr, logo=not args.no_logo)
            if args.download_qr:
                write_qr(url, args.download_qr, logo=False)
            print(f"{url}\n导入链接 {message}\nCtrl-C 结束服务。", flush=True)
            if args.open:
                subprocess.run(["open", str(args.qr.resolve())], check=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    parser = argument_parser()
    serve(parser, parser.parse_args())
